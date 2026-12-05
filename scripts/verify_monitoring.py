"""Verify real local monitoring. Deliberately stop API only during offline development."""
import argparse
import base64
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def get(url, auth=None):
    headers={}
    if auth:
        headers['Authorization']='Basic '+base64.b64encode(auth.encode()).decode()
    with urlopen(Request(url,headers=headers),timeout=5) as r:
        return r.read().decode()


def wait(fn,timeout=120):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            result=fn()
            if result: return result
        except (OSError,ValueError,KeyError): pass
        time.sleep(2)
    raise RuntimeError('verification timed out: '+fn.__name__)


def query(expr):
    obj=json.loads(get('http://localhost:9090/api/v1/query?'+urlencode({'query':expr})))
    assert obj['status']=='success'
    return obj['data']['result']


def firing():
    data=json.loads(get('http://localhost:9090/api/v1/alerts'))
    return any(a['labels']['alertname']=='NVDAAPIUnavailable' and a['state']=='firing' for a in data['data']['alerts'])


def routed():
    alerts=json.loads(get('http://localhost:9093/api/v2/alerts'))
    return any(a['labels']['alertname']=='NVDAAPIUnavailable' and a['status']['state']=='active' for a in alerts)


def slack_counts():
    lines=get('http://localhost:9093/metrics').splitlines()
    def value(name):
        return sum(float(l.rsplit(' ',1)[1]) for l in lines if l.startswith(name+'{') and 'integration="slack"' in l)
    return {'total':value('alertmanager_notifications_total'),'failed':value('alertmanager_notifications_failed_total')}


def compose(*args):
    subprocess.run(['docker','compose',*args],check=True,stdout=subprocess.DEVNULL)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--slack',action='store_true')
    args=p.parse_args()
    status=json.loads(wait(lambda:get('http://localhost:8000/agent/status')))
    if status['state']!='OFFLINE_READY':
        raise RuntimeError('alert test must be performed in offline development only')
    wait(lambda: any(float(x['value'][1])==1 for x in query('up{job="nvda-api"}')))
    wait(lambda: get('http://localhost:9093/-/ready'))
    password=os.getenv('GRAFANA_ADMIN_PASSWORD','admin')
    dashboard=json.loads(wait(lambda:get('http://localhost:3000/api/dashboards/uid/nvda-ops','admin:'+password)))['dashboard']
    checked=[]
    for panel in dashboard['panels']:
        for target in panel['targets']:
            expr=target['expr']
            wait(lambda:query(expr))
            checked.append({'panel':panel['title'],'query':expr})
    print(json.dumps({'timestamp_utc':datetime.now(timezone.utc).isoformat(),
                      'dashboard':dashboard['title'],'queries_verified':checked},indent=2))
    wait(lambda:not firing())
    before=slack_counts() if args.slack else None
    compose('stop','api')
    try:
        wait(firing)
        wait(routed)
        print('Prometheus NVDAAPIUnavailable firing; Alertmanager received active alert.')
        if args.slack:
            def successful_slack():
                after=slack_counts()
                return after if after['total']-before['total'] > after['failed']-before['failed'] else None
            after=wait(successful_slack,180)
            print(json.dumps({'slack_notification_counters_before':before,'after':after,
                              'note':'Confirm the matching message in the approved Slack channel.'}))
        else:
            print('Local route only; no Slack delivery claimed.')
    finally:
        compose('start','api')
    wait(lambda:get('http://localhost:8000/ready'))
    print('API restarted and ready.')


if __name__=='__main__':
    main()
