"""Render non-secret Alertmanager config; write webhook only to a private runtime volume."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit


def configure(directory=Path('/config')):
    directory.mkdir(parents=True, exist_ok=True)
    secret = directory / 'slack-webhook'
    url = os.environ.get('SLACK_WEBHOOK_URL', '').strip()
    receiver = {'name': 'local'}
    if url:
        parts = urlsplit(url)
        if parts.scheme != 'https' or not parts.netloc:
            raise ValueError('Slack webhook must use HTTPS')
        secret.write_text(url, encoding='utf-8')
        secret.chmod(0o644)  # Alertmanager container runs as a different UID; volume is private.
        slack = {'api_url_file': str(secret), 'send_resolved': True}
        channel = os.getenv('SLACK_CHANNEL', '').strip()
        if channel:
            slack['channel'] = channel
        receiver = {'name': 'slack', 'slack_configs': [slack]}
    elif secret.exists():
        secret.unlink()
    config = {'global': {'resolve_timeout': '5m'},
              'route': {'receiver': receiver['name'], 'group_by': ['alertname'],
                        'group_wait': '5s', 'group_interval': '30s', 'repeat_interval': '1h'},
              'receivers': [receiver]}
    (directory/'alertmanager.yml').write_text(json.dumps(config, indent=2), encoding='utf-8')
    print('Alertmanager receiver configured:', receiver['name'])


if __name__ == '__main__':
    configure()
