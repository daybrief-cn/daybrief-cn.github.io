"""Extract public service facts while keeping the source prose at its publisher."""

import html
import re
from datetime import date


CHECKED = {
    "https://www.zjzs.net/art/2026/12/16/art_43_12816.html": (
        ("首次报名", "2027 年 1 月 11 日 8:30 至 13 日 16:30 注册。审核通过后可报考科目，截止 1 月 15 日 16:30。"),
        ("已注册考生", "2027 年 1 月 11 日 8:30 至 15 日 16:30 报考科目。"),
    ),
    "https://www.zjzs.net/art/2026/12/18/art_156_12824.html": (
        ("登记对象", "拟在浙江报考的在校中职生、在籍自考生和保留单项合格成绩考生等。"),
        ("怎么办", "先向当地教育考试机构登记。各地公告分别公布登记日期和方式，在校高职生也可咨询所在高校。"),
    ),
    "https://www.zjzs.net/art/2026/12/16/art_53_12814.html": (
        ("专科批次", "未被录取且达到相应最低控制线的考生可填报。志愿填报已于 12 月 18 日 17:00 结束。"),
        ("填报入口", "省教育考试院的成人高校招生报名系统。已填报考生可关注录取结果。"),
    ),
    "https://www.12306.cn/mormhweb/zxdt_news/202612/t20261219_46760.html": (
        ("12 月 20 日", "重庆北 15:36 → 石柱县 17:13（D9922）。石柱县 17:37 → 重庆北 19:05（D9921）。"),
        ("12 月 20 日", "重庆西 20:12 → 巫山 23:02（S5558）。巫山 23:22 → 重庆西次日 01:58（S5559）。"),
        ("12 月 21 日", "成都南 12:45 → 攀枝花南 17:35（C4025）。攀枝花南 18:47 → 成都南 23:57（C4072）。"),
    ),
    "https://rsj.quanzhou.gov.cn/zwgk/zxdt/syzk/202612/t20261204_3348999.htm": (
        ("招聘规模", "计划招聘 285 人。其中市直学校 61 人、晋江市 50 人、南安市 31 人、惠安县 40 人。"),
        ("报名时间", "2026 年 12 月 4 日 8:30 至 12 月 14 日 12:00。该次报名已结束。"),
        ("岗位表", "学校、岗位及专业要求见人社局公告附件 1。已报名人员可在福建就业网查询审核和后续安排。"),
    ),
    "https://kjs.mof.gov.cn/gongzuotongzhi/202612/t20261214_4006444.htm": (
        ("考试月份", "2027 年 5 月举行初级和高级考试，9 月举行中级考试。均为无纸化考试。"),
        ("初级和高级", "各省在 2027 年 1 月 5 日至 27 日内确定报名开始时间。统一报名截止 1 月 27 日 12:00，缴费截止当日 18:00。"),
        ("信息采集", "初级和高级考生须在 2027 年 1 月 26 日 12:00 前完成信息采集。"),
    ),
}

EXPIRED = {
    "https://rsj.quanzhou.gov.cn/zwgk/zxdt/syzk/202612/t20261204_3348999.htm": date(2026, 12, 14),
    "https://www.zjzs.net/art/2026/12/9/art_53_12803.html": date(2026, 12, 11),
    "https://www.zjzs.net/art/2026/12/16/art_53_12814.html": date(2026, 12, 18),
}


def text_of(page):
    page = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", page, flags=re.I | re.S)
    return html.unescape(re.sub(r"<[^>]*>", "", page)).replace("\xa0", " ")


def extract(kind, page):
    text = re.sub(r"\s+", "", text_of(page))
    if kind == "rail":
        rows = re.findall(
            r"(\d{1,2}月\d{1,2}日)([\u4e00-\u9fff]{2,12})至([\u4e00-\u9fff]{2,12})"
            r"加开([A-Z]\d{3,5}(?:/\d+)?)次[,，][\u4e00-\u9fff]{2,12}(\d{1,2}:\d{2})"
            r"开[,，][\u4e00-\u9fff]{2,12}((?:次日)?\d{1,2}:\d{2})到", text,
        )
        return [(when, f"{start} {depart} → {end} {arrive}（{train}）")
                for when, start, end, train, depart, arrive in dict.fromkeys(rows[:8])]
    if kind in ("exam", "jobs"):
        labels = ("填报时间", "征求志愿时间", "填报志愿时间") if kind == "exam" else ("报名时间",)
        patterns = "|".join(labels)
        window = re.search(
            rf"(?:{patterns})[:：为]{{0,2}}((?:20\d\d年)?\d{{1,2}}月\d{{1,2}}日"
            r"(?:\d{1,2}(?::\d{2}|时))?(?:至|—|–|－|-)"
            r"(?:20\d\d年)?(?:\d{1,2}月)?\d{1,2}日(?:\d{1,2}(?::\d{2}|时))?)", text,
        )
        count = re.search(r"(?:计划招聘|拟招聘)(?:编制内)?(?:教师)?(\d{1,4})人", text)
        facts = [("填报时间" if kind == "exam" else "报名时间", window[1])] if window else []
        if kind == "jobs" and count:
            facts.insert(0, ("招聘规模", f"计划招聘 {count[1]} 人"))
        return facts
    if kind == "mof":
        date_range = re.search(r"(20\d\d)年(\d{1,2}月\d{1,2}日)至(\d{1,2}月\d{1,2}日).*?初级、高级会计资格考试报名", text)
        if date_range:
            return [("初级和高级报名安排", f"{date_range[1]} 年 {date_range[2]}至{date_range[3]}，具体开始时间由各考区公布。")]
    return []


def attach(item, facts):
    if facts:
        item["facts"] = [{"label": label, "text": value} for label, value in facts]
        # Older public readers already support a list of factual paragraphs.
        item["briefing"] = [f"{label}。{value}" for label, value in facts]
    return item
