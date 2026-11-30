# -*- coding: utf-8 -*-
"""pytest 回归测试：覆盖 4 条验收标准的关键断言。

用法：python -m pytest tests/ -v
"""
import os, sys, json, csv, subprocess, urllib.request, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

import pytest


def ann_path(name):
    return os.path.join(REPO, "data", name)


def load_annotations():
    recs = []
    with open(ann_path("annotations.jsonl"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


def load_edge_cases():
    recs = []
    with open(ann_path("edge_cases.jsonl"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


# ---------------- AC2：标注覆盖 60 篇并通过 Schema 校验 ----------------

def test_annotations_exactly_60():
    assert len(load_annotations()) == 60


def test_annotations_pass_json_schema():
    from jsonschema import Draft202012Validator
    schema = json.load(open(os.path.join(REPO, "schema", "annotation.schema.json"), encoding="utf-8"))
    v = Draft202012Validator(schema)
    errors = []
    for rec in load_annotations():
        for e in v.iter_errors(rec):
            errors.append((rec["id"], list(e.path), e.message))
    assert not errors, errors[:5]


def test_edge_cases_pass_json_schema():
    from jsonschema import Draft202012Validator
    schema = json.load(open(os.path.join(REPO, "schema", "edge_case.schema.json"), encoding="utf-8"))
    v = Draft202012Validator(schema)
    errors = []
    for rec in load_edge_cases():
        for e in v.iter_errors(rec):
            errors.append((rec["id"], list(e.path), e.message))
    assert not errors, errors[:5]


def test_category_distribution():
    dist = {}
    for rec in load_annotations():
        dist[rec["category"]] = dist.get(rec["category"], 0) + 1
    assert dist == {"policy_notice": 30, "industry_news": 15, "event_notice": 10, "announcement": 5}


def test_all_urls_use_example_reserved_domain():
    for rec in load_annotations():
        assert rec["url"].startswith("https://")
        assert rec["source_domain"].endswith(".example")
        assert ".example/" in rec["url"]


# ---------------- AC1：三个来源的端点与翻页文件齐备 ----------------

@pytest.mark.parametrize("sid", ["source-1", "source-2", "source-3"])
def test_source_site_endpoints_exist(sid):
    base = os.path.join(REPO, "compose", "sources", sid, "site")
    for f in ("index.html", "list.html", "feed.xml", "robots.txt"):
        p = os.path.join(base, f)
        assert os.path.isfile(p), p
        assert os.path.getsize(p) > 0, p


@pytest.mark.parametrize("sid", ["source-1", "source-2", "source-3"])
def test_source_has_pagination_pages(sid):
    base = os.path.join(REPO, "compose", "sources", sid, "site")
    assert os.path.isfile(os.path.join(base, "list-2.html"))
    assert os.path.isfile(os.path.join(base, "list-3.html"))


@pytest.mark.parametrize("sid", ["source-1", "source-2", "source-3"])
def test_robots_txt_has_disallow_paths(sid):
    p = os.path.join(REPO, "compose", "sources", sid, "site", "robots.txt")
    body = open(p, encoding="utf-8").read()
    assert "User-agent: *" in body
    assert body.count("Disallow:") >= 4


@pytest.mark.parametrize("sid", ["source-1", "source-2", "source-3"])
def test_feed_is_wellformed_xml_with_items(sid):
    import xml.etree.ElementTree as ET
    p = os.path.join(REPO, "compose", "sources", sid, "site", "feed.xml")
    root = ET.parse(p).getroot()
    assert root.tag == "rss"
    items = root.findall("./channel/item")
    assert len(items) >= 20, len(items)


def test_compose_declares_three_services_with_expected_ports():
    import yaml
    doc = yaml.safe_load(open(os.path.join(REPO, "compose", "docker-compose.yml"), encoding="utf-8"))
    services = doc["services"]
    assert sorted(services) == ["source-1", "source-2", "source-3"]
    assert services["source-1"]["ports"] == ["8081:80"]
    assert services["source-2"]["ports"] == ["8082:80"]
    assert services["source-3"]["ports"] == ["8083:80"]


def test_compose_lint_script_passes():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "check_compose.py")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "compose_lint_result=PASS" in r.stdout


# ---------------- AC3：复查覆盖与一致率 ----------------

def test_review_log_covers_at_least_20_percent():
    rows = list(csv.DictReader(open(os.path.join(REPO, "docs", "review", "review-log.csv"),
                                    encoding="utf-8")))
    assert len(rows) >= 12, len(rows)
    assert len(rows) / 60.0 >= 0.20


def test_review_date_agreement_rate():
    rows = list(csv.DictReader(open(os.path.join(REPO, "docs", "review", "review-log.csv"),
                                    encoding="utf-8")))
    with_deadline = [r for r in rows if r["has_deadline"] == "yes"]
    assert with_deadline, "复查样本中没有带截止日期的文章"
    agree = sum(1 for r in with_deadline if r["date_match"] == "yes")
    rate = agree / len(with_deadline)
    assert rate >= 0.95, rate


def test_review_rate_script_passes():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "review_rate.py")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "review_result=PASS" in r.stdout


# ---------------- AC4：PII 扫描 ----------------

def test_pii_scan_finds_nothing():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "scan_pii.py")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "hits=0" in r.stdout
    assert "pii_scan_result=PASS" in r.stdout


def test_pii_scanner_negative_control_is_sensitive():
    """反向对照：扫描器必须能抓到真实格式样例，否则「0 命中」没有意义。"""
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "scan_pii.py"), "--self-test"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "self_test_result=PASS" in r.stdout


