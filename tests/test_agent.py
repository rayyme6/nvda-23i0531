"""Local HTTP contract fixtures only. No instructor API requests."""
import json
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient
from src.agent import ReplayAgent
from src.api import Runtime, create_app
from src.data import load_csv, snapshot_sha256
from src.lifecycle import ModelStore, evaluate_candidate
from src.runtime import Settings


@pytest.fixture(scope='module')
def market():
    b=load_csv('data/nvda.csv')
    return b,evaluate_candidate(b[:1200])


class MockMarket:
    def __init__(self,bars):
        self.bars=bars
        self.phase='OPEN'
        self.i=len(bars)-2
        self.failures=[]
        self.requests=[]
        self.accepted={}
        self.evidence={}
        self.mismatch=False
        self.invalid=False
        self.null_bars=False
        self.deadline=datetime.now(timezone.utc)+timedelta(seconds=90)

    def session(self):
        return {'session_id':'local-mock','symbol':'NVDA','mode':'REPLAY','phase':self.phase,
                'event_id':None if self.phase=='FINISHED' else 'evt-'+str(self.i),
                'as_of':self.bars[-1 if self.phase=='FINISHED' else self.i]['date'],
                'next_session':None if self.phase=='FINISHED' else self.bars[self.i+1]['date'],
                'deadline_utc':self.deadline.isoformat(),'poll_seconds':.05,
                'evidence_deadline_utc':(self.deadline+timedelta(minutes=10)).isoformat()}

    def snapshot(self):
        s=self.session()
        rows=[dict(x) for x in self.bars[:None if self.phase=='FINISHED' else self.i+1]]
        rows=rows[-750:]
        if self.invalid: rows[-1]['volume']=-1
        return dict(session_id=s['session_id'],event_id='mismatch' if self.mismatch else s['event_id'],
                    as_of=s['as_of'],bars=None if self.null_bars else rows)

    def __call__(self,request):
        assert request.headers['authorization']=='Bearer local-test-token'
        path=request.url.path
        self.requests.append((path,request.content))
        if path=='/v1/session': return httpx.Response(200,json=self.session())
        if path=='/v1/bars': return httpx.Response(200,json=self.snapshot())
        obj=json.loads(request.content)
        assert request.headers['content-type']=='application/json'
        if path=='/v1/agent-events':
            key=obj['evidence_id']
            old=self.evidence.setdefault(key,obj)
            assert old==obj
            return httpx.Response(201,json={'status':'ACCEPTED','receipt_id':'e-'+key,'accepted_at':datetime.now(timezone.utc).isoformat()})
        assert path=='/v1/predictions'
        assert obj['session_id']=='local-mock' and obj['roll_no']=='test-roll'
        assert obj['event_id']==self.session()['event_id']
        assert obj['target_date']==self.session()['next_session']
        if self.failures:
            failure=self.failures.pop(0)
            if failure=='accepted_timeout':
                self.accepted[obj['event_id']]=obj
                raise httpx.ReadTimeout('fixture timeout',request=request)
            if failure==429:
                return httpx.Response(429,headers={'Retry-After':'10'},json={})
            return httpx.Response(failure,json={})
        key=obj['event_id']
        existed=key in self.accepted
        if existed and self.accepted[key]!=obj: return httpx.Response(409,json={})
        self.accepted[key]=obj
        return httpx.Response(200 if existed else 201,json={'status':'ACCEPTED','receipt_id':'p-'+key,'accepted_at':datetime.now(timezone.utc).isoformat()})


def setup(tmp_path,market):
    bars,(model,info)=market
    s=Settings('test-roll','replay',Path('data/nvda.csv'),tmp_path,
               'http://local.test','local-test-token','local-mock',.05,750)
    store=ModelStore(s.model_root)
    manifest=store.save(model,dict(info,model_version='nvda-test',mlflow_run_id='unit-test-only',incumbent_version=None))
    assert store.apply(manifest)
    mock=MockMarket(bars)
    rt=Runtime(s)
    return s,mock,rt


def agent(rt,mock):
    return ReplayAgent(rt,transport=httpx.MockTransport(mock))


