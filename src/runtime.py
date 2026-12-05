"""Configuration and offline startup shared by API and deployment commands."""
import fcntl
import os
from dataclasses import dataclass
from pathlib import Path

from src.data import load_csv, snapshot_sha256
from src.lifecycle import ModelStore


@dataclass(frozen=True)
class Settings:
    roll_no: str
    mode: str
    dataset: Path
    evidence: Path
    market_url: str = ''
    market_token: str = ''
    session_id: str = ''
    poll_seconds: float = 5
    bars_limit: int = 750

    @classmethod
    def from_env(cls):
        roll = os.getenv('ROLL_NO', '').strip()
        mode = os.getenv('DATA_MODE', 'offline')
        url = os.getenv('MARKET_API_URL', '')
        token = os.getenv('MARKET_API_TOKEN', '')
        session = os.getenv('SESSION_ID', '')
        poll = float(os.getenv('POLL_SECONDS', '5'))
        limit = int(os.getenv('BARS_LIMIT', '750'))
        if not roll or mode not in ('offline', 'replay') or not 0 < poll < float('inf') or not 1 <= limit <= 1500:
            raise ValueError('invalid runtime configuration')
        if mode == 'replay' and not (url and token and session):
            raise ValueError('replay requires MARKET_API_URL, MARKET_API_TOKEN and SESSION_ID')
        return cls(roll, mode, Path(os.getenv('DATASET_PATH', 'data/nvda.csv')),
                   Path(os.getenv('EVIDENCE_PATH', 'evidence/runtime')), url, token, session, poll, limit)

    @property
    def model_root(self):
        return self.evidence / 'lifecycle'


def train_offline(settings, force_check=True):
    """One writer per volume; unchanged data is an explicit no-op."""
    if settings.mode != 'offline':
        raise ValueError('replay training requires the replay agent')
    from scripts.train import lineage_for
    from src.tracking import train_tracked
    settings.evidence.mkdir(parents=True, exist_ok=True)
    with (settings.evidence / 'lifecycle.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        store = ModelStore(settings.model_root)
        _, old = store.active()
        if old and not force_check:
            return {'status': 'already_ready', 'serving_version': old['model_version']}
        bars = load_csv(settings.dataset)
        if old and old['data_sha256'] == snapshot_sha256(bars):
            return {'status': 'unchanged_data', 'serving_version': old['model_version']}
        return train_tracked(bars, settings.model_root, lineage_for(settings.dataset),
                             'offline_update' if old else 'offline_bootstrap')

def train_replay(bars, settings, pending):
    """Train from a verified, immutable visible snapshot only; one writer per volume."""
    from src.tracking import train_tracked
    from src.lifecycle import atomic_json
    if settings.mode != 'replay':
        raise ValueError('replay training requires replay mode')
    digest = snapshot_sha256(bars)
    archive = settings.evidence / 'training_snapshots' / (digest + '.json')
    atomic_json(archive, bars)
    with (settings.evidence / 'lifecycle.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return train_tracked(bars, settings.model_root,
            {'snapshot_path':str(archive.relative_to(settings.evidence)), 'canonical_sha256':digest,
             'source':'authoritative_replay', 'trigger_evidence_id':pending['trigger_evidence_id']},
            'replay_drift')
