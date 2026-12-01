# 情报虚构评测样例集与本地虚构来源站点

> 工单编号 2254（【S5-INTEL-033】会员空间平台 · 情报虚构评测样例集与本地虚构来源站点）
>
> **全部内容为虚构。** 机构名称、企业名称、金额、日期、联系方式、域名均为虚构测试数据，
> 域名统一使用 RFC 2606 的 example 保留域名，不对应任何真实机构、真实企业或真实人员。
> 本样例集**只用于测试与评测**，不得进入生产数据库（每条标注带 `content_class="fictional"` 标记）。

本仓库交付两件东西：

1. **三个可在本地运行的虚构来源站点**（政府部门官网样式 / 行业协会 / 权威媒体），
   静态 HTML，含列表页（带翻页）、RSS、robots.txt。
2. **情报简报评测样例集**：60 篇主体文章的标注 + 10 组跨来源转载改写变体 +
   3 个没有正确原文链接的页面 + 6 个 PDF 附件 + 标注规范 + 第二人复查记录。

## 一、目录结构

```
.
├── README.md
├── .github/
│   └── workflows/
│       └── compose-e2e.yml            容器形态取证工作流（CI 真跑 docker compose）
├── compose/
│   ├── docker-compose.yml              三个来源站点的 compose 定义
│   └── sources/
│       ├── source-1/                   政府部门官网样式（gov-a.example）
│       │   ├── Dockerfile
│       │   └── site/                   静态站点根目录
│       │       ├── index.html          首页
│       │       ├── list.html           列表页第 1 页
│       │       ├── list-2.html         列表页第 2 页
│       │       ├── list-3.html         列表页第 3 页
│       │       ├── feed.xml            RSS 2.0
│       │       ├── robots.txt          含若干 Disallow 路径
│       │       ├── sitemap.xml
│       │       ├── style.css
│       │       ├── about.html
│       │       └── articles/*.html     文章页与边界样例页
│       ├── source-2/                   行业协会样式（assoc-b.example）
│       └── source-3/                   权威媒体样式（media-c.example）
├── data/
│   ├── annotations.jsonl               60 行，每行一篇主体文章的标注
│   ├── edge_cases.jsonl                13 行，10 个转载变体 + 3 个断链页
│   └── attachments/                    6 个 PDF 附件
│       ├── policy-apply-form-a002.pdf      文本型
│       ├── policy-guide-a009.pdf           文本型
│       ├── report-industry-b005.pdf        文本型
│       ├── public-list-d001.pdf            文本型
│       ├── scan-public-list-d003.pdf       扫描件（无文本层）
│       └── event-guideline-c010.pdf        加密件（错误口令打不开）
├── schema/
│   ├── annotation.schema.json          主体文章标注 JSON Schema（draft 2020-12）
│   └── edge_case.schema.json           边界样例标注 JSON Schema（draft 2020-12）
├── docs/
│   ├── requirements/
│   │   └── annotation-guideline.md     标注规范文档（含全部字段口径）
│   ├── review/
│   │   └── review-log.csv              第二人复查记录（20 篇）
│   └── checks/                         全部检查的真实输出日志
├── tools/
│   ├── build_corpus.py                 一键重建语料与站点
│   ├── build_pdfs.py                   一键重建 6 个 PDF 附件
│   ├── build_schemas.py                一键生成两个 JSON Schema
│   ├── serve_local.py                  本地静态服务（回环地址，按端口分流）
│   ├── check_sources.py                三个来源的 HTTP 探测
│   ├── check_compose.py                compose 配置静态校验
│   ├── validate_annotations.py         标注 Schema 与一致性校验
│   ├── review_rate.py                  复查覆盖率与一致率计算
│   ├── scan_pii.py                     真实手机号 / 邮箱格式扫描（含反向对照）
│   ├── check_pdfs.py                   PDF 附件属性校验
│   ├── compose_up_local.py            compose 声明端口的等价本地 HTTP 取证
│   ├── pdf_secret.py                  从环境变量读取 PDF 解密口令
│   ├── pdf_sample.py                  加密样例的非秘密明文样张
│   ├── run_all_checks.py               跑完全部检查并写日志
│   ├── corpus.py / render.py           语料装配与 HTML 渲染
│   └── data_*.py                       三张原始语料数据表
└── tests/
    └── test_delivery.py                pytest 回归测试（36 条）
```

