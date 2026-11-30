# 标注规范（Annotation Guideline）

本规范适用于「情报简报评测样例集」的全部标注文件：

| 文件 | 行数 | Schema | 说明 |
| --- | --- | --- | --- |
| `data/annotations.jsonl` | 60 | `schema/annotation.schema.json` | 60 篇主体文章的标注，每行一篇文章 |
| `data/edge_cases.jsonl` | 13 | `schema/edge_case.schema.json` | 10 组跨来源转载改写变体 + 3 个没有正确原文链接的页面 |

两个文件均为 JSON Lines：UTF-8 编码，每行一个完整 JSON 对象，字段顺序按 key 排序，
行尾使用换行符。JSON Schema 采用 draft 2020-12。

> **样例只用于测试与评测。** 全部机构、企业、金额、日期、联系人均为虚构，
> 域名统一使用 example 保留域名，不得导入任何生产数据库。

## 一、通用规则

### 1.1 编码与格式

- 文件编码 UTF-8（无 BOM），JSONL 每行以 `\n` 结束。
- 所有字符串以中文原文为准，不做全角/半角归一，不做数字单位换算以外的改写。
- `golden_text` 为正文黄金文本，按渲染后的段落顺序以 `\n` 连接，
  每条与站点 HTML 中的段落文本逐字一致（由 `tools/validate_annotations.py` 断言）。

### 1.2 编号规则

| 前缀 | 类别 | 数量 | 编号范围 |
| --- | --- | --- | --- |
| `a` | `policy_notice` 政策通知 | 30 | a001–a030 |
| `b` | `industry_news` 行业动态 | 15 | b001–b015 |
| `c` | `event_notice` 活动通知 | 10 | c001–c010 |
| `d` | `announcement` 公告公示 | 5 | d001–d005 |

边界样例编号：转载变体 `v-g01`–`v-g10`（对应分组 `g01`–`g10`），
断链页 `e001`–`e003`。

### 1.3 来源归属

| source_id | 类型 | 域名 | 站点目录 |
| --- | --- | --- | --- |
| source-1 | `government` | gov-a.example | `compose/sources/source-1/site` |
| source-2 | `association` | assoc-b.example | `compose/sources/source-2/site` |
| source-3 | `media` | media-c.example | `compose/sources/source-3/site` |

域名必须落在 `example` 保留域名下（RFC 2606），不得出现真实域名。

## 二、字段口径

### 2.1 `id`

文章唯一编号。Schema 约束 `^[abcd][0-9]{3}$`。

### 2.2 `source_id` / `source_domain` / `source_type`

三者必须互相一致：`source_id` 决定站点目录，`source_domain` 必须与该来源的
RSS 与 sitemap 中使用的域名一致，`source_type` 取值为 `government` /
`association` / `media`。

### 2.3 `url`

文章的规范地址，形如 `https://<域名>/articles/<slug>.html`。
slug 规则：

| 类别 | slug 形式 | 示例 |
| --- | --- | --- |
| 政策通知 | `<id>-policy` | a001-policy |
| 行业动态 | `<id>-news` | b001-news |
| 活动通知 | `<id>-event` | c001-event |
| 公告公示 | `<id>-public` | d001-public |
| 转载变体 | `variant-<group>` | variant-g01 |
| 断链页 | `<id>` | e001 |

### 2.4 `title`

文章标题原文，含公文的完整标题（含「关于……的通知」）。转载变体的标题是
改写后的标题，与原始文章标题不同，但 `original_id` 指回原文。

### 2.5 `publisher`

发布机构名称，全部为虚构机构：
「甲市产业促进局」「甲市工业和信息化局」「甲市科学技术局」以及各行业协会、
促进会、联盟、运营中心等。不得出现任何真实机构名称。

### 2.6 `doc_no`

公文字号，形如「甲产〔2026〕7 号」。仅政策通知有发文字号，其余类别为 `null`。
方括号使用中文六角括号「〔〕」。

### 2.7 `published_at` / `published_at_raw`

- `published_at`：归一化日期 `YYYY-MM-DD`，取发布机构落款日期。
- `published_at_raw`：正文中的原始写法，如「2026年3月12日」。

