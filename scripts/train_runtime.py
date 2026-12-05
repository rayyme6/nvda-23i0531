import json
from src.runtime import Settings, train_offline

if __name__ == '__main__':
    print(json.dumps(train_offline(Settings.from_env()), indent=2, allow_nan=False))
