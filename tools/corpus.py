# -*- coding: utf-8 -*-
"""语料装配层：把三张原始数据表装配成 60 篇主体文章 + 13 条边界样例。

来源划分（60 篇主体文章）：
  source-1 政府部门官网样式  gov-a.example      24 篇
  source-2 行业协会样式      assoc-b.example    18 篇
  source-3 权威媒体样式      media-c.example    18 篇
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_policy import POLICY
from data_news import INDUSTRY, EVENTS, ANNOUNCE
from data_edge import REPOST_GROUPS, BROKEN_LINK_PAGES, ATTACHMENTS, FAKE_COMPANIES

SOURCES = {
    "source-1": {
        "name": "甲市产业促进局门户网站",
        "type": "government",
        "domain": "gov-a.example",
        "desc": "虚构的政府部门官网样式来源",
    },
    "source-2": {
        "name": "甲市产业协会联合门户",
        "type": "association",
        "domain": "assoc-b.example",
        "desc": "虚构的行业协会样式来源",
    },
    "source-3": {
        "name": "甲市权威资讯门户",
        "type": "media",
        "domain": "media-c.example",
        "desc": "虚构的权威媒体样式来源",
    },
}

# 主体文章到来源的分配：按 id 区间显式列出，便于人工核对覆盖度。
SOURCE_ASSIGN = {}
for _i in range(1, 11):
    SOURCE_ASSIGN["a%03d" % _i] = "source-1"
for _i in range(11, 21):
    SOURCE_ASSIGN["a%03d" % _i] = "source-2"
for _i in range(21, 31):
    SOURCE_ASSIGN["a%03d" % _i] = "source-3"
for _i in range(1, 9):
    SOURCE_ASSIGN["b%03d" % _i] = "source-2"
for _i in range(9, 16):
    SOURCE_ASSIGN["b%03d" % _i] = "source-3"
for _i in range(1, 10):
    SOURCE_ASSIGN["c%03d" % _i] = "source-1"
SOURCE_ASSIGN["c010"] = "source-3"
for _i in range(1, 6):
    SOURCE_ASSIGN["d%03d" % _i] = "source-1"

CATEGORY_NAME = {
    "policy": "policy_notice",
    "industry": "industry_news",
    "event": "event_notice",
    "announcement": "announcement",
}

# 政策通知的发布机构（虚构）
POLICY_ORG = {}
for _i in list(range(1, 6)) + [7, 11, 13, 17, 19, 21, 23, 25, 29]:
    POLICY_ORG["a%03d" % _i] = "甲市产业促进局"
for _i in [6, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]:
    POLICY_ORG["a%03d" % _i] = "甲市工业和信息化局"
for _i in [8, 9, 15, 27]:
    POLICY_ORG["a%03d" % _i] = "甲市科学技术局"

# 变体组 → 原始文章
REPOST_OF = {g["original"]: g["group"] for g in REPOST_GROUPS}
# 公告的公示期起止（用于正文渲染与标注）
ANNOUNCE_WINDOW = {
    "d001": ("2026-06-12", "2026-06-18"),
    "d002": ("2026-07-24", "2026-07-30"),
    "d003": ("2026-08-21", "2026-08-27"),
    "d004": ("2026-09-25", "2026-10-01"),
    "d005": ("2026-10-30", "2026-11-05"),
}
# 活动的举办日期
EVENT_DATE = {
    "c001": "2026-05-14", "c002": None, "c003": "2026-07-09", "c004": "2026-09-18",
    "c005": None, "c006": "2026-10-21", "c007": "2026-11-04", "c008": "2026-04-22",
    "c009": "2026-06-18", "c010": "2026-11-26",
}
# 活动通知中构成「截止日期」的采集截止项（其余活动无提交截止）
EVENT_DEADLINE = {"c005": ("2026-10-16", "2026年10月16日 17:00", "absolute")}


def slug_for(aid, cat):
    if cat == "policy":
        return aid + "-policy"
    if cat == "industry":
        return aid + "-news"
    if cat == "event":
        return aid + "-event"
    return aid + "-public"


def build_articles():
    """返回 60 篇主体文章的字典列表（按 id 升序）。"""
    arts = []
    for p in POLICY:
        aid = p["id"]
        arts.append({
            "id": aid, "cat": "policy", "source": SOURCE_ASSIGN[aid],
            "title": p["t"], "pub": p["pub"], "pubraw": p["pubraw"],
            "org": POLICY_ORG[aid], "docno": p["no"],
            "tags": p["tags"],
            "deadline": p["ddate"], "deadline_raw": p["draw"], "deadline_type": p["dk"],
            "conditions": p["cond"], "amounts": p["amt"],
            "caps": p["caps"], "cover": p["cover"],
            "repost_group": REPOST_OF.get(aid),
            "attachments": [],
        })
    for b in INDUSTRY:
        aid = b["id"]
        arts.append({
            "id": aid, "cat": "industry", "source": SOURCE_ASSIGN[aid],
            "title": b["t"], "pub": b["pub"], "pubraw": b["pubraw"],
            "org": b["org"], "docno": None,
            "tags": b["tags"],
            "deadline": None, "deadline_raw": None, "deadline_type": "none",
            "conditions": [], "amounts": [], "caps": [],
            "cover": b["cover"], "para": b["para"],
            "repost_group": REPOST_OF.get(aid),
            "attachments": [],
        })
    for c in EVENTS:
        aid = c["id"]
        dl, draw, dtype = EVENT_DEADLINE.get(aid, (None, None, "none"))
        arts.append({
            "id": aid, "cat": "event", "source": SOURCE_ASSIGN[aid],
            "title": c["t"], "pub": c["pub"], "pubraw": c["pubraw"],
            "org": c["org"], "docno": None,
            "tags": c["tags"],
            "deadline": dl, "deadline_raw": draw, "deadline_type": dtype,
            "conditions": [], "amounts": [], "caps": [],
            "cover": c["cover"], "para": c["para"],
            "event_date": EVENT_DATE.get(aid),
            "repost_group": REPOST_OF.get(aid),
            "attachments": [],
        })
    for d in ANNOUNCE:
        aid = d["id"]
        start, end = ANNOUNCE_WINDOW[aid]
        arts.append({
            "id": aid, "cat": "announcement", "source": SOURCE_ASSIGN[aid],
            "title": d["t"], "pub": d["pub"], "pubraw": d["pubraw"],
            "org": d["org"], "docno": None,
            "tags": d["tags"],
            "deadline": end, "deadline_raw": end + "（公示期截止日）",
            "deadline_type": "publicity_end",
            "conditions": [], "amounts": [], "caps": [],
            "cover": d["cover"], "para": d["para"],
            "publicity_start": start, "publicity_end": end,
            "repost_group": REPOST_OF.get(aid),
            "attachments": [],
        })
    arts.sort(key=lambda a: a["id"])
    assert len(arts) == 60, "主体文章数量必须为 60，当前 %d" % len(arts)
    return arts


def attach_pdfs(arts):
    """把 6 个 PDF 附件挂到对应文章上。"""
    by_id = {a["id"]: a for a in arts}
    for at in ATTACHMENTS:
        art = by_id[at["attach_to"]]
        assert art["source"] == at["source"], "附件 %s 的来源与文章不一致" % at["id"]
        art["attachments"].append({
            "id": at["id"], "file": at["file"], "title": at["title"],
            "kind": at["kind"], "desc": at["desc"],
        })
    return arts


def article_body(a):
    """渲染文章正文（黄金文本）。"""
    if a["cat"] == "policy":
        lines = []
        lines.append("%s（发文字号：%s）于%s发布本通知，现将有关事项通知如下。" % (a["org"], a["docno"], a["pubraw"]))
        lines.append("一、申报条件")
        for i, c in enumerate(a["conditions"], 1):
            lines.append("（%s）%s。" % ("一二三四五六七八九十"[i - 1], c))
        lines.append("二、支持标准与资金安排")
        for amt in a["amounts"]:
            lines.append("%s。" % amt)
        if a["caps"]:
            lines.append("本通知涉及的资金上限以万元为单位表述，换算为「分」后为：%s。" %
                         "；".join("%s 为 %d 万元（即 %d 分）" % (n, v, v * 10000) for v, n in a["caps"]))
        lines.append("三、申报时间")
        lines.append("申报材料报送截止时间为%s。" % a["deadline_raw"])
        lines.append("四、申报方式")
        lines.append("申报单位通过%s网上办事服务平台提交材料，材料清单与填报须知以平台内下载的申报指南为准。" % a["org"])
        lines.append("五、其他")
        lines.append("本通知自发布之日起执行，执行期内的具体解释由%s负责。" % a["org"])
        return lines
    if a["cat"] == "industry":
        return [a["para"], "本文要点：" + "；".join(a["cover"]) + "。"]
    if a["cat"] == "event":
        return [a["para"], "本文要点：" + "；".join(a["cover"]) + "。"]
    # announcement
    lines = [a["para"], "公示期自%s起至%s止，共7日。" % (a["publicity_start"], a["publicity_end"])]
    lines.append("公示名单附于本页面附件，名单内全部企业名称与统一社会信用代码均为虚构数据。")
    return lines


def article_summary(a):
    if a.get("_kind") == "edge":
        lead = "%s于%s发布转载改写内容，原文链接状态为%s。" % (
            a["org"], a["pubraw"], a.get("_link_type", "correct"))
        return lead + "".join(f + "。" for f in a["cover"])
    lead = {
        "policy": "%s于%s发布通知，明确了申报条件、资金标准与报送截止时间。" % (a["org"], a["pubraw"]),
        "industry": "%s于%s发布消息，介绍了相关工作进展与量化结果。" % (a["org"], a["pubraw"]),
        "event": "%s于%s发布活动通知，说明了活动时间、参与方式与参与要求。" % (a["org"], a["pubraw"]),
        "announcement": "%s于%s发布公示，公布了拟入库名单、公示期与异议反馈方式。" % (a["org"], a["pubraw"]),
    }[a["cat"]]
    return lead + "".join(f + "。" for f in a["cover"])
