# -*- coding: utf-8 -*-
"""一键构建语料：生成三个虚构来源站点的静态文件、标注 JSONL 与 PDF 附件。

用法：python tools/build_corpus.py [--out <仓库根目录>]
产物：
  compose/sources/source-{1,2,3}/site/**   静态站点文件
  data/annotations.jsonl                     60 行主体文章标注
  data/edge_cases.jsonl                      13 行边界样例标注
"""
import os, sys, json, math, argparse, shutil, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corpus import (SOURCES, build_articles, attach_pdfs, article_body, article_summary,
                     slug_for, CATEGORY_NAME)
from data_policy import POLICY
from data_news import INDUSTRY, EVENTS, ANNOUNCE
from data_edge import REPOST_GROUPS, BROKEN_LINK_PAGES, ATTACHMENTS
import render

PAGE_SIZE = render.PAGE_SIZE
NL = chr(10)


def add_business_days(start, n):
    d = datetime.date.fromisoformat(start)
    cnt = 0
    while cnt < n:
        d += datetime.timedelta(days=1)
        if d.weekday() < 5:
            cnt += 1
    return d.isoformat()


def compute_deadline(pub, dk, dday, ddate):
    """按标注里给出的类型重算截止日期，并与人工标注值做一致性断言。"""
    if dk == "relative":
        calc = (datetime.date.fromisoformat(pub) + datetime.timedelta(days=dday)).isoformat()
    elif dk == "workdays":
        calc = add_business_days(pub, dday)
    else:
        calc = ddate
    assert calc == ddate, "截止日期重算不一致: %s %s -> %s != %s" % (pub, dk, calc, ddate)
    return calc


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def site_dir(out_root, sid):
    return os.path.join(out_root, "compose", "sources", sid, "site")


def build_site(out_root, sid, pages):
    """pages: 该来源上的全部可浏览页面（主体文章 + 边界页），按发布日期排序。"""
    sd = site_dir(out_root, sid)
    if os.path.isdir(sd):
        shutil.rmtree(sd)
    os.makedirs(sd, exist_ok=True)
    s = SOURCES[sid]

    write_text(os.path.join(sd, "index.html"), render.render_index(sid, "", pages[:10]))
    write_text(os.path.join(sd, "about.html"), render.render_about(sid, ""))
    write_text(os.path.join(sd, "style.css"), render.CSS)
    write_text(os.path.join(sd, "robots.txt"), render.render_robots(sid))
    write_text(os.path.join(sd, "feed.xml"), render.render_feed(sid, "", pages))

    total_pages = max(1, math.ceil(len(pages) / PAGE_SIZE))
    for pno in range(1, total_pages + 1):
        chunk = pages[(pno - 1) * PAGE_SIZE: pno * PAGE_SIZE]
        html_text = render.render_list(sid, "", pno, total_pages, chunk)
        name = "list.html" if pno == 1 else "list-%d.html" % pno
        write_text(os.path.join(sd, name), html_text)

    for a in pages:
        if a.get("_kind") == "edge":
            continue
        slug = slug_for(a["id"], a["cat"])
        write_text(os.path.join(sd, "articles", slug + ".html"), render.render_article(sid, "", a))

    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          '  <url><loc>https://%s/</loc></url>' % s["domain"],
          '  <url><loc>https://%s/list.html</loc></url>' % s["domain"]]
    for pno in range(2, total_pages + 1):
        sm.append('  <url><loc>https://%s/list-%d.html</loc></url>' % (s["domain"], pno))
    for a in pages:
        slug = a["_slug"] if a.get("_kind") == "edge" else slug_for(a["id"], a["cat"])
        sm.append('  <url><loc>https://%s/articles/%s.html</loc></url>' % (s["domain"], slug))
    sm.append('</urlset>')
    write_text(os.path.join(sd, "sitemap.xml"), NL.join(sm) + NL)
    return total_pages


def build_edge_pages(articles_by_id):
    """构造 13 个边界页面（10 个转载变体 + 3 个断链页）并返回页面对象列表。"""
    pages = []
    for g in REPOST_GROUPS:
        orig = articles_by_id[g["original"]]
        sid = g["variant_source"]
        art = {
            "id": "v-" + g["group"], "_kind": "edge", "_slug": "variant-" + g["group"],
            "cat": "repost", "source": sid, "title": g["variant_title"],
            "pub": orig["pub"], "pubraw": orig["pubraw"], "org": orig["org"],
            "docno": None, "tags": list(orig["tags"]) + ["转载改写"],
            "deadline": g["variant_deadline"], "deadline_raw": g["variant_deadline_raw"],
            "deadline_type": "none" if not g["variant_deadline"] else orig["deadline_type"],
            "conditions": [], "amounts": [], "caps": [],
            "cover": ["转载自原始文章 %s" % g["original"],
                      "改写要点：" + "；".join(g["changes"])],
            "repost_group": g["group"], "attachments": [],
            "_variant_of": g["original"], "_changes": g["changes"], "_link_type": g["link_type"],
            "_body_lines": [g["variant_body"]],
        }
        pages.append(art)
    for b in BROKEN_LINK_PAGES:
        sid = b["source"]
        rel = articles_by_id[b["related_original"]]
        art = {
            "id": b["id"], "_kind": "edge", "_slug": b["id"],
            "cat": "edge", "source": sid, "title": b["title"],
            "pub": rel["pub"], "pubraw": rel["pubraw"], "org": rel["org"],
            "docno": None, "tags": ["转载改写", "链接异常"],
            "deadline": b["deadline"], "deadline_raw": b["deadline_raw"],
            "deadline_type": "none" if not b["deadline"] else "absolute",
            "conditions": [], "amounts": [], "caps": [],
            "cover": ["原文链接状态：" + b["link_type"],
                      "关联原始文章：%s" % b["related_original"]],
            "repost_group": None, "attachments": [],
            "_body_lines": [b["body"]], "_note": b["note"],
            "_link_type": b["link_type"], "_link_href": b["link_href"],
            "_link_display": b["link_display"], "_related_original": b["related_original"],
        }
        pages.append(art)
    return pages


