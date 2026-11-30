# -*- coding: utf-8 -*-
"""HTML 渲染层：三个虚构来源的列表页、文章页、RSS 与 robots.txt。

站点纯静态，无外部依赖、无脚本调用；所有链接均为站内相对路径或 example 保留域名。
"""
import os, sys, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from corpus import SOURCES, build_articles, attach_pdfs, article_body, article_summary, slug_for

PAGE_SIZE = 10  # 每页 10 篇
NL = chr(10)    # 换行常量：避免源码内出现字面转义序列


def esc(s):
    return html.escape(s, quote=True)


def _nav(path_prefix):
    """三个来源共用的站内导航（首页 / 列表页 / 关于 / 站点地图）。"""
    return (
        '<nav class="nav">'
        '<a href="{p}/">首页</a>'
        '<a href="{p}/list.html?page=1">资讯列表</a>'
        '<a href="{p}/about.html">关于本站</a>'
        '<a href="{p}/sitemap.xml">站点地图</a>'
        '</nav>'
    ).format(p=path_prefix)


CAT_LABEL = {"policy": "政策通知", "industry": "行业动态", "event": "活动通知",
             "announcement": "公告公示", "repost": "转载改写", "edge": "链接异常样例"}


def render_index(sid, path_prefix, latest):
    s = SOURCES[sid]
    latest_items = NL.join(
        '      <li><span class="date">{d}</span><a href="{p}/articles/{slug}.html">{t}</a></li>'.format(
            d=esc(a["pub"]), p=path_prefix, slug=slug_for(a["id"], a["cat"]), t=esc(a["title"]))
        for a in latest)
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name}（虚构来源站点）</title>
<link rel="alternate" type="application/rss+xml" title="{name} RSS" href="feed.xml">
<link rel="stylesheet" href="style.css">
</head>
<body class="theme-{theme}">
<header class="site-header">
  <div class="brand">{name}</div>
  <div class="brand-sub">{desc} · 全部内容为虚构测试数据</div>
</header>
{nav}
<main class="home">
  <section class="notice">
    <h2>本站性质说明</h2>
    <p>本站为情报简报评测专用的虚构来源站点，域名使用 example 保留域名，不对应任何真实机构、真实企业或真实人员。</p>
    <p>站点内容仅用于模型抽取、摘要与信息抽取评测，不得用于任何生产业务或对外发布。</p>
  </section>
  <section class="cols">
    <h2>最新发布</h2>
    <ul class="latest">
{latest}
    </ul>
    <p class="more"><a href="{p}/list.html?page=1">查看全部资讯与翻页 →</a></p>
  </section>
</main>
<footer class="site-footer">
  <p>{name} · {domain} · 虚构评测站点 · 域名依据 RFC 2606 保留</p>
</footer>
</body>
</html>
""".format(
        name=esc(s["name"]), desc=esc(s["desc"]), theme=s["type"], domain=esc(s["domain"]),
        nav=_nav(path_prefix), p=path_prefix, latest=latest_items)


def render_list(sid, path_prefix, page_no, total_pages, items):
    s = SOURCES[sid]
    rows = []
    for a in items:
        rows.append(
            '      <tr><td class="c-date">{d}</td>'
            '<td class="c-cat"><span class="tag cat-{cat}">{catname}</span></td>'
            '<td class="c-title"><a href="{p}/articles/{slug}.html">{t}</a></td>'
            '<td class="c-org">{org}</td></tr>'.format(
                d=esc(a["pub"]), cat=a["cat"], catname=CAT_LABEL[a["cat"]],
                p=path_prefix, slug=slug_for(a["id"], a["cat"]),
                t=esc(a["title"]), org=esc(a["org"])))
    links = []
    if page_no > 1:
        links.append('<a class="page-prev" href="{p}/list.html?page={n}">上一页</a>'.format(
            p=path_prefix, n=page_no - 1))
    if page_no < total_pages:
        links.append('<a class="page-next" href="{p}/list.html?page={n}">下一页</a>'.format(
            p=path_prefix, n=page_no + 1))
    pager = NL.join("      " + x for x in links) if links else '      <span class="page-none">已是最后一页</span>'
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>资讯列表 第 {page} 页 · {name}</title>
<link rel="alternate" type="application/rss+xml" title="{name} RSS" href="feed.xml">
<link rel="stylesheet" href="style.css">
</head>
<body class="theme-{theme}">
<header class="site-header">
  <div class="brand">{name}</div>
  <div class="brand-sub">{desc} · 第 {page}/{total} 页</div>
</header>
{nav}
<main class="list-page">
  <h1>资讯列表</h1>
  <table class="list-table">
    <thead><tr><th>发布日期</th><th>类别</th><th>标题</th><th>发布机构</th></tr></thead>
    <tbody>
{rows}
    </tbody>
  </table>
  <div class="pager">
{pager}
  </div>
</main>
<footer class="site-footer">
  <p>{name} · {domain} · 虚构评测站点 · 每页 {size} 篇 · 共 {total} 篇</p>
</footer>
</body>
</html>
""".format(
        page=page_no, total=total_pages, name=esc(s["name"]), desc=esc(s["desc"]),
        theme=s["type"], nav=_nav(path_prefix), p=path_prefix,
        rows=NL.join(rows), pager=pager, domain=esc(s["domain"]), size=PAGE_SIZE)


