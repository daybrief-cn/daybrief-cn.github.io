"""A separate GitHub-hosted schedule checks Pages and requests recovery when overdue."""
from datetime import datetime, timedelta, timezone
import json
import os
import sys
from pathlib import Path
from time import sleep, time_ns
from urllib.error import URLError
from urllib.request import Request, urlopen


CN = timezone(timedelta(hours=8))
PUBLIC_SITE = 'https://daybrief-cn.github.io/'
WORKFLOW = 'daily-hot.yml'


def expected_key(now):
    minute = now.hour * 60 + now.minute
    if minute >= 20 * 60:
        slot = 1
    elif minute >= 12 * 60 + 10:
        slot = 0
    else:
        return None
    return f'{now.date().isoformat()}-{slot}'


def request(url, token=None, payload=None):
    headers = {'User-Agent': 'Daily Hot recovery check', 'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if payload is not None:
        headers['Content-Type'] = 'application/json'
    body = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(url, data=body, headers=headers), timeout=15) as response:
        return response.read()


def live_key():
    try:
        data = json.loads(request(PUBLIC_SITE + 'data/index.json?' + str(time_ns())))
        return data['editions'][0]['key']
    except (URLError, OSError, ValueError, KeyError, IndexError):
        return None


def verify():
    expected = json.loads(Path(__file__).with_name('latest.json').read_text('utf8'))
    for attempt in range(12):
        try:
            index = json.loads(request(PUBLIC_SITE + 'data/index.json?' + str(time_ns())))
            ref = index['editions'][0]
            if ref['key'] != expected['key'] or ref['updated_at'] != expected['updated_at']:
                raise ValueError('Edition is not visible yet')
            issue = json.loads(request(PUBLIC_SITE + 'data/' + ref['file']))
            top = [event for event in issue['events'] if event['id'] in issue['top']]
            if len(top) != 10 or issue.get('updated_at') != expected['updated_at']:
                raise ValueError('Edition contents are incomplete')
            full = sum(bool(event.get('article', {}).get('blocks')) for event in top)
            ai = sum(bool(event.get('ai')) for event in top)
            return f"Public edition {ref['key']} ({ref['updated_at']}): 10 stories, {full} full articles, {ai} AI summaries."
        except (URLError, OSError, ValueError, KeyError, IndexError):
            if attempt == 11:
                raise
            sleep(10)


def check(now, api, token, probe=False):
    key = expected_key(now)
    if key is None:
        return 'Before the noon edition; no recovery needed.'
    current = live_key()
    if current and current >= key and not probe:
        return f'Edition {current} is already live; no recovery or model request needed.'

    runs = json.loads(request(api + f'actions/workflows/{WORKFLOW}/runs?branch=main&per_page=25', token))
    if any(run['status'] != 'completed' for run in runs['workflow_runs']):
        return f'Edition {key} check: publication is already queued or running.'

    request(api + f'actions/workflows/{WORKFLOW}/dispatches', token,
            {'ref': 'main', 'inputs': {'mode': 'auto'}})
    return f'GitHub requested an auto publication for {key}; live edition before dispatch: {current or "unverified"}.'


if __name__ == '__main__':
    if '--verify' in sys.argv:
        message = verify()
    else:
        repo = os.environ['GITHUB_REPOSITORY']
        api = f'https://api.github.com/repos/{repo}/'
        message = check(datetime.now(CN), api, os.environ['GH_TOKEN'], os.environ.get('PROBE') == 'true')
    print(message)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        Path(summary).write_text(message + '\n', encoding='utf8')
