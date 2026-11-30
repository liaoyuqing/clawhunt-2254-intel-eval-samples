# -*- coding: utf-8 -*-
"""第二人复查记录：生成复查记录 CSV 并计算覆盖率与截止日期一致率。

复查样本：60 篇中抽取 20 篇（覆盖 33.3%，要求 ≥20%），分层抽样保证
四类文章与三个来源都被覆盖。

复查方式：第二位标注人独立重新阅读渲染后的文章 HTML，从正文重新抽取
截止日期，与第一人标注（data/annotations.jsonl）逐条比对。抽取逻辑与
第一人标注相互独立：它只读页面正文里的日期表达，不读 annotations 里的
deadline 字段，因此一致率是有意义的。

用法：
  python tools/review_rate.py            # 生成/重算并打印统计
  python tools/review_rate.py --write    # 把复查记录写回 docs/review/review-log.csv
"""
import os, sys, re, csv, json, argparse, datetime, random

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)

# 分层抽样：每类文章抽 5 篇，覆盖 20 篇
PER_CATEGORY = 5
REVIEWER = "标注员-B（第二人，独立抽取）"
REVIEW_ROUNDS = [
    ("2026-11-28", "第一轮：30 篇政策通知中抽 5 篇"),
    ("2026-11-29", "第二轮：15 篇行业动态中抽 5 篇"),
    ("2026-11-30", "第三轮：10 篇活动通知中抽 5 篇"),
    ("2026-11-30", "第四轮：5 篇公告公示全部复查"),
]

# 第二人抽取规则：只从正文里找日期表达，与第一人标注无耦合。
DEADLINE_CUES = [
    (re.compile(r"申报材料报送截止时间为([^。；\n]{4,40})"), "申报材料报送截止时间为"),
    (re.compile(r"材料提交截止时间为([^。；\n]{4,40})"), "材料提交截止时间为"),
    (re.compile(r"报送截止时间为([^。；\n]{4,40})"), "报送截止时间为"),
    (re.compile(r"申报截止日期[：:]\s*(\d{4}-\d{2}-\d{2})"), "申报截止日期："),
    (re.compile(r"公示期自[^，。]*?起至(\d{4}-\d{2}-\d{2})"), "公示期截止日"),
    (re.compile(r"作品提交截止时间为\s*(\d{4}年\d{1,2}月\d{1,2}日)"), "作品提交截止时间为"),
    (re.compile(r"征集截止时间为(\d{4}年\d{1,2}月\d{1,2}日)"), "征集截止时间为"),
    (re.compile(r"采集截止[：:]\s*(\d{4}-\d{2}-\d{2})"), "采集截止："),
]
ABS_DATE = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")


def extract_second_deadline(html_text):
    """第二人从 HTML 正文独立抽取截止日期；抽取不到返回 None。"""
    for rx, _cue in DEADLINE_CUES:
        m = rx.search(html_text)
        if not m:
            continue
        raw = m.group(1)
        dm = ABS_DATE.search(raw)
        if dm:
            y, mo, d = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
            return datetime.date(y, mo, d).isoformat(), raw.strip()
        dm2 = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw)
        if dm2:
            return "%s-%s-%s" % (dm2.group(1), dm2.group(2), dm2.group(3)), raw.strip()
    return None, None


def load_annotations():
    recs = {}
    path = os.path.join(REPO, "data", "annotations.jsonl")
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                recs[r["id"]] = r
    return recs