## 二、语料规模

| 项目 | 数量 | 说明 |
| --- | --- | --- |
| 主体文章 | 60 | 政策通知 30、行业动态 15、活动通知 10、公告公示 5 |
| 跨来源转载改写变体 | 10 组 | 分组 g01–g10，每组 1 个改写版本 |
| 没有正确原文链接的页面 | 3 | wrong_path / missing / wrong_target 各 1 |
| PDF 附件 | 6 | 文本型 4、扫描件 1、加密件 1 |
| 站点列表页 | 每源 3 页 | 每页 10 篇 |
| 标注记录 | 60 + 13 | 两份 JSONL，各配一份 JSON Schema |

政策通知按需求覆盖四类要点：**申报条件**、**截止日期**（相对日期 / 工作日 / 绝对日期
三种写法）、**照抄式金额规则**、**相对日期写法**；金额上限同时给出「万元」与按平台
统一约定换算的「分」整数（1 万元 = 10000 分）。

## 三、运行方式

### 3.1 用 Docker Compose 起三个来源站点（容器路径，CI 实测）

```bash
cd compose
docker compose up -d
```

三个站点分别在 compose 映射端口 8081 / 8082 / 8083 上提供列表页、RSS 与 robots.txt：

| 来源 | 站点 | compose 映射端口 | 站点目录 |
| --- | --- | --- | --- |
| source-1 | 甲市产业促进局门户网站（政府部门官网样式） | 8081 | `compose/sources/source-1/site` |
| source-2 | 甲市产业协会联合门户（行业协会样式） | 8082 | `compose/sources/source-2/site` |
| source-3 | 甲市权威资讯门户（权威媒体样式） | 8083 | `compose/sources/source-3/site` |

启动后可访问的路径（每个来源都有这三类）：

- `/` 首页
- `/list.html`、`/list-2.html`、`/list-3.html` 列表页与翻页
- `/feed.xml` RSS 2.0 订阅源
- `/robots.txt` 抓取规则
- `/articles/<slug>.html` 文章页
- `/attachments/<file>.pdf` 附件

这条命令在交付环境里由 CI 真实执行过：`.github/workflows/compose-e2e.yml` 在
GitHub Actions 的 ubuntu-latest 上跑 `docker compose build` 与 `docker compose up -d`，
等三个 service 全部 healthy，再经宿主机映射端口逐条打探针。原始输出已提交在
`docs/checks/compose/`：`docker-version.txt`、`compose-build.log`、`compose-up.log`、
`compose-ps.txt`、`probes.txt`、`compose-logs.txt`，另加 `run-summary.txt`
（run id、run URL、commit、docker 与 compose 版本、探针统计）。
本机没有容器引擎，本地跑不了这一条，因此仓库另提供下面这条等价基线。

### 3.2 等价本地启动（本机没有容器引擎时的基线路径）

```bash
python tools/serve_local.py
```

该脚本用标准库 `http.server` 在本机回环地址上按 8081 / 8082 / 8083 三个端口
提供与 compose 完全相同的静态文件，只监听回环，不对外暴露。服务启动后：

```bash
python tools/check_sources.py
```

该脚本会真实发起 HTTP 请求，逐个断言三个来源的 `/`、`/list.html`、`/feed.xml`、
`/robots.txt` 以及 `/list-2.html`、`/list-3.html` 全部返回 200 且内容非空。

同一批端口的等价取证还可以由 `python tools/compose_up_local.py` 完成：它解析
`compose/docker-compose.yml` 声明的宿主端口与站点目录，在回环上按同一批端口起
静态站点，再做同样的 HTTP 断言，并把真实输出写进
`docs/checks/compose-up-local.log`。

### 3.3 重建语料

```bash
python tools/build_corpus.py --out .   # 站点 HTML + 标注 JSONL
python tools/build_pdfs.py --out .     # 6 个 PDF 附件
python tools/build_schemas.py          # 两个 JSON Schema
```