def render_article(sid, path_prefix, a):
    s = SOURCES[sid]
    body_lines = article_body(a)
    paras = NL.join("      <p>%s</p>" % esc(x) for x in body_lines)
    meta_rows = [
        ("文章编号", a["id"]),
        ("来源", "%s（%s）" % (s["name"], s["domain"])),
        ("发布机构", a["org"]),
        ("发布日期", a["pub"]),
        ("文号", a["docno"] or "—"),
        ("类别", CAT_LABEL[a["cat"]]),
    ]
    if a["repost_group"]:
        meta_rows.append(("转载分组", a["repost_group"]))
    if a["deadline"]:
        meta_rows.append(("截止日期", "%s（%s）" % (a["deadline"], a["deadline_raw"])))
    meta = NL.join(
        '      <tr><th>%s</th><td>%s</td></tr>' % (esc(k), esc(str(v))) for k, v in meta_rows)
    att = ""
    if a["attachments"]:
        items = []
        for at in a["attachments"]:
            href = path_prefix + "attachments/" + at["file"] if path_prefix else "attachments/" + at["file"]
            items.append(
                '        <li><a href="{h}">{t}</a> <span class="att-kind">{k}</span>'
                '<br><span class="att-desc">{d}</span></li>'.format(
                    h=esc(href), t=esc(at["title"]), k=esc(at["kind"]), d=esc(at["desc"])))
        att = ('  <section class="attachments">' + NL +
               '    <h2>附件</h2>' + NL +
               '    <ul>' + NL + NL.join(items) + NL +
               '    </ul>' + NL +
               '  </section>' + NL)
    keypoints = ""
    if a["cover"]:
        lis = NL.join("      <li>%s</li>" % esc(c) for c in a["cover"])
        keypoints = ('  <section class="keypoints">' + NL +
                     '    <h2>关键事实</h2>' + NL +
                     '    <ul>' + NL + lis + NL +
                     '    </ul>' + NL +
                     '  </section>' + NL)
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t} · {name}</title>
<link rel="alternate" type="application/rss+xml" title="{name} RSS" href="feed.xml">
<link rel="stylesheet" href="style.css">
</head>
<body class="theme-{theme}">
<header class="site-header">
  <div class="brand">{name}</div>
  <div class="brand-sub">{desc}</div>
</header>
{nav}
<main class="article">
  <h1 class="article-title">{t}</h1>
  <p class="article-summary">摘要：{sum}</p>
  <table class="article-meta">
{meta}
  </table>
  <section class="article-body">
{paras}
  </section>
{keypoints}{att}  <p class="back"><a href="{p}/list.html?page=1">← 返回资讯列表</a></p>
</main>
<footer class="site-footer">
  <p>{name} · {domain} · 虚构评测站点</p>
