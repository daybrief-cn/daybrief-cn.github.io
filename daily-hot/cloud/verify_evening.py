"""Audit the Dec 20 evening edition using public Pages data and aggregate runner logs."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from time import sleep, time_ns
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


DAY = '2026-12-20'
CN = timezone(timedelta(hours=8))
REPO = 'daybrief-cn/daybrief-cn.github.io'
API = f'https://api.github.com/repos/{REPO}/'
PAGES = 'https://daybrief-cn.github.io/'
OFFICIAL = {'央视网', '新华网', '中国政府网', '中国军网'}
MARKER = 'Daily Hot usage: '


def request(url, authenticated=False):
    req = Request(url, headers={'User-Agent': 'Daily Hot edition verification'})
    if authenticated:
        req.add_unredirected_header('Authorization', 'Bearer ' + os.environ['GH_TOKEN'])
    with urlopen(req, timeout=15) as response:
        return response.read()


def live_check():
    index = json.loads(request(PAGES + 'data/index.json?' + str(time_ns())))
    ref = index['editions'][0]
    if (ref['date'], ref['slot']) != (DAY, 'evening'):
        return ref, None
    edition = json.loads(request(PAGES + 'data/' + ref['file']))
    homepage = request(PAGES + '?' + str(time_ns()))
    if (edition['date'], edition['slot']) != (DAY, 'evening') or '每日热点'.encode() not in homepage:
        raise ValueError('公网首页与晚报索引不一致')
    return ref, edition


def verify_runs():
    params = urlencode({'branch': 'main', 'per_page': 25,
                        'created': f'{DAY}T12:00:00Z..{DAY}T15:00:00Z'})
    endpoint = API + 'actions/workflows/daily-hot.yml/runs?' + params
    runs = json.loads(request(endpoint, True))['workflow_runs']
    successful = []
    measurements = []
    unresolved = 0
    lines = []
    for run in sorted(runs, key=lambda row: row['created_at']):
        if run['event'] not in ('schedule', 'workflow_dispatch', 'push'):
            continue
        trigger = {'schedule':'定时触发', 'workflow_dispatch':'手动触发', 'push':'提交触发'}[run['event']]
        started = datetime.fromisoformat(run['created_at']).astimezone(CN).strftime('%H:%M:%S')
        if run['status'] != 'completed':
            unresolved += 1
            lines.append(f"- [{started} {trigger}]({run['html_url']})，当前 {run['status']}。")
            continue
        jobs = json.loads(request(run['jobs_url'], True))['jobs']
        if any(job['name'] == 'deploy' and job['conclusion'] == 'success' for job in jobs):
            successful.append(run)
        runner = next((job for job in jobs if job['name'] == 'build' and job.get('runner_name')), None)
        suffix = f"。构建执行器为 `{runner['runner_name']}`" if runner else ''
        lines.append(f"- [{started} {trigger}]({run['html_url']})，结果 {run['conclusion']}{suffix}。")
        if not runner:
            continue
        job_id = runner['id']
        try:
            logs = request(API + f'actions/jobs/{job_id}/logs', True).decode('utf8', errors='replace')
            for line in logs.splitlines():
                if MARKER in line:
                    measurements.append((run, json.loads(line.split(MARKER, 1)[1])))
        except (OSError, ValueError) as error:
            unresolved += 1
            lines.append(f"  用量日志暂时无法读取（{type(error).__name__}）。")
    return successful, measurements, unresolved, lines


def check():
    now = datetime.now(CN)
    if now.date().isoformat() != DAY:
        return '此验收仅适用于 2026 年 12 月 20 日晚报。', True
    ref, edition = live_check()
    successful, usage, unresolved, lines = verify_runs()
    if now.hour < 20:
        return (f"[公网]({PAGES})和 GitHub Actions 记录均可读取。"
                f"当前是 {ref['date']} {ref['slot']}，等待北京时间 20:00 出刊。", True)
    if successful and edition is None:
        for _ in range(4):
            sleep(10)
            ref, edition = live_check()
            if edition is not None:
                break
    report = ['## 12 月 20 日晚报验收', '', *(lines or ['尚未看到今晚的工作流记录。']), '']
    top = []
    if edition:
        top = [event for event in edition['events'] if event['id'] in edition['top']]
        official = sum(event['sources'][0]['platform'] in OFFICIAL for event in top)
        full = sum(bool(event.get('article', {}).get('blocks')) for event in top)
        ai = sum(bool(event.get('ai')) for event in top)
        report.append(f"[原网址]({PAGES})显示 {edition['updated_at']} 晚报。要闻 {len(top)} 条，"
                      f"国内新闻站 {official} 条，站内正文 {full} 条，AI 摘要 {ai} 条。")
    else:
        report.append(f"[原网址]({PAGES})首页最新一期仍为 {ref['date']} {ref['slot']}。")
    report.append('')
    if usage:
        totals = {field: sum(numbers.get(field, 0) for _, numbers in usage)
                  for field in ('calls', 'hit', 'miss', 'output', 'unknown', 'estimated_yuan')}
        report.append(f"当晚运行记录到 DeepSeek 响应 {totals['calls']} 次。"
                      f"输入 {totals['hit'] + totals['miss']:,} tokens（缓存命中 {totals['hit']:,}），"
                      f"输出 {totals['output']:,} tokens，估算 ¥{totals['estimated_yuan']:.6f}。"
                      "实际扣费以 DeepSeek 账单为准。")
        if totals['unknown'] or unresolved:
            report.append('有运行或响应的用量未核全，当前合计仅包含可读取的记录。')
    else:
        report.append('尚无可核实的用量记录。')
    fresh = max((numbers.get('top_new_ai', 0) for run, numbers in usage
                 if numbers.get('edition_file') == ref['file']
                 and any(job['created_at'] >= run['created_at'] for job in successful)), default=0)
    if fresh:
        report.append(f'成功发布的简报含 {fresh} 条本晚新生成并进入十条要闻的 AI 摘要。')
    passed = bool(successful and edition and len(top) == 10 and official and full and ai and fresh and not unresolved)
    scheduled = any(run['event'] == 'schedule' for run in successful)
    if not scheduled:
        report.append('尚未验证 GitHub 定时触发成功完成部署。')
    report.append('\n**晚报内容与发布验收通过。**' if passed else '\n**尚未核齐全部验收项。**')
    final_check = (now.hour, now.minute) >= (21, 45)
    return '\n'.join(report), (passed and scheduled) or not final_check


if __name__ == '__main__':
    try:
        message, passed = check()
    except (OSError, ValueError, KeyError, IndexError) as error:
        details = f' HTTP {error.code}' if isinstance(error, HTTPError) else ''
        message, passed = f'验收请求失败（{type(error).__name__}{details}）。', False
    print(message)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with Path(summary).open('a', encoding='utf8') as output:
            output.write(message + '\n')
    raise SystemExit(0 if passed else 1)