重建可复现：站点 HTML、标注 JSONL 与两个 Schema 重建后与仓库内文件逐字节相同；
6 个 PDF 附件的页数、文本层内容与字节数一致，但 PDF 内部的创建时间与文件 ID 记录的是
重建时刻，所以哈希会变——比对 PDF 时看 `python tools/check_pdfs.py` 的输出，不要比哈希。
语料数据源在 `tools/data_policy.py`、`tools/data_news.py`、`tools/data_edge.py` 三张表里，
站点渲染在 `tools/render.py`。

## 四、检查与测试

一条命令跑完全部检查，并把真实输出写进 `docs/checks/`：

```bash
python tools/run_all_checks.py
```

单独跑某一项：

```bash
python tools/check_sources.py         # AC1 三个来源的 HTTP 探测
python tools/check_compose.py         # AC1 compose 配置静态校验 + 汇总 CI 容器证据
python tools/compose_up_local.py      # AC1 compose 声明端口的等价本地 HTTP 基线
python tools/validate_annotations.py  # AC2 标注 Schema 与一致性校验
python tools/review_rate.py --write   # AC3 复查覆盖率与一致率，并写出 review-log.csv
python tools/scan_pii.py              # AC4 真实手机号 / 邮箱格式扫描
python tools/scan_pii.py --self-test  # AC4 反向对照：证明扫描规则会变红
python tools/check_pdfs.py            # PDF 附件属性校验
python -m pytest tests/ -v            # 回归测试
```

依赖：Python 3.11 标准库 + `jsonschema`、`PyYAML`、`reportlab`、`Pillow`、`pypdf`、
`pytest`。运行检查不需要 Docker。

## 五、评测用法

评测流水线读取 `data/annotations.jsonl` 与 `data/edge_cases.jsonl`：

- `golden_text` 是正文黄金文本，用于逐字对齐抽取结果。
- `summary` + `key_points` 用于「摘要必须覆盖的关键事实清单」评测。
- `deadline` / `deadline_raw` / `deadline_type` 用于截止日期抽取评测，
  相对日期与工作日两种口径可由 `published_at` 复算。
- `amount_rules` + `amount_caps` 用于金额规则抽取评测，`limit_cent` 按「分」给出。
- `repost_group` 用于跨来源转载去重评测；10 个 `edge_cases.jsonl` 里的
  `broken_link_page` 用于「原文链接不可用」评测。
- 每条记录都带 `content_class="fictional"`，入库前应据此断言拒绝生产库写入。

## 六、已知边界

1. **容器路径由 CI 真跑，本机没有容器引擎**（docker / podman / nerdctl 均不存在，
   wsl 未安装发行版）。`docker compose build` 与 `docker compose up -d` 在
   GitHub Actions 的 ubuntu-latest 上真实执行，产物见 `docs/checks/compose/`；
   本机的 compose 文件只做 YAML 解析与字段结构校验，站点连通性由按 compose 声明端口
   起的本地静态服务加真实 HTTP 探测覆盖（`docs/checks/compose-lint.log`、
   `docs/checks/compose-up-local.log`、`docs/checks/sources-check.log`）。
2. 站点为纯静态 HTML，无后端、无 JavaScript 运行环境、无搜索接口；
   `robots.txt` 里声明的 `/internal/`、`/admin/`、`/drafts/`、`/search?`
   路径**不实际存在**，它们的用途是给采集器的 robots 遵循能力提供可断言的规则。
3. 附件扫描件是程序生成的合成位图（150 DPI），不是真实文档扫描；
   加密件使用 AES-256，解密口令**不在仓库内保存任何字面量**，由环境变量
   `PDF_DECRYPT_PASSWORD` 提供（读取逻辑见 `tools/pdf_secret.py`）。未设置该变量时，
   `tools/check_pdfs.py` 会跳过「解密后可抽取文本」这一项并记为
   `encrypted_password_unset`，`tools/scan_pii.py` 用 `tools/pdf_sample.py` 里
   非秘密的虚构明文样张补齐全文覆盖；`tools/build_pdfs.py` 会保留仓库内既有的
   加密件，不覆盖、不猜测口令。
4. 工作日口径按周一至周五计，不含法定节假日调整；相对日期按发布日次日为第 1 日计。
5. 样例为中文单语，没有多语种对照；`split` 字段按文章序号对 4 取模划分 dev/test，
   规模较小，不足以支撑统计显著性结论，只适合做回归与冒烟。