### 2.8 `category` / `tags`

`category` 取四个枚举值之一。`tags` 为 1–6 个短标签，来自正文的栏目或主题词，
例如「技术改造」「资金扶持」「名单公示」。标签不重复。

### 2.9 `deadline` / `deadline_raw` / `deadline_type` / `has_deadline`

本组字段是本评测集的核心，也是第二人复查的主对象。

**`deadline`**：归一化后的截止日期 `YYYY-MM-DD`；文章没有截止日期时为 `null`。

**`deadline_raw`**：正文中出现的原始截止写法，逐字照抄，不得改写或翻译。

**`deadline_type`**：截止日期的表达口径，取值与含义：

| 取值 | 含义 | 归一化规则 | 样例 |
| --- | --- | --- | --- |
| `relative` | 相对日期：「自本通知发布之日起 N 日内」 | 发布日 + N 个自然日 | a001：发布 2026-03-12，30 日 → 2026-04-11 |
| `workdays` | 工作日：「自发布之日起 N 个工作日内」 | 发布日之后第 N 个工作日（周一至周五，不计法定节假日调整） | a004：发布 2026-04-08，20 个工作日 → 2026-05-06 |
| `absolute` | 绝对日期：「2026年4月10日 17:00 前」 | 直接取日期，丢弃时点 | a003 → 2026-04-10 |
| `publicity_end` | 公示期截止日 | 取公示期结束日 | d001 → 2026-06-18 |
| `none` | 正文无截止日期 | `deadline` 为 `null` | b001 |

**`has_deadline`**：布尔值，必须与 `deadline` 是否为 `null` 一致。

**常见歧义判定**

1. 「自本通知发布之日起 N 日内」中，发布日不计入 N 日（发布日次日为第 1 日）。
2. 「N 个工作日」按周一至周五计；本评测集的日期区间内不落在法定节假日调整上，
   归一化脚本 `tools/build_corpus.py` 与 `tools/review_rate.py` 使用同一算法，
   结果可复算。
3. 「2026年4月10日 17:00 前」中的时点不计入 `deadline`，只保留日期；
   时点信息保留在 `deadline_raw` 中。
4. 活动通知的「活动时间」不是截止日期，只有「作品提交截止」「采集截止」
   一类的提交流程节点才标为 `deadline`（c005 即属此类）。
5. 公告公示取公示期结束日作为截止日期，公示期开始日写入 `publicity_start` /
   `publicity_end`（见 `data/edge_cases.jsonl` 同构记录与 HTML 元信息表）。

### 2.10 `summary`

黄金摘要，由一句「主体 + 时间 + 事件」导语加关键事实构成，长度 40–400 字。
摘要必须覆盖 `key_points` 中的每一条关键事实（由校验脚本断言）。

### 2.11 `key_points`

摘要必须覆盖的关键事实清单，3–8 条，每条一个可独立核验的事实（含数值时写数值）。
政策通知的关键事实固定覆盖四类：支持方向、金额比例与上限、截止日期、申报方式。

### 2.12 `conditions` / `amount_rules` / `amount_caps`

- `conditions`：申报条件，逐条照抄正文，不做概括。非申报类文章为空数组。
- `amount_rules`：照抄式金额规则原文（例如「按不超过项目总投资的 30% 给予支持，
  单个项目支持金额不超过 50 万元」）。不得改写数字或单位。
- `amount_caps`：金额上限的结构化记录，每条含 `label`（上限名称）、
  `limit_wan`（万元）、`limit_cent`（分）。**单位换算规则：1 万元 = 10000 分，
  `limit_cent` 必须等于 `limit_wan` × 10000**，与平台统一技术约定一致。

### 2.13 `golden_text`

正文黄金文本，即去掉 HTML 标签后的完整正文，按段落以 `\n` 连接。
用于评测抽取结果与正文的逐字对齐。

### 2.14 `repost_group` / `has_variant`

- `repost_group`：转载分组编号 `g01`–`g10`；该文章有跨来源改写变体时填写，
  否则 `null`。
- `has_variant`：布尔值，与 `repost_group` 是否为 `null` 一致。

