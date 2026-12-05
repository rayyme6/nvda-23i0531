"""Autonomous replay: authenticated polling, exact-payload outboxes and evidence."""
import hashlib
import json
import math
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from dataclasses import replace
from email.utils import parsedate_to_datetime

import httpx
from src.data import DataError, load_csv, validate_bars, snapshot_sha256
from src.features import latest_features
from src.lifecycle import InsufficientData, atomic_json
from src.model import predict_latest
from src.replay_state import ReplayState, utc
from src.drift import drift_check
from src.runtime import train_offline

def epoch(value):
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('timestamp has no timezone')
    return parsed.timestamp()

def day(value):
    return isinstance(value,str) and date.fromisoformat(value).isoformat()==value

def retry_delay(response, default=2):
    if response is None:
        return default
    header=response.headers.get('Retry-After')
    try:
        return max(0,float(header))
    except (TypeError,ValueError):
        try: return max(0,parsedate_to_datetime(header).timestamp()-time.time())
        except (TypeError,ValueError,OverflowError): return default

class ReplayAgent:
    def __init__(self, runtime, transport=None, trainer=train_offline, retrainer=None):
        self.rt=runtime
        self.s=runtime.settings
        if self.s.mode!='replay': raise ValueError('central client requires replay mode')
        self.state=ReplayState(self.s)
        self.client=httpx.Client(base_url=self.s.market_url.rstrip('/'),
              headers={'Authorization':'Bearer '+self.s.market_token},transport=transport,
              timeout=3,follow_redirects=False)
        self.stop_event=threading.Event()
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='model-worker')
        self.future=None
        self.trainer=trainer
        self.retrainer=retrainer
        self.worker=None
        self.evidence_worker=None
        self.rt.last_event_id=self.state.get('last_event_id')
        self.rt.last_receipt_id=self.state.get('last_receipt_id')
        self.rt.metrics.drift.set(int(bool(self.state.get('signals',[]))))
        pending=self.state.get('pending_retrain')
        if pending:
            pending.pop('last_attempt_hash',None)
            self.state.put('pending_retrain',pending)
        for row in self.state.rows('prediction'):
            if row['receipt']:
                self.rt.metrics.predictions.labels(status=json.loads(row['payload'])['status']).inc()

    def refresh_metrics(self):
        outcomes=self.state.outcomes()
        self.rt.metrics.matured.set(len(outcomes))
        self.rt.metrics.brier.set(sum(o['brier'] for o in outcomes)/len(outcomes) if outcomes else float('nan'))
        self.rt.metrics.baseline_brier.set(sum(o['baseline_brier'] for o in outcomes)/len(outcomes) if outcomes else float('nan'))
        self.rt.metrics.pending.set(int(bool(self.state.get('pending_retrain'))))
        self.rt.metrics.evidence_pending.set(len(self.state.rows('evidence',pending=True)))
        from src.drift import WATCH
        last=self.state.get('last_drift',{})
        for k in WATCH: self.rt.metrics.psi.labels(feature=k).set(last.get('psi',{}).get(k,float('nan')))

    def emit(self,event,action,outcome,details=None,version=None):
        self.rt.last_action=action
        payload={'schema_version':'1.0','roll_no':self.s.roll_no,'session_id':self.s.session_id,
                 'event_id':event,'evidence_id':uuid.uuid4().hex,'timestamp_utc':utc(),
                 'action':action,'outcome':outcome,'model_version':version,'details':details or {}}
        self.state.enqueue('evidence',payload['evidence_id'],payload)
        self.state.append('agent_events.jsonl',payload)
        return payload['evidence_id']

    def get(self,path,deadline=None,params=None):
        remaining=3 if deadline is None else min(3,deadline-time.time())
        if remaining<=0: raise TimeoutError('deadline expired')
        response=self.client.get(path,params=params,timeout=remaining)
        if response.status_code==429:
            self.state.put('get_retry_at',time.time()+retry_delay(response))
        response.raise_for_status()
        return response

    def session(self):
        s=self.get('/v1/session').json()
        if (s.get('session_id')!=self.s.session_id or s.get('symbol')!='NVDA'
                or s.get('mode')!='REPLAY' or s.get('phase') not in ('WAITING','OPEN','CLOSED','FINISHED')):
            raise ValueError('session identity or phase mismatch')
        if s['phase']=='OPEN':
            if not (isinstance(s.get('event_id'),str) and s['event_id'] and day(s.get('as_of'))
                    and day(s.get('next_session')) and s['next_session']>s['as_of']):
                raise ValueError('invalid event identity or dates')
            epoch(s['deadline_utc'])
        if s.get('evidence_deadline_utc'):
            self.state.put('evidence_cutoff',epoch(s['evidence_deadline_utc']))
        return s

    def archive(self,response,event):
        folder=self.state.directory/'raw'
        folder.mkdir(exist_ok=True)
        # UUID prevents a later correction or repeated fetch from overwriting evidence.
        path=folder/(uuid.uuid4().hex+'.json')
        import os
        with path.open('wb') as f:
            f.write(response.content); f.flush(); os.fsync(f.fileno())
        return str(path.relative_to(self.s.evidence))

    def fetch(self,s,deadline=None):
        response=self.get('/v1/bars',deadline,{'limit':self.s.bars_limit})
        event=s.get('event_id')
        raw=self.archive(response,event)
        self.emit(event,'FETCH','RECEIVED',{'raw_snapshot':raw})
        try: obj=response.json()
        except ValueError: return None,raw
        if not isinstance(obj,dict): return None,raw
        if any(obj.get(k)!=s.get(k) for k in ('session_id','event_id','as_of')):
            self.emit(event,'FETCH','IDENTITY_MISMATCH',{'raw_snapshot':raw})
            return None,None
        return obj.get('bars'),raw

    def history(self,bars,as_of):
        # Latest valid window is authoritative, not an append operation.
        valid=validate_bars(bars)
        if as_of is not None and valid[-1]['date']!=as_of:
            raise DataError('latest bar does not match as_of')
        old=self.state.get('history')
        if old is None:
            old=load_csv(self.s.dataset)
        first=valid[0]['date']
        merged=[b for b in old if b['date']<first]+valid
        self.state.put('history',merged)
        return merged

    def settle(self,bars):
        by_date={b['date']:b for b in bars}
        for row in self.state.rows('prediction'):
            p=json.loads(row['payload'])
            if not row['receipt'] or p['status']!='PREDICTED': continue
            if p['as_of'] not in by_date or p['target_date'] not in by_date: continue
            y=int(by_date[p['target_date']]['close']>by_date[p['as_of']]['close'])
            base=self.state.get('baseline:'+p['event_id'])
            if base is None: continue
            self.state.outcome(p['event_id'],{'event_id':p['event_id'],'target_date':p['target_date'],
               'model_version':p['model_version'],'truth':y,'probability_up':p['probability_up'],
               'brier':(p['probability_up']-y)**2,'baseline_brier':(base-y)**2})
        atomic_json(self.s.evidence/'matured_outcomes.json',self.state.outcomes())

    def attempt(self,kind,row,deadline=None):
        now=time.time()
        if row['receipt'] or row['terminal'] or row['retry_at']>now: return
        if deadline is not None and deadline<=now: return
        payload=json.loads(row['payload'])
        attempt=self.state.attempted(kind,row['id'],now+2)
        response=None; receipt=None; error=None; terminal=False
        try:
            path='/v1/predictions' if kind=='prediction' else '/v1/agent-events'
            timeout=3 if deadline is None else min(3,max(.01,deadline-time.time()))
            response=self.client.post(path,content=row['payload'].encode(),headers={'Content-Type':'application/json'},timeout=timeout)
            if response.status_code in (200,201):
                try: obj=response.json()
                except ValueError: obj={}
                if isinstance(obj,dict) and obj.get('status')=='ACCEPTED' and obj.get('receipt_id'):
                    receipt=obj
                else: error='missing accepted receipt'
            else:
                error='http_'+str(response.status_code)
                terminal=response.status_code not in (429,503) and response.status_code<500
        except httpx.HTTPError as exc:
            error=type(exc).__name__
        status=response.status_code if response is not None else None
        self.state.result(kind,row['id'],receipt,terminal,time.time()+retry_delay(response))
        if kind=='evidence' and status==429:
            self.state.put('evidence_retry_at',time.time()+retry_delay(response))
        record={'timestamp_utc':utc(),'payload':payload,'http_status':status,'receipt':receipt,'error':error}
        if kind=='prediction':
            record.update(roll_no=self.s.roll_no,session_id=self.s.session_id,event_id=payload['event_id'],attempt_no=attempt)
            self.state.append('predictions.jsonl',record)
            atomic_json(self.s.evidence/'latest_prediction.json',payload)
            if receipt:
                self.rt.metrics.predictions.labels(status=payload['status']).inc()
                self.rt.last_receipt_id=receipt['receipt_id']
                self.state.put('last_receipt_id',receipt['receipt_id'])
            else: self.rt.metrics.submission_failures.inc()
            self.emit(payload['event_id'],'SUBMIT','ACCEPTED' if receipt else 'FAILED',
                      {'http_status':status,'attempt_no':attempt,'receipt_id':receipt['receipt_id'] if receipt else None,'error':error},
                      payload['model_version'])
        else:
            self.state.append('agent_receipts.jsonl',record)

    def drain_evidence(self):
        cutoff=self.state.get('evidence_cutoff')
        if cutoff is not None and time.time()>=cutoff: return
        if time.time()<self.state.get('evidence_retry_at',0): return
        for row in self.state.rows('evidence',pending=True):
            if self.stop_event.is_set(): break
            if cutoff is not None and time.time()>=cutoff: break
            self.attempt('evidence',row,cutoff)
            if time.time()<self.state.get('evidence_retry_at',0): break

    def evidence_loop(self):
        while not self.stop_event.is_set():
            try: self.drain_evidence()
            except Exception: pass  # durable outbox retries on next iteration
            cutoff=self.state.get('evidence_cutoff')
            if self.state.get('finished') and cutoff is not None and time.time()>=cutoff: break
            self.stop_event.wait(1)

    def schedule_training(self,event,bars,trigger):
        if self.future is not None and not self.future.done(): return
        if self.retrainer is None: return
        pending=self.state.get('pending_retrain')
        if not pending: return
        data_hash=snapshot_sha256(bars)
        if pending.get('last_attempt_hash')==data_hash: return
        pending['last_attempt_hash']=data_hash
        self.state.put('pending_retrain',pending)
        self.future=self.pool.submit(self.run_training,bars,pending)

    def run_training(self,bars,pending):
        event=pending['event_id']
        try:
            result=self.retrainer(bars,self.s, pending)
            candidate=result['candidate']
            details={'trigger_evidence_id':pending['trigger_evidence_id'],'data_sha256':candidate['data_sha256'],
                     'trained_through':candidate['trained_through'],'mlflow_run_id':candidate['mlflow_run_id']}
            self.emit(event,'TRAIN','COMPLETED',details,candidate['model_version'])
            self.emit(event,'QUALITY_CHECK','PASS' if candidate['quality_gate']['passed'] else 'FAIL',
                      dict(details,gate=candidate['quality_gate'],candidate=candidate['validation_metrics'],
                           incumbent=candidate['incumbent_metrics'],baseline=candidate['baseline_metrics']),candidate['model_version'])
            promoted=result['promoted']
            self.emit(event,'PROMOTE' if promoted else 'REJECT','COMPLETED',
                      dict(details,old_version=candidate['incumbent_version'],new_version=candidate['model_version'],
                           model_sha256=candidate['model_sha256'],serving_version=result['serving_version']),candidate['model_version'])
            self.rt.metrics.retrains.labels(outcome='promoted' if promoted else 'rejected').inc()
            self.state.put('pending_retrain',None)
        except InsufficientData as exc:
            self.emit(event,'TRAIN','BLOCKED',{'reason':str(exc),'trigger_evidence_id':pending['trigger_evidence_id'],'data_sha256':snapshot_sha256(bars),'label_cutoff':bars[-1]['date']})
        except Exception as exc:
            self.rt.metrics.retrains.labels(outcome='failed').inc()
            self.emit(event,'TRAIN','FAILED',{'error':type(exc).__name__,'trigger_evidence_id':pending['trigger_evidence_id'],'data_sha256':snapshot_sha256(bars),'label_cutoff':bars[-1]['date']})
            # Keep pending; retry on new data rather than busy looping.

    def process(self,s):
        event=s['event_id']; deadline=epoch(s['deadline_utc'])
        self.rt.last_event_id=event; self.state.put('last_event_id',event)
        existing=self.state.row('prediction',event)
        if existing:
            self.attempt('prediction',existing,deadline)
            history=self.state.get('history')
            if history and history[-1]['date']==s['as_of']:
                self.schedule_training(event,history,None)
            return
        if time.time()>=deadline: return
        start=time.monotonic()
        bars,raw=self.fetch(s,deadline)
        if raw is None:
            # A changed event identity is not a prediction decision.
            return
        digest=None; reason='OK'; prediction=None; manifest=None; drift=False
        try:
            digest=snapshot_sha256(bars)
        except (ValueError,TypeError,KeyError,OverflowError):
            pass
        try:
            merged=self.history(bars,s['as_of'])
            if digest is None: raise DataError('snapshot cannot be canonically hashed')
        except (DataError,TypeError,ValueError,KeyError,IndexError) as exc:
            reason='INVALID_DATA'
            self.rt.metrics.validation_failures.inc()
            self.emit(event,'VALIDATE','FAILED',{'error':type(exc).__name__,'raw_snapshot':raw,'data_sha256':digest})
            self.emit(event,'DRIFT_CHECK','SKIPPED_INVALID_DATA',{'reason':'INVALID_DATA'})
            drift=bool(self.state.get('signals',[]))
        else:
            self.emit(event,'VALIDATE','PASS',{'rows':len(bars),'data_sha256':digest,'raw_snapshot':raw})
            self.settle(merged)
            model,manifest=self.rt.model()
            if manifest and manifest['trained_through']>s['as_of']:
                model,manifest=None,None
            result=drift_check(merged,manifest,self.state.outcomes())
            drift=result['detected']
            self.state.put('last_drift',result)
            self.rt.metrics.drift.set(int(drift))
            eid=self.emit(event,'DRIFT_CHECK','DETECTED' if drift else 'CLEAR',result,manifest['model_version'] if manifest else None)
            previous=self.state.get('signals',[])
            if set(result['signals'])-set(previous):
                existing_pending=self.state.get('pending_retrain')
                if not existing_pending:
                    request=self.emit(event,'RETRAIN_REQUESTED','QUEUED',{'trigger_evidence_id':eid,'data_sha256':digest,
                       'label_cutoff':s['as_of'],'signals':result['signals']},manifest['model_version'] if manifest else None)
                    self.state.put('pending_retrain',{'event_id':event,'trigger_evidence_id':eid,'request_evidence_id':request})
                else:
                    self.emit(event,'RETRAIN_REQUESTED','COALESCED',{'trigger_evidence_id':eid,'pending':existing_pending})
            self.state.put('signals',result['signals'])
            if model is None:
                reason='MODEL_UNAVAILABLE'
                if self.future is None or self.future.done(): self.future=self.pool.submit(self.bootstrap)
            else:
                try:
                    prediction=predict_latest(model,merged)
                    base=float(latest_features(merged).up60.iloc[0])
                    self.state.put('baseline:'+event,base)
                except ValueError: reason='INSUFFICIENT_DATA'
        if reason!='OK':
            prediction=None
        payload={'schema_version':'1.0','roll_no':self.s.roll_no,'session_id':self.s.session_id,'event_id':event,
                 'symbol':'NVDA','as_of':s['as_of'],'target_date':s['next_session'],
                 'status':'PREDICTED' if prediction else 'ABSTAINED',
                 'direction':prediction['direction'] if prediction else None,
                 'probability_up':prediction['probability_up'] if prediction else None,
                 'model_version':manifest['model_version'] if manifest else None,
                 'model_sha256':manifest['model_sha256'] if manifest else None,
                 'trained_through':manifest['trained_through'] if manifest else None,
                 'data_sha256':digest,'drift_detected':drift,'reason_code':reason}
        self.emit(event,'PREDICT' if prediction else 'ABSTAIN','COMPLETED',{'reason_code':reason,'data_sha256':digest},payload['model_version'])
        row=self.state.enqueue('prediction',event,payload)
        self.attempt('prediction',row,deadline)
        self.rt.metrics.latency.observe(time.monotonic()-start)
        if reason!='INVALID_DATA':
            self.schedule_training(event,merged,None)

    def step(self):
        if time.time()<self.state.get('get_retry_at',0): return self.s.poll_seconds
        s=self.session()
        phase=s['phase']; self.rt.state=phase
        if phase=='OPEN':
            self.process(s)
        elif phase=='WAITING':
            if self.rt.model()[0] is None and (self.future is None or self.future.done()):
                self.future=self.pool.submit(self.bootstrap)
        elif phase=='CLOSED':
            row=self.state.row('prediction',s.get('event_id'))
            if row and row['attempts'] and not row['receipt'] and not row['terminal']:
                # Identical retry may recover an accepted receipt; never create a decision in CLOSED.
                self.attempt('prediction',row)
        elif phase=='FINISHED':
            bars,raw=self.fetch(s)
            if raw is not None:
                try:
                    merged=self.history(bars,s['as_of'])
                    self.settle(merged)
                except (DataError,ValueError,TypeError,KeyError,IndexError):
                    self.rt.metrics.validation_failures.inc()
                    self.emit(None,'VALIDATE','FAILED',{'raw_snapshot':raw,'phase':'FINISHED'})
                else:
                    self.schedule_training(None,merged,None)
                if self.state.get('evidence_cutoff') is None:
                    self.state.put('evidence_cutoff',time.time()+600)
                self.state.put('finished',True)
        try: interval=float(s.get('poll_seconds') or self.s.poll_seconds)
        except (ValueError,TypeError): interval=self.s.poll_seconds
        return interval if math.isfinite(interval) and interval>0 else self.s.poll_seconds

    def bootstrap(self):
        try: self.trainer(replace(self.s,mode='offline'),force_check=False)
        except Exception as exc: self.emit(None,'ERROR','BOOTSTRAP_FAILED',{'error':type(exc).__name__})

    def run(self):
        if self.rt.model()[0] is None:
            self.future=self.pool.submit(self.bootstrap)
        while not self.stop_event.is_set() and not self.state.get('finished',False):
            try: interval=self.step()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (401,403):
                    self.rt.state='AUTH_ERROR'
                    self.emit(self.rt.last_event_id,'ERROR','AUTH_ERROR',{'http_status':exc.response.status_code})
                    break
                self.emit(self.rt.last_event_id,'ERROR','POLL_FAILED',{'http_status':exc.response.status_code})
                interval=self.s.poll_seconds
            except Exception as exc:
                self.emit(self.rt.last_event_id,'ERROR','POLL_FAILED',{'error':type(exc).__name__})
                interval=self.s.poll_seconds
            self.stop_event.wait(interval)
        if self.state.get('finished',False):
            self.rt.state='FINISHED'
            history=self.state.get('history')
            if history: self.schedule_training(None,history,None)

    def start(self):
        self.worker=threading.Thread(target=self.run,daemon=True,name='replay-poll')
        self.evidence_worker=threading.Thread(target=self.evidence_loop,daemon=True,name='replay-evidence')
        self.worker.start(); self.evidence_worker.start()

    def close(self):
        self.stop_event.set()
        for worker in (self.worker,self.evidence_worker):
            if worker: worker.join(timeout=5)
        self.pool.shutdown(wait=True)
        self.client.close()
