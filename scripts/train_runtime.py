import json
from src.runtime import Settings, train_offline, train_replay
from src.replay_state import ReplayState

if __name__ == '__main__':
    s = Settings.from_env()
    if s.mode == 'offline':
        result = train_offline(s)
    else:
        state = ReplayState(s)
        bars = state.get('history')
        if not bars:
            raise ValueError('no validated visible replay data')
        # Explicit operator command is for development verification only.
        result = train_replay(bars, s, {'trigger_evidence_id':'operator-development-check'})
    print(json.dumps(result, indent=2, allow_nan=False))