10 组转载改写变体的原始文章分别是：a007、a013、a020、b003、b009、b014、c002、
c005、c008、d003。变体落地来源覆盖三个站点，因此同一原始文章在不同来源下
有各自的改写版本。

### 2.15 `attachments`

文章挂载的 PDF 附件，字段含 `id`（`pdf-01`–`pdf-06`）、`file`、`title`、
`kind`（`text` / `scanned` / `encrypted`）、`url`。

6 个附件中：4 个文本型（可直接抽取文本层）、1 个扫描件（整页位图，无文本层，
抽取结果为空）、1 个加密件（设置打开口令，错误口令无法打开）。

### 2.16 `language` / `split` / `content_class`

- `language`：固定 `zh-CN`。
- `split`：`dev` 或 `test`，按文章序号对 4 取模划分，保证每类都同时有 dev 与 test。
- `content_class`：固定 `fictional`，声明内容为虚构，评测流水线据此拒绝入库。

## 三、边界样例规范

### 3.1 转载改写变体（`kind=repost_variant`）

10 条，编号 `v-g01`–`v-g10`。字段：

| 字段 | 口径 |
| --- | --- |
| `original_id` | 被转载的原始文章编号 |
| `repost_group` | 分组号，与原始文章的 `repost_group` 相同 |
| `changes` | 改写点列表，逐条说明与原文的差异（标题改写、段落顺序调整、措辞变化、条目化改叙述化等） |
| `link_type` | 固定 `correct`：变体页面提供可用的原文链接 |
| `deadline` / `deadline_raw` | 变体正文中出现的截止日期；原文无截止日期则变体也无 |

改写要求：变体不得与原文逐字相同。评测时可用「变体与原文相似度高」判定
去重失效，因此本评测集刻意让每组变体在标题、句序与措辞上都有可观测差异。

### 3.2 没有正确原文链接的页面（`kind=broken_link_page`）

3 条，编号 `e001`–`e003`，覆盖三种链接故障类型：

| link_type | 含义 | 样例 |
| --- | --- | --- |
| `wrong_path` | 链接指向不存在的路径 | e001 指向 `/articles/a007.html`，真实原文在 `/articles/a007-policy.html` |
| `missing` | 页面完全没有指向原文的超链接 | e002 正文声称整理自原文但无链接 |
| `wrong_target` | 链接指向另一篇无关文章 | e003 指向 a002，真实原文为 a020 |

字段 `note` 说明该页面的链接故障具体表现；`link_href` 在 `missing` 时为 `null`。

## 四、复查规范

- **复查范围**：不少于 60 篇的 20%。本评测集实际复查 20 篇（33.3%），
  分四轮覆盖四个类别，抽样规则与 `tools/review_rate.py` 中的分层抽样一致。
- **复查独立性**：第二人只阅读渲染后的文章 HTML 抽取截止日期，
  不读取 `data/annotations.jsonl` 中的 `deadline` 字段，因此一致率有意义。
- **记录字段**：`docs/review/review-log.csv` 每行记录 `article_id`、
  `source_id`、`category`、第一人截止日期、第二人截止日期、第二人原始写法、
  是否一致、是否有截止日期、复查人、复查日期、轮次说明。
- **一致率口径**：分母为「复查样本中第一人标注了截止日期的篇数」，
  即 `date_agreement = 一致篇数 / 该分母`。同时单独报告
  「两人都判定无截止日期」的一致率与整体字段一致率。
- **达标线**：覆盖率 ≥ 20%，截止日期一致率 ≥ 95%。

## 五、使用约束

1. 样例仅用于测试与评测，**不得进入生产数据库**；入库前须校验
   `content_class == "fictional"`。
2. 评测流水线读取 `data/annotations.jsonl` 与 `data/edge_cases.jsonl`，
  站点 URL 在本机由 `tools/serve_local.py` 提供，域名一律保持 example 保留域名不变。
3. 变更语料后必须重跑 `python tools/run_all_checks.py`，它会重建语料、
   校验标注、复查一致性、扫描敏感信息并把结果写入 `docs/checks/`。
4. 禁止向样例中写入真实个人信息、真实企业信息或真实联系方式；
   `tools/scan_pii.py` 会在每次全量检查时拦截。
