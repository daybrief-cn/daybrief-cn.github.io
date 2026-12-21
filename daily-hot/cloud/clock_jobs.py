"""Queue the next publication on GitHub before its deadline (Beijing time)."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
from time import sleep

from watchdog import CN, check, request

CLOCK = 'actions/workflows/daily-hot-clock.yml'
SLOTS = ((12, 10), (20, 0))


def next_slot(now):
    for h, m in SLOTS:
        target = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if target > now:
            return target
    return (now + timedelta(days=1)).replace(hour=12, minute=10, second=0, microsecond=0)


def prepare(now, at):
    if at == 'start':
        # Bootstrap once through the same server-side wait gate as a regular issue.
        target = now + timedelta(minutes=2)
    else:
        target = datetime.strptime(at, '%Y-%m-%d %H:%M').replace(tzinfo=CN)
        if (target.hour, target.minute) not in SLOTS or target > next_slot(now):
            raise ValueError('Only the next edition can be queued')
    minutes = max(0, int((target - now).total_seconds() // 60))
    hours, minutes = divmod(minutes, 180)
    halves, minutes = divmod(minutes, 30)
    fine = minutes // 5 * 5
    if minutes in (2, 3, 4):
        fine = 2
    return dict(target=target.isoformat(), long=hours * 180, medium=halves * 30, short=fine)


def arm(now, api, token):
    at = next_slot(now).strftime('%Y-%m-%d %H:%M')
    runs = json.loads(request(api + CLOCK + '/runs?branch=main&per_page=30', token))
    for run in runs['workflow_runs']:
        if run['display_title'] == 'Daily Hot clock ' + at and run['status'] != 'completed':
            return f'Already queued for {at} Beijing time: {run["html_url"]}'
    request(api + CLOCK + '/dispatches', token, {'ref': 'main', 'inputs': {'at': at}})
    return f'Queued for {at} Beijing time.'


def wake(target):
    remaining = (target - datetime.now(CN)).total_seconds()
    # Hours of waiting happen off-runner. Never allow missing gates to start a loop.
    if remaining > 305:
        raise ValueError('GitHub wait timer did not run; refusing early dispatch')
    if remaining > 0:
        sleep(remaining)
    if datetime.now(CN) < target:
        raise ValueError('Deadline not reached')


def maintain():
    api = 'https://api.github.com/repos/' + os.environ['GITHUB_REPOSITORY'] + '/'
    token = os.environ['GH_TOKEN']
    now = datetime.now(CN)
    try:
        message = arm(now, api, token)
        print(message, flush=True)
    finally:
        current = check(now, api, token, os.environ.get('PROBE') == 'true')
        print(current, flush=True)
    Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(message + '\n\n' + current + '\n', encoding='utf8')


if __name__ == '__main__':
    if sys.argv[1] == 'prepare':
        plan = prepare(datetime.now(CN), os.environ['AT'])
        print(plan)
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf8') as out:
            for key, value in plan.items():
                print(f'{key}={value}', file=out)
    else:
        if sys.argv[1] == 'wake':
            wake(datetime.fromisoformat(os.environ['TARGET']))
        maintain()