# ---------------- 边界样例 ----------------

def test_ten_repost_groups_each_with_one_variant():
    anns = load_annotations()
    groups = [r["repost_group"] for r in anns if r["repost_group"]]
    assert len(groups) == 10
    assert len(set(groups)) == 10
    edge = [r for r in load_edge_cases() if r["kind"] == "repost_variant"]
    assert len(edge) == 10
    for r in edge:
        assert r["link_type"] == "correct"


def test_three_broken_link_pages_with_distinct_fault_types():
    edge = [r for r in load_edge_cases() if r["kind"] == "broken_link_page"]
    assert len(edge) == 3
    assert sorted(r["link_type"] for r in edge) == ["missing", "wrong_path", "wrong_target"]


def test_broken_link_targets_are_indeed_wrong():
    """断链页标注的 href 必须真的指不到它声称的原始文章。"""
    anns = {r["id"]: r for r in load_annotations()}
    for r in load_edge_cases():
        if r["kind"] != "broken_link_page":
            continue
        if r["link_type"] == "missing":
            assert not r["link_href"]
            continue
        href = r["link_href"]
        assert href
        slug = href.rsplit("/", 1)[1]
        if r["link_type"] == "wrong_path":
            assert slug != anns[r["original_id"]]["url"].rsplit("/", 1)[1]
        else:  # wrong_target
            target_id = slug.replace(".html", "").split("-")[0]
            assert target_id != r["original_id"]


def test_six_pdf_attachments_with_scanned_and_encrypted():
    import pypdf
    anns = load_annotations()
    atts = []
    for rec in anns:
        atts.extend(rec["attachments"])
    assert len(atts) == 6
    kinds = sorted(a["kind"] for a in atts)
    assert kinds.count("scanned") == 1
    assert kinds.count("encrypted") == 1
    assert kinds.count("text") == 4
    for a in atts:
        p = os.path.join(REPO, "data", "attachments", a["file"])
        assert os.path.isfile(p)
        reader = pypdf.PdfReader(p)
        if a["kind"] == "encrypted":
            assert reader.is_encrypted


def test_scanned_pdf_has_no_text_layer():
    import pypdf
    p = os.path.join(REPO, "data", "attachments", "scan-public-list-d003.pdf")
    reader = pypdf.PdfReader(p)
    text = "".join((pg.extract_text() or "") for pg in reader.pages)
    assert not text.strip()


def test_encrypted_pdf_rejects_wrong_password():
    import pypdf
    p = os.path.join(REPO, "data", "attachments", "event-guideline-c010.pdf")
    reader = pypdf.PdfReader(p)
    assert reader.decrypt("definitely-not-the-password") == 0


# ---------------- 标注内容自洽 ----------------

def test_deadline_relative_and_workday_recompute():
    import datetime, re
    def add_business_days(start, n):
        d = datetime.date.fromisoformat(start)
        c = 0
        while c < n:
            d += datetime.timedelta(days=1)
            if d.weekday() < 5:
                c += 1
        return d.isoformat()
    for rec in load_annotations():
        if rec["deadline_type"] == "relative":
            m = re.search(r"(\d+)\s*日", rec["deadline_raw"])
            calc = (datetime.date.fromisoformat(rec["published_at"]) +
                    datetime.timedelta(days=int(m.group(1)))).isoformat()
            assert calc == rec["deadline"], rec["id"]
        elif rec["deadline_type"] == "workdays":
            m = re.search(r"(\d+)\s*个工作日", rec["deadline_raw"])
            calc = add_business_days(rec["published_at"], int(m.group(1)))
            assert calc == rec["deadline"], rec["id"]


def test_amount_caps_convert_wan_to_cent():
    for rec in load_annotations():
        for cap in rec["amount_caps"]:
            assert cap["limit_cent"] == cap["limit_wan"] * 10000
            assert ("%d 万元" % cap["limit_wan"]) in rec["golden_text"]


def test_every_article_html_contains_its_golden_text():
    for rec in load_annotations():
        rel = rec["url"].split("://", 1)[1].split("/", 1)[1]
        p = os.path.join(REPO, "compose", "sources", rec["source_id"], "site", rel)
        body = open(p, encoding="utf-8").read()
        for line in rec["golden_text"].split(chr(10)):
            probe = line.strip()
            if len(probe) < 6:
                continue
            assert probe in body, (rec["id"], probe[:30])


def test_policy_notices_have_conditions_and_amount_rules():
    for rec in load_annotations():
        if rec["category"] == "policy_notice":
            assert rec["conditions"], rec["id"]
            assert rec["amount_rules"], rec["id"]
            assert rec["has_deadline"] is True


def test_announcements_use_obviously_fake_contact_channels():
    for rec in load_annotations():
        if rec["category"] != "announcement":
            continue
        body = rec["golden_text"]
        has_fake_phone = "000-0000-0000" in body
        has_invalid_domain = "example.invalid" in body
        assert has_fake_phone or has_invalid_domain, rec["id"]


def test_local_source_check_passes_end_to_end():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "check_sources.py")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "sources_check_result=PASS" in r.stdout
    assert "endpoints_ok=12/12" in r.stdout
    assert "paging_ok=6/6" in r.stdout