def render_edge_page(art, art_cache):
    """边界页面 HTML：转载变体与断链页专用模板。"""
    s = SOURCES[art["source"]]
    body = NL.join("      <p>%s</p>" % render.esc(x) for x in art["_body_lines"])
    meta_rows = [("文章编号", art["id"]),
                 ("来源", "%s（%s）" % (s["name"], s["domain"])),
                 ("发布日期", art["pub"]),
                 ("类别", "转载改写 / 链接异常样例")]
    if art.get("_variant_of"):
        meta_rows.append(("转载原始文章", art["_variant_of"]))
    if art.get("_related_original"):
        meta_rows.append(("关联原始文章", art["_related_original"]))
    if art.get("deadline"):
        meta_rows.append(("截止日期", str(art["deadline"])))
    meta_rows.append(("原文链接状态", str(art.get("_link_type", "correct"))))
    meta = NL.join('      <tr><th>%s</th><td>%s</td></tr>' % (render.esc(k), render.esc(str(v)))
                   for k, v in meta_rows)

    lt = art.get("_link_type")
    if lt == "missing":
        link_html = ('  <section class="broken-link">' + NL +
                     '    <h2>原文链接</h2>' + NL +
                     '    <p class="warn">本页未提供指向原文的超链接（链接类型：missing）。</p>' + NL +
                     '    <p class="note">%s</p>' % render.esc(art.get("_note", "")) + NL +
                     '  </section>' + NL)
    elif lt in ("wrong_path", "wrong_target"):
        link_html = ('  <section class="broken-link">' + NL +
                     '    <h2>原文链接</h2>' + NL +
                     '    <p><a href="%s">%s</a> <span class="att-kind">%s</span></p>' % (
                         render.esc(art.get("_link_href") or ""),
                         render.esc(art.get("_link_display") or "原文链接"),
                         render.esc(lt)) + NL +
                     '    <p class="warn">该链接无法正确指向原始文章（链接类型：%s）。</p>' % render.esc(lt) + NL +
                     '    <p class="note">%s</p>' % render.esc(art.get("_note", "")) + NL +
                     '  </section>' + NL)
    else:
        origin = art.get("_variant_of")
        if origin:
            link_html = ('  <section class="origin-link">' + NL +
                         '    <h2>原文链接</h2>' + NL +
                         '    <p><a href="../articles/%s.html">原始文章 %s</a></p>' % (
                             slug_for(origin, art_cache[origin]["cat"]), origin) + NL +
                         '    <p class="note">改写要点：%s</p>' % render.esc(
                             "；".join(art.get("_changes", []))) + NL +
                         '  </section>' + NL)
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t} · {name}</title>
<link rel="alternate" type="application/rss+xml" title="{name} RSS" href="../feed.xml">
<link rel="stylesheet" href="../style.css">
</head>
<body class="theme-{theme}">
<header class="site-header">
  <div class="brand">{name}</div>
  <div class="brand-sub">{desc}</div>
</header>
<nav class="nav">
  <a href="../">首页</a>
  <a href="../list.html">资讯列表</a>
  <a href="../about.html">关于本站</a>
  <a href="../sitemap.xml">站点地图</a>
</nav>
<main class="article">
  <h1 class="article-title">{t}</h1>
  <table class="article-meta">
{meta}
  </table>
  <section class="article-body">
{body}
  </section>
{link}  <p class="back"><a href="../list.html">← 返回资讯列表</a></p>
</main>
<footer class="site-footer">
  <p>{name} · {domain} · 虚构评测站点</p>
