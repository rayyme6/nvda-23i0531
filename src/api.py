"""Local inspection API and automatic replay worker startup."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from src.data import load_csv
from src.lifecycle import ModelStore, read_json
from src.model import predict_latest
from src.runtime import Settings, train_offline

log = logging.getLogger(__name__)


class Metrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        r = self.registry
        self.predictions = Counter('nvda_predictions_total', 'Accepted central decisions', ['status'], registry=r)
        self.validation_failures = Counter('nvda_data_validation_failures_total', 'Validation failures', registry=r)
        self.drift = Gauge('nvda_drift_detected', 'Actionable drift state', registry=r)
        self.retrains = Counter('nvda_model_retrains_total', 'Retraining outcomes', ['outcome'], registry=r)
        self.latency = Histogram('nvda_prediction_latency_seconds', 'Event processing duration', registry=r)
        self.submission_failures = Counter('nvda_submission_failures_total', 'Failed prediction submissions', registry=r)
        self.psi = Gauge('nvda_drift_psi', 'Population stability index against fitted reference', ['feature'], registry=r)
        self.brier = Gauge('nvda_matured_brier', 'Mean Brier score of matured accepted predictions', registry=r)
        self.baseline_brier = Gauge('nvda_matured_baseline_brier', 'Mean causal baseline Brier score on same outcomes', registry=r)
        self.matured = Gauge('nvda_matured_predictions', 'Number of matured accepted predictions', registry=r)
        self.pending = Gauge('nvda_retraining_pending', 'Pending or running retraining request', registry=r)
        self.evidence_pending = Gauge('nvda_evidence_pending', 'Pending operational evidence records', registry=r)
        from src.drift import WATCH
        for feature in WATCH: self.psi.labels(feature=feature).set(float('nan'))
        self.brier.set(float('nan')); self.baseline_brier.set(float('nan'))
        self.ready = Gauge('nvda_model_ready', 'Local model readiness', registry=r)
        for label in ('PREDICTED', 'ABSTAINED'):
            self.predictions.labels(status=label)
        for label in ('promoted', 'rejected', 'failed'):
            self.retrains.labels(outcome=label)


class Runtime:
    def __init__(self, settings):
        self.settings = settings
        self.store = ModelStore(settings.model_root)
        self.metrics = Metrics()
        self.state = 'STARTING'
        self.last_action = None
        self.last_event_id = None
        self.last_receipt_id = None
        self.agent = None

    def model(self):
        try:
            model, manifest = self.store.active()
            self.metrics.ready.set(int(model is not None and self.state in ('OFFLINE_READY','WAITING','OPEN','CLOSED','FINISHED')))
            return model, manifest
        except Exception:
            self.metrics.ready.set(0)
            return None, None

    def initialize(self, trainer):
        if self.settings.mode == 'replay':
            self.settings.evidence.mkdir(parents=True, exist_ok=True)
            self.state = 'WAITING'
            return
        try:
            self.settings.evidence.mkdir(parents=True, exist_ok=True)
            load_csv(self.settings.dataset)
            trainer(self.settings, force_check=False)
            self.state = 'OFFLINE_READY'
            if self.model()[0] is None:
                self.state = 'MODEL_UNAVAILABLE'
        except Exception as exc:
            self.state = 'STARTUP_ERROR'
            self.last_action = 'ERROR'
            log.error('Offline initialization failed (%s)', type(exc).__name__)


def create_app(settings=None, trainer=train_offline, replay_transport=None):
    @asynccontextmanager
    async def lifespan(app):
        runtime = Runtime(settings or Settings.from_env())
        app.state.runtime = runtime
        await asyncio.to_thread(runtime.initialize, trainer)
        if runtime.settings.mode == 'replay':
            from src.agent import ReplayAgent
            from src.runtime import train_replay
            runtime.agent = ReplayAgent(runtime, transport=replay_transport, trainer=trainer, retrainer=train_replay)
            runtime.agent.start()
        try:
            yield
        finally:
            if runtime.agent:
                await asyncio.to_thread(runtime.agent.close)

    app = FastAPI(title='NVDA Market Intelligence', lifespan=lifespan)

    @app.get('/health')
    def health():
        return {'status': 'ok', 'roll_no': app.state.runtime.settings.roll_no}

    @app.get('/ready')
    def ready():
        rt = app.state.runtime
        model, manifest = rt.model()
        ok = model is not None and rt.state in ('OFFLINE_READY','WAITING','OPEN','CLOSED','FINISHED')
        return JSONResponse({'ready': ok, 'model_version': manifest['model_version'] if manifest else None},
                            status_code=200 if ok else 503)

    @app.get('/prediction/latest')
    def latest():
        path = app.state.runtime.settings.evidence / 'latest_prediction.json'
        rt = app.state.runtime
        if rt.agent:
            event = rt.last_event_id
            row = rt.agent.state.row('prediction', event) if event else None
            if row and row['attempts']:
                import json
                return json.loads(row['payload'])
            rows = [r for r in rt.agent.state.rows('prediction') if r['attempts']]
            if rows:
                import json
                return json.loads(rows[-1]['payload'])
            raise HTTPException(404, 'no attempted prediction in current session')
        if not path.exists():
            raise HTTPException(404, 'no attempted prediction')
        return read_json(path)

    @app.get('/prediction/preview')
    def preview():
        rt = app.state.runtime
        if rt.settings.mode != 'offline' or rt.state != 'OFFLINE_READY':
            raise HTTPException(503, 'offline preview unavailable')
        model, manifest = rt.model()
        if model is None:
            raise HTTPException(503, 'model unavailable')
        return dict(predict_latest(model, load_csv(rt.settings.dataset)), mode='offline',
                    model_version=manifest['model_version'], trained_through=manifest['trained_through'])

    @app.get('/agent/status')
    def status():
        rt = app.state.runtime
        _, manifest = rt.model()
        return {'roll_no': rt.settings.roll_no, 'last_event_id': rt.last_event_id, 'state': rt.state,
                'last_action': rt.last_action, 'model_version': manifest['model_version'] if manifest else None,
                'drift_detected': bool(rt.agent.state.get('signals',[])) if rt.agent else False, 'last_receipt_id': rt.last_receipt_id}

    @app.get('/metrics')
    def metrics():
        rt = app.state.runtime
        rt.model()
        if rt.agent:
            rt.agent.refresh_metrics()
        return Response(generate_latest(rt.metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
