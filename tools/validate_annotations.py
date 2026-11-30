# -*- coding: utf-8 -*-
"""校验标注文件：JSON Schema 校验 + 语料级一致性检查。

用法：python tools/validate_annotations.py
输出：annotations=60 schema_valid=60 errors=0，并逐项打印一致性检查结果。
退出码：0 全部通过；1 存在错误。
"""
import os, sys, json, datetime, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_jsonl(path):
    recs = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                recs.append((lineno, json.loads(line)))
            except json.JSONDecodeError as exc:
                raise SystemExit("JSON parse error at %s:%d: %s" % (path, lineno, exc))
    return recs


def add_business_days(start, n):
    d = datetime.date.fromisoformat(start)
    cnt = 0
    while cnt < n:
        d += datetime.timedelta(days=1)
        if d.weekday() < 5:
            cnt += 1
    return d.isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    repo = args.repo

    import jsonschema
    from jsonschema import Draft202012Validator

    ann_path = os.path.join(repo, "data", "annotations.jsonl")
    edge_path = os.path.join(repo, "data", "edge_cases.jsonl")
    ann_schema = json.load(open(os.path.join(repo, "schema", "annotation.schema.json"), encoding="utf-8"))
    edge_schema = json.load(open(os.path.join(repo, "schema", "edge_case.schema.json"), encoding="utf-8"))

    ann = load_jsonl(ann_path)
    edge = load_jsonl(edge_path)

    errors = []
    valid = 0
    for lineno, rec in ann:
        v = Draft202012Validator(ann_schema)
        errs = sorted(v.iter_errors(rec), key=lambda e: list(e.path))
        if errs:
            for e in errs:
                errors.append("annotations.jsonl:%d %s: %s" % (
                    lineno, "/".join(str(x) for x in e.path) or "<root>", e.message))
        else:
            valid += 1

    edge_valid = 0
    for lineno, rec in edge:
        v = Draft202012Validator(edge_schema)
        errs = sorted(v.iter_errors(rec), key=lambda e: list(e.path))
        if errs:
            for e in errs:
                errors.append("edge_cases.jsonl:%d %s: %s" % (
                    lineno, "/".join(str(x) for x in e.path) or "<root>", e.message))
        else:
            edge_valid += 1

    # ---- 语料级一致性检查（超出 Schema 的部分）----
    by_id = {r["id"]: r for _, r in ann}
    checks = []

    # 1. 数量
    if len(ann) != 60:
        errors.append("annotations count = %d, expected 60" % len(ann))
    checks.append(("annotations_count_is_60", len(ann) == 60))

    # 2. 编号唯一
    ids = [r["id"] for _, r in ann]
    checks.append(("ids_unique", len(set(ids)) == len(ids)))

    # 3. 类别分布 30/15/10/5
    dist = {}
    for _, r in ann:
        dist[r["category"]] = dist.get(r["category"], 0) + 1
    expect_dist = {"policy_notice": 30, "industry_news": 15, "event_notice": 10, "announcement": 5}
    checks.append(("category_distribution_30_15_10_5", dist == expect_dist))
    if dist != expect_dist:
        errors.append("category distribution = %s, expected %s" % (dist, expect_dist))

    # 4. 每条记录的 URL 在磁盘上真实存在
    missing = []
    for _, r in ann:
        rel = r["url"].split("://", 1)[1].split("/", 1)[1]
        p = os.path.join(repo, "compose", "sources", r["source_id"], "site", rel)
        if not os.path.isfile(p):
            missing.append(r["id"])
    checks.append(("article_html_exists_for_every_annotation", not missing))
    if missing:
        errors.append("missing article html: %s" % missing)

    # 5. golden_text 必须出现在对应 HTML 正文里
    not_in_html = []
    for _, r in ann:
        rel = r["url"].split("://", 1)[1].split("/", 1)[1]
        p = os.path.join(repo, "compose", "sources", r["source_id"], "site", rel)
        html_text = open(p, encoding="utf-8").read()
        for line in r["golden_text"].split(chr(10)):
            probe = line.strip()
            if len(probe) < 6:
                continue
            if probe not in html_text:
                not_in_html.append("%s:%s" % (r["id"], probe[:24]))
                break
    checks.append(("golden_text_matches_rendered_html", not not_in_html))
    if not_in_html:
        errors.append("golden text not found in html: %s" % not_in_html)

    # 6. 截止日期口径自洽：relative/workdays 可由发布日期重算
    bad_dl = []
    for _, r in ann:
        if r["deadline_type"] == "relative":
            m = __import__("re").search(r"(\d+)\s*日", r["deadline_raw"] or "")
            if m:
                calc = (datetime.date.fromisoformat(r["published_at"]) +
                        datetime.timedelta(days=int(m.group(1)))).isoformat()
                if calc != r["deadline"]:
                    bad_dl.append("%s relative %s != %s" % (r["id"], calc, r["deadline"]))
        elif r["deadline_type"] == "workdays":
            m = __import__("re").search(r"(\d+)\s*个工作日", r["deadline_raw"] or "")
            if m:
                calc = add_business_days(r["published_at"], int(m.group(1)))
                if calc != r["deadline"]:
                    bad_dl.append("%s workdays %s != %s" % (r["id"], calc, r["deadline"]))
        elif r["deadline_type"] == "absolute":
            if not r["deadline"]:
                bad_dl.append("%s absolute without deadline" % r["id"])
    checks.append(("deadline_type_recomputable", not bad_dl))
    if bad_dl:
        errors.append("deadline mismatch: %s" % bad_dl)

    # 7. 金额上限：limit_cent == limit_wan * 10000，且原文出现该金额
    bad_amt = []
    for _, r in ann:
        for cap in r["amount_caps"]:
            if cap["limit_cent"] != cap["limit_wan"] * 10000:
                bad_amt.append("%s %s" % (r["id"], cap["label"]))
            if ("%d 万元" % cap["limit_wan"]) not in r["golden_text"]:
                bad_amt.append("%s %s missing in golden text" % (r["id"], cap["label"]))
    checks.append(("amount_caps_consistent_and_present", not bad_amt))
    if bad_amt:
        errors.append("amount cap issues: %s" % bad_amt)

    # 8. 关键事实清单必须被摘要覆盖
    bad_cover = []
    for _, r in ann:
        for kp in r["key_points"]:
            if kp.replace("：", ":").split(":")[-1][:8] not in r["summary"].replace("：", ":") and \
               kp[:6] not in r["summary"]:
                bad_cover.append("%s:%s" % (r["id"], kp[:16]))
    checks.append(("summary_covers_key_points", not bad_cover))
    if bad_cover:
        errors.append("summary missing key points: %s" % bad_cover)

    # 9. 转载分组：10 组，每组 1 变体，变体指向的原始文章必须存在
    groups = [r["repost_group"] for _, r in ann if r["repost_group"]]
    checks.append(("repost_groups_count_10", len(groups) == 10 and len(set(groups)) == 10))
    if not (len(groups) == 10 and len(set(groups)) == 10):
        errors.append("repost group count = %d unique = %d" % (len(groups), len(set(groups))))
    edge_reposts = [r for _, r in edge if r["kind"] == "repost_variant"]
    checks.append(("edge_repost_variants_10", len(edge_reposts) == 10))
    if len(edge_reposts) != 10:
        errors.append("edge repost variants = %d" % len(edge_reposts))
    broken = [r for _, r in edge if r["kind"] == "broken_link_page"]
    checks.append(("edge_broken_link_pages_3", len(broken) == 3))
    if len(broken) != 3:
        errors.append("edge broken link pages = %d" % len(broken))
    orphan = [r["id"] for _, r in edge if r["original_id"] not in by_id]
    checks.append(("edge_original_ids_resolve", not orphan))
    if orphan:
        errors.append("edge original ids not in annotations: %s" % orphan)

    # 10. 每个来源的站点文件都存在（列表页 / feed / robots）
    site_missing = []
    for sid in ("source-1", "source-2", "source-3"):
        base = os.path.join(repo, "compose", "sources", sid, "site")
        for f in ("index.html", "list.html", "feed.xml", "robots.txt"):
            if not os.path.isfile(os.path.join(base, f)):
                site_missing.append("%s/%s" % (sid, f))
    checks.append(("site_endpoints_present", not site_missing))
    if site_missing:
        errors.append("site endpoint files missing: %s" % site_missing)

    # 11. 附件：6 个 PDF，磁盘存在且标注一致
    att_count = sum(len(r["attachments"]) for _, r in ann)
    checks.append(("attachments_total_6", att_count == 6))
    if att_count != 6:
        errors.append("attachment references = %d" % att_count)
    att_missing = []
    for _, r in ann:
        for a in r["attachments"]:
            p = os.path.join(repo, "data", "attachments", a["file"])
            if not os.path.isfile(p):
                att_missing.append(a["file"])
    checks.append(("attachment_files_present", not att_missing))
    if att_missing:
        errors.append("attachment files missing: %s" % att_missing)

    # 12. 三个来源的域名均为 example 保留域名
    bad_domain = [r["id"] for _, r in ann if not r["source_domain"].endswith(".example")]
    checks.append(("all_domains_use_example_reserved", not bad_domain))
    if bad_domain:
        errors.append("non-example domain in annotations: %s" % bad_domain)

    if not args.quiet:
        print("schema: annotation.schema.json (draft 2020-12)")
        print("schema: edge_case.schema.json (draft 2020-12)")
        for name, ok in checks:
            print("  check %-44s %s" % (name, "PASS" if ok else "FAIL"))
    print("annotations=%d schema_valid=%d errors=%d" % (len(ann), valid, len(errors)))
    print("edge_cases=%d edge_schema_valid=%d" % (len(edge), edge_valid))
    print("category_distribution=%s" % json.dumps(dist, ensure_ascii=False, sort_keys=True))
    if errors:
        print("ERRORS:")
        for e in errors[:40]:
            print("  - " + e)
        return 1
    print("validation_result=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