def test_open_duplicate_and_evidence(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    a=agent(rt,m)
    try:
        a.step(); a.step(); a.drain_evidence()
        assert len(m.accepted)==1
        p=next(iter(m.accepted.values()))
        assert p['status']=='PREDICTED'
        assert p['direction']==('UP' if p['probability_up']>.5 else 'DOWN')
        assert p['data_sha256']==snapshot_sha256(m.snapshot()['bars'])
        assert p['trained_through']<=p['as_of']
        assert p['model_sha256']==rt.model()[1]['model_sha256']
        assert sum(path=='/v1/predictions' for path,_ in m.requests)==1
        assert {'FETCH','VALIDATE','DRIFT_CHECK','PREDICT','SUBMIT'} <= {x['action'] for x in m.evidence.values()}
        assert 'local-test-token' not in (tmp_path/'predictions.jsonl').read_text()
    finally: a.close()


def test_accepted_timeout_restart_identical_payload(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    m.failures=['accepted_timeout']
    a=agent(rt,m)
    try:
        a.step()
        key=m.session()['event_id']
        row=a.state.row('prediction',key)
        assert row['attempts']==1 and row['receipt'] is None
        a.state.result('prediction',key,retry_at=0)
    finally: a.close()
    b=agent(Runtime(s),m)
    try:
        b.step(); b.step()
        payloads=[content for path,content in m.requests if path=='/v1/predictions']
        assert len(payloads)==2 and payloads[0]==payloads[1]
        assert b.state.row('prediction',key)['receipt']
    finally: b.close()


@pytest.mark.parametrize('null_bars',[False,True])
def test_invalid_abstains_and_archives(tmp_path,market,null_bars):
    s,m,rt=setup(tmp_path,market)
    m.invalid=True; m.null_bars=null_bars
    a=agent(rt,m)
    try:
        a.step(); a.drain_evidence()
        p=next(iter(m.accepted.values()))
        assert p['status']=='ABSTAINED' and p['reason_code']=='INVALID_DATA'
        assert p['probability_up'] is None and p['direction'] is None
        if not null_bars: assert p['data_sha256']==snapshot_sha256(m.snapshot()['bars'])
        raw=list((a.state.directory/'raw').glob('*.json'))
        assert len(raw)==1 and json.loads(raw[0].read_text())==m.snapshot()
        assert any(x['action']=='VALIDATE' and x['outcome']=='FAILED' for x in m.evidence.values())
        assert any(x['action']=='DRIFT_CHECK' for x in m.evidence.values())
    finally: a.close()


def test_identity_mismatch_then_repair(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    m.mismatch=True
    a=agent(rt,m)
    try:
        a.step(); assert not m.accepted
        m.mismatch=False
        a.step(); assert len(m.accepted)==1
        assert len(list((a.state.directory/'raw').glob('*.json')))==2
    finally: a.close()


def test_retry_after_and_deadline(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    m.failures=[429]
    a=agent(rt,m)
    try:
        a.step()
        key=m.session()['event_id']
        assert a.state.row('prediction',key)['retry_at']>time.time()+8
        a.step()
        assert sum(path=='/v1/predictions' for path,_ in m.requests)==1
        a.state.result('prediction',key,retry_at=0)
        m.deadline=datetime.now(timezone.utc)-timedelta(seconds=1)
        a.step()
        assert not m.accepted
    finally: a.close()


def test_finished_settles_and_closed_no_new_decision(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    a=agent(rt,m)
    try:
        m.phase='CLOSED'; a.step(); assert not m.accepted
        m.phase='OPEN'; a.step(); assert len(m.accepted)==1
        assert not a.state.outcomes()
        m.phase='FINISHED'; a.step()
        assert a.state.get('finished') is True
        y=int(m.bars[-1]['close']>m.bars[-2]['close'])
        assert a.state.outcomes()[0]['truth']==y
        assert len(m.accepted)==1
        a.drain_evidence()
        assert not a.state.rows('evidence',pending=True)
    finally: a.close()


def test_authoritative_repair(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    a=agent(rt,m)
    try:
        rows=m.snapshot()['bars']
        original=a.history(rows,rows[-1]['date'])
        repaired=[dict(x) for x in rows]
        repaired[-2]['volume']+=10
        updated=a.history(repaired,repaired[-1]['date'])
        assert len(updated)==len(original)
        assert updated[-2]['volume']==original[-2]['volume']+10
    finally: a.close()


def test_replay_autostarts_in_api(tmp_path,market):
    s,m,rt=setup(tmp_path,market)
    with TestClient(create_app(s,replay_transport=httpx.MockTransport(m))) as client:
        end=time.monotonic()+8
        while time.monotonic()<end and not m.accepted: time.sleep(.05)
        assert m.accepted
        assert client.get('/ready').status_code==200
        assert client.get('/prediction/latest').json()['status']=='PREDICTED'
        assert client.get('/agent/status').json()['last_event_id']==m.session()['event_id']