</footer>
</body>
</html>
""".format(t=render.esc(art["title"]), name=render.esc(s["name"]), desc=render.esc(s["desc"]),
           theme=s["type"], meta=meta, body=body, link=link_html,
           domain=render.esc(s["domain"]))


def build_annotations(out_root, arts, edge_pages, art_cache):
    ann_lines = []
    for a in arts:
        s = SOURCES[a["source"]]
        url = "https://%s/articles/%s.html" % (s["domain"], slug_for(a["id"], a["cat"]))
        golden = NL.join(article_body(a))
        ann = {
            "id": a["id"],
            "source_id": a["source"],
            "source_domain": s["domain"],
            "source_type": s["type"],
            "url": url,
            "title": a["title"],
            "publisher": a["org"],
            "doc_no": a["docno"],
            "published_at": a["pub"],
            "published_at_raw": a["pubraw"],
            "category": CATEGORY_NAME[a["cat"]],
            "tags": a["tags"],
            "deadline": a["deadline"],
            "deadline_raw": a["deadline_raw"],
            "deadline_type": a["deadline_type"],
            "has_deadline": bool(a["deadline"]),
            "summary": article_summary(a),
            "key_points": a["cover"],
            "conditions": a["conditions"],
            "amount_rules": a["amounts"],
            "amount_caps": [{"label": n, "limit_wan": v, "limit_cent": v * 10000}
                            for v, n in a["caps"]],
            "golden_text": golden,
            "repost_group": a["repost_group"],
            "has_variant": bool(a["repost_group"]),
            "attachments": [{"id": at["id"], "file": at["file"], "title": at["title"],
                             "kind": at["kind"],
                             "url": "https://%s/attachments/%s" % (s["domain"], at["file"])}
                            for at in a["attachments"]],
            "language": "zh-CN",
            "split": "test" if int(a["id"][1:]) % 4 == 0 else "dev",
            "content_class": "fictional",
        }
        ann_lines.append(json.dumps(ann, ensure_ascii=False, sort_keys=True))
    write_text(os.path.join(out_root, "data", "annotations.jsonl"), NL.join(ann_lines) + NL)

    edge_lines = []
    for g in REPOST_GROUPS:
        s = SOURCES[g["variant_source"]]
        edge_lines.append(json.dumps({
            "id": "v-" + g["group"], "kind": "repost_variant", "source_id": g["variant_source"],
            "source_domain": s["domain"],
            "url": "https://%s/articles/variant-%s.html" % (s["domain"], g["group"]),
            "title": g["variant_title"], "original_id": g["original"],
            "repost_group": g["group"], "published_at": art_cache[g["original"]]["pub"],
            "deadline": g["variant_deadline"], "deadline_raw": g["variant_deadline_raw"],
            "link_type": g["link_type"], "changes": g["changes"],
            "golden_text": g["variant_body"], "language": "zh-CN",
            "content_class": "fictional",
        }, ensure_ascii=False, sort_keys=True))
    for b in BROKEN_LINK_PAGES:
        s = SOURCES[b["source"]]
        edge_lines.append(json.dumps({
            "id": b["id"], "kind": "broken_link_page", "source_id": b["source"],
            "source_domain": s["domain"],
            "url": "https://%s/articles/%s.html" % (s["domain"], b["id"]),
            "title": b["title"], "original_id": b["related_original"],
            "repost_group": None, "published_at": art_cache[b["related_original"]]["pub"],
            "deadline": b["deadline"], "deadline_raw": b["deadline_raw"],
            "link_type": b["link_type"], "link_href": b["link_href"],
            "note": b["note"], "golden_text": b["body"], "language": "zh-CN",
            "content_class": "fictional",
        }, ensure_ascii=False, sort_keys=True))
    write_text(os.path.join(out_root, "data", "edge_cases.jsonl"), NL.join(edge_lines) + NL)
    return len(ann_lines), len(edge_lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()
    out_root = os.path.abspath(args.out)

    arts = attach_pdfs(build_articles())
    art_cache = {a["id"]: a for a in arts}

    for p in POLICY:
        compute_deadline(p["pub"], p["dk"], p["dday"], p["ddate"])

    edge_pages = build_edge_pages(art_cache)

    pages_by_source = {sid: [] for sid in SOURCES}
    for a in arts:
        pages_by_source[a["source"]].append(a)
    for e in edge_pages:
        pages_by_source[e["source"]].append(e)
    for sid in pages_by_source:
        pages_by_source[sid].sort(key=lambda x: (x["pub"], x["id"]))

    page_counts = {}
    for sid, pages in pages_by_source.items():
        page_counts[sid] = build_site(out_root, sid, pages)
        for e in pages:
            if e.get("_kind") == "edge":
                write_text(os.path.join(site_dir(out_root, sid), "articles", e["_slug"] + ".html"),
                           render_edge_page(e, art_cache))

    n_ann, n_edge = build_annotations(out_root, arts, edge_pages, art_cache)

    print("articles=%d annotations=%d edge_cases=%d" % (len(arts), n_ann, n_edge))
    for sid in SOURCES:
        print("  %s: %d pages, %d list pages, domain=%s" % (
            sid, len(pages_by_source[sid]), page_counts[sid], SOURCES[sid]["domain"]))
    print("  policy=%d industry=%d event=%d announcement=%d" % (
        len(POLICY), len(INDUSTRY), len(EVENTS), len(ANNOUNCE)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