</footer>
</body>
</html>
""".format(
        t=esc(a["title"]), name=esc(s["name"]), desc=esc(s["desc"]), theme=s["type"],
        nav=_nav(path_prefix), sum=esc(article_summary(a)), meta=meta,
        paras=paras, keypoints=keypoints, att=att, p=path_prefix,
        domain=esc(s["domain"]))


def render_feed(sid, path_prefix, items):
    s = SOURCES[sid]
    base = "https://" + s["domain"]
    entries = []
    for a in items:
        link = "%s/articles/%s.html" % (base, slug_for(a["id"], a["cat"]))
        pub_dt = datetime.datetime.strptime(a["pub"], "%Y-%m-%d").strftime("%a, %d %b %Y 09:00:00 +0800")
        cat = CAT_LABEL[a["cat"]]
        item_lines = [
            "    <item>",
            "      <title>%s</title>" % esc(a["title"]),
            "      <link>%s</link>" % esc(link),
            '      <guid isPermaLink="true">%s</guid>' % esc(link),
            "      <pubDate>%s</pubDate>" % esc(pub_dt),
            "      <category>%s</category>" % esc(cat),
            "      <description>%s</description>" % esc(article_summary(a)),
            "    </item>",
        ]
        entries.append(NL.join(item_lines))
    head = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        "    <title>%s（虚构来源）资讯 RSS</title>" % esc(s["name"]),
        "    <link>%s/</link>" % esc(base),
        '    <atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>' % esc(base),
        "    <description>%s。全部内容为虚构测试数据，仅用于评测。</description>" % esc(s["desc"]),
        "    <language>zh-cn</language>",
        "    <lastBuildDate>%s</lastBuildDate>" % datetime.datetime(
            2026, 12, 1, 8, 0, 0).strftime("%a, %d %b %Y 08:00:00 +0800"),
    ]
    tail = ["  </channel>", "</rss>"]
    return NL.join(head + entries + tail) + NL


def render_robots(sid):
    s = SOURCES[sid]
    lines = [
        "# robots.txt for %s (%s)" % (s["name"], s["domain"]),
        "# 虚构评测站点：以下 Disallow 路径用于测试采集器的 robots 遵循能力。",
        "User-agent: *",
        "Disallow: /internal/",
        "Disallow: /admin/",
        "Disallow: /drafts/",
        "Disallow: /search?",
        "Allow: /",
        "",
        "User-agent: BadBot",
        "Disallow: /",
        "",
    ]
    return NL.join(lines)


def render_about(sid, path_prefix):
    s = SOURCES[sid]
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>关于本站 · {name}</title>
<link rel="stylesheet" href="style.css">
</head>
<body class="theme-{theme}">
<header class="site-header"><div class="brand">{name}</div><div class="brand-sub">{desc}</div></header>
{nav}
<main class="article">
  <h1>关于本站</h1>
  <p>本站是情报简报评测用的虚构来源站点，来源类型为{theme}。</p>
  <p>站点内所有机构名称、企业名称、金额、日期、联系人均为虚构，不对应任何真实主体。</p>
  <p>域名使用 example 保留域名。RSS 位于 feed.xml，抓取规则位于 robots.txt。</p>
</main>
<footer class="site-footer"><p>{name} · {domain}</p></footer>
</body>
</html>
""".format(name=esc(s["name"]), desc=esc(s["desc"]), theme=s["type"],
           nav=_nav(path_prefix), domain=esc(s["domain"]))


CSS = """/* 虚构评测站点样式，无外部字体与外链资源 */
* { box-sizing: border-box; }
body { margin: 0; font-family: "Microsoft YaHei", "PingFang SC", sans-serif; color: #222; background: #f7f7f7; }
.site-header { background: #1f4e79; color: #fff; padding: 16px 24px; }
.brand { font-size: 22px; font-weight: bold; }
.brand-sub { font-size: 12px; opacity: .85; margin-top: 4px; }
.nav { background: #e9eef4; padding: 10px 24px; }
.nav a { margin-right: 16px; color: #1f4e79; text-decoration: none; font-size: 14px; }
main { max-width: 960px; margin: 20px auto; padding: 0 16px; }
.home .notice { background: #fff; border-left: 4px solid #c0504d; padding: 12px 16px; }
.list-table { width: 100%; border-collapse: collapse; background: #fff; }
.list-table th, .list-table td { border: 1px solid #ddd; padding: 8px; font-size: 14px; text-align: left; }
.list-table th { background: #e9eef4; }
.c-date { width: 110px; color: #666; }
.c-org { width: 220px; color: #444; }
.tag { display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: 12px; color: #fff; }
.cat-policy { background: #c0504d; } .cat-industry { background: #1f4e79; }
.cat-event { background: #4f8a10; } .cat-announcement { background: #8064a2; }
.pager { margin: 16px 0; display: flex; gap: 12px; }
.pager a { color: #1f4e79; }
.article { background: #fff; padding: 20px 24px; }
.article-title { font-size: 22px; line-height: 1.5; margin: 0 0 12px; }
.article-summary { background: #f2f6fa; padding: 10px 12px; color: #444; font-size: 14px; }
.article-meta { border-collapse: collapse; margin: 12px 0 20px; width: 100%; }
.article-meta th, .article-meta td { border: 1px solid #e3e3e3; padding: 6px 10px; font-size: 13px; text-align: left; }
.article-meta th { width: 110px; background: #f7f7f7; }
.article-body p { line-height: 1.9; font-size: 15px; }
.keypoints, .attachments { border-top: 2px solid #e9eef4; margin-top: 18px; padding-top: 10px; }
.att-kind { font-size: 12px; color: #fff; background: #666; padding: 1px 6px; border-radius: 3px; }
.att-desc { font-size: 13px; color: #666; }
.broken-link .warn { color: #c0504d; font-size: 14px; }
.broken-link .note, .origin-link .note { color: #777; font-size: 13px; }
.site-footer { text-align: center; color: #888; font-size: 12px; padding: 20px; }
.theme-association .site-header { background: #4f8a10; }
.theme-media .site-header { background: #7f3f00; }
.theme-association .nav { background: #eef5e4; }
.theme-media .nav { background: #f7efe6; }
"""