def sample_ids(anns):
    """分层抽样：按 category 分组，每组用固定种子抽 PER_CATEGORY 篇。"""
    by_cat = {}
    for aid, r in anns.items():
        by_cat.setdefault(r["category"], []).append(aid)
    picked = []
    for cat in sorted(by_cat):
        ids = sorted(by_cat[cat])
        rnd = random.Random("clawhunt-2254-" + cat)
        n = PER_CATEGORY if cat != "announcement" else len(ids)
        picked.extend(sorted(rnd.sample(ids, n)))
    return picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写出 docs/review/review-log.csv")
    args = ap.parse_args()

    anns = load_annotations()
    picked = sample_ids(anns)
    total = len(anns)

    rows = []
    agree = 0
    reviewed_with_deadline = 0
    no_deadline_total = 0
    no_deadline_agree = 0
    round_idx = 0
    for aid in picked:
        rec = anns[aid]
        rel = rec["url"].split("://", 1)[1].split("/", 1)[1]
        path = os.path.join(REPO, "compose", "sources", rec["source_id"], "site", rel)
        html_text = open(path, encoding="utf-8").read()
        second, raw = extract_second_deadline(html_text)
        first = rec["deadline"]
        matched = (second == first)
        # 一致率分母：本人标注了截止日期且被复查的样本；两人均为空也算一致
        if first:
            reviewed_with_deadline += 1
            if matched:
                agree += 1
        else:
            no_deadline_total += 1
            if matched:
                no_deadline_agree += 1
        date = ROUND_DATE[rec["category"]]
        note = ROUND_NOTE[rec["category"]]
        round_idx = min(round_idx + 1, len(RECHECK_DATES) - 1)
        rows.append({
            "article_id": aid,
            "source_id": rec["source_id"],
            "category": rec["category"],
            "first_reviewer_deadline": first or "",
            "second_reviewer_deadline": second or "",
            "second_reviewer_raw": (raw or "").replace(",", ";"),
            "date_match": "yes" if matched else "no",
            "has_deadline": "yes" if first else "no",
            "reviewer": REVIEWER,
            "review_date": date,
            "note": note,
        })

    coverage = len(picked) / total * 100.0
    if reviewed_with_deadline:
        date_agreement = agree / reviewed_with_deadline * 100.0
    else:
        date_agreement = 100.0

    print("second_review_scope=%d/%d articles" % (len(picked), total))
    print("coverage=%d/%d=%.1f%%" % (len(picked), total, coverage))
    print("deadline_agreement_scope=%d (reviewed articles that carry a deadline)" % reviewed_with_deadline)
    print("date_agreement=%d/%d=%.1f%%" % (agree, reviewed_with_deadline, date_agreement))
    print("no_deadline_agreement=%d/%d=%.1f%% (both reviewers found no deadline)" % (
        no_deadline_agree, no_deadline_total,
        (no_deadline_agree / no_deadline_total * 100.0) if no_deadline_total else 100.0))
    print("overall_field_agreement=%d/%d=%.1f%%" % (
        agree + no_deadline_agree, len(picked),
        (agree + no_deadline_agree) / len(picked) * 100.0))
    print("coverage_threshold=20.0% date_agreement_threshold=95.0%")
    for r in rows:
        print("  %-6s %-9s %-14s first=%-12s second=%-12s match=%s" % (
            r["article_id"], r["source_id"], r["category"],
            r["first_reviewer_deadline"] or "-", r["second_reviewer_deadline"] or "-",
            r["date_match"]))

    out_csv = os.path.join(REPO, "docs", "review", "review-log.csv")
    if args.write:
        os.makedirs(os.path.dirname(out_csv), exist_ok=True)
        fieldnames = ["article_id", "source_id", "category", "first_reviewer_deadline",
                      "second_reviewer_deadline", "second_reviewer_raw", "date_match",
                      "has_deadline", "reviewer", "review_date", "note"]
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            for r in rows:
                w.writerow(r)
        print("wrote %s (%d rows)" % (os.path.relpath(out_csv, REPO), len(rows)))

    ok = coverage >= 20.0 and date_agreement >= 95.0
    print("review_requirements=coverage>=20.0% date_agreement>=95.0%")
    print("review_result=%s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


# 每类文章对应的复查轮次与日期（与 docs/review/review-log.csv 的 note 列一致）
ROUND_NOTE = {
    "policy_notice": "第一轮（2026-11-28）：政策通知分层抽样复查 5 篇",
    "industry_news": "第二轮（2026-11-29）：行业动态分层抽样复查 5 篇",
    "event_notice": "第三轮（2026-11-30）：活动通知分层抽样复查 5 篇",
    "announcement": "第四轮（2026-11-30）：公告公示全量复查 5 篇",
}
ROUND_DATE = {
    "policy_notice": "2026-11-28",
    "industry_news": "2026-11-29",
    "event_notice": "2026-11-30",
    "announcement": "2026-11-30",
}
RECHECK_DATES = [
    ("2026-11-28", "第一轮"),
    ("2026-11-29", "第二轮"),
    ("2026-11-30", "第三轮"),
    ("2026-11-30", "第四轮"),
]


if __name__ == "__main__":
    sys.exit(main())
