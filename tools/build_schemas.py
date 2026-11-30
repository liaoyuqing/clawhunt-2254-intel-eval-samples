# -*- coding: utf-8 -*-
"""生成两个 JSON Schema 文件。用 json.dump 落盘，避免手写 JSON 时转义出错。

用法：python tools/build_schemas.py
"""
import os, sys, json

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)


def annotation_schema():
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://clawhunt-2254-intel-eval-samples.example/schema/annotation.schema.json",
        "title": "情报简报评测样例 · 单篇文章标注",
        "description": "data/annotations.jsonl 每行一篇文章的标注记录，全部内容为虚构测试数据。",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "id", "source_id", "source_domain", "source_type", "url", "title", "publisher",
            "published_at", "published_at_raw", "category", "tags", "deadline", "deadline_raw",
            "deadline_type", "has_deadline", "summary", "key_points", "conditions",
            "amount_rules", "amount_caps", "golden_text", "repost_group", "has_variant",
            "attachments", "language", "split", "content_class",
        ],
        "properties": {
            "id": {
                "type": "string",
                "pattern": r"^[abcd][0-9]{3}$",
                "description": "文章编号：a 政策通知 / b 行业动态 / c 活动通知 / d 公告公示",
            },
            "source_id": {"type": "string", "enum": ["source-1", "source-2", "source-3"]},
            "source_domain": {
                "type": "string",
                "enum": ["gov-a.example", "assoc-b.example", "media-c.example"],
                "description": "example 保留域名，不对应真实站点",
            },
            "source_type": {"type": "string", "enum": ["government", "association", "media"]},
            "url": {
                "type": "string",
                "pattern": r"^https://(gov-a|assoc-b|media-c)\.example/articles/[a-z0-9-]+\.html$",
            },
            "title": {"type": "string", "minLength": 8, "maxLength": 120},
            "publisher": {
                "type": "string", "minLength": 2, "maxLength": 60,
                "description": "虚构发布机构名称",
            },
            "doc_no": {
                "type": ["string", "null"],
                "pattern": r"^[一-龥]+〔\d{4}〕\d+ 号$",
                "description": "虚构发文字号；非公文类文章为 null",
            },
            "published_at": {
                "type": "string", "format": "date", "pattern": r"^\d{4}-\d{2}-\d{2}$",
            },
            "published_at_raw": {
                "type": "string", "minLength": 6,
                "description": "正文中的原始日期写法，例如 2026年3月12日",
            },
            "category": {
                "type": "string",
                "enum": ["policy_notice", "industry_news", "event_notice", "announcement"],
            },
            "tags": {
                "type": "array", "minItems": 1, "maxItems": 6,
                "items": {"type": "string", "minLength": 2, "maxLength": 20},
            },
            "deadline": {
                "type": ["string", "null"], "pattern": r"^\d{4}-\d{2}-\d{2}$",
                "description": "归一化截止日期；无截止日期为 null",
            },
            "deadline_raw": {
                "type": ["string", "null"], "maxLength": 120,
                "description": "正文中的原始截止写法：相对日期、工作日或绝对日期",
            },
            "deadline_type": {
                "type": "string",
                "enum": ["relative", "workdays", "absolute", "publicity_end", "none"],
            },
            "has_deadline": {"type": "boolean"},
            "summary": {
                "type": "string", "minLength": 40, "maxLength": 400, "description": "黄金摘要",
            },
            "key_points": {
                "type": "array", "minItems": 3, "maxItems": 8,
                "items": {"type": "string", "minLength": 6, "maxLength": 120},
                "description": "摘要必须覆盖的关键事实清单",
            },
            "conditions": {
                "type": "array", "maxItems": 8,
                "items": {"type": "string", "minLength": 6, "maxLength": 120},
                "description": "申报条件；非申报类文章为空数组",
            },
            "amount_rules": {
                "type": "array", "maxItems": 6,
                "items": {"type": "string", "minLength": 6, "maxLength": 120},
                "description": "照抄式金额规则原文",
            },
            "amount_caps": {
                "type": "array", "maxItems": 4,
                "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["label", "limit_wan", "limit_cent"],
                    "properties": {
                        "label": {"type": "string", "minLength": 2, "maxLength": 40},
                        "limit_wan": {"type": "integer", "minimum": 0, "maximum": 100000},
                        "limit_cent": {"type": "integer", "minimum": 0, "maximum": 1000000000},
                    },
                },
                "description": "金额上限，limit_cent 为按「分」计的整数",
            },
            "golden_text": {
                "type": "string", "minLength": 80, "maxLength": 4000,
                "description": "正文黄金文本",
            },
            "repost_group": {
                "type": ["string", "null"], "pattern": r"^g[0-9]{2}$",
                "description": "转载分组编号；无转载变体为 null",
            },
            "has_variant": {"type": "boolean"},
            "attachments": {
                "type": "array", "maxItems": 4,
                "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["id", "file", "title", "kind", "url"],
                    "properties": {
                        "id": {"type": "string", "pattern": r"^pdf-[0-9]{2}$"},
                        "file": {"type": "string", "pattern": r"^[a-z0-9.-]+\.pdf$"},
                        "title": {"type": "string", "minLength": 4, "maxLength": 80},
                        "kind": {"type": "string", "enum": ["text", "scanned", "encrypted"]},
                        "url": {
                            "type": "string",
                            "pattern": r"^https://(gov-a|assoc-b|media-c)\.example/attachments/[a-z0-9.-]+\.pdf$",
                        },
                    },
                },
            },
            "language": {"type": "string", "const": "zh-CN"},
            "split": {"type": "string", "enum": ["dev", "test"]},
            "content_class": {"type": "string", "const": "fictional"},
        },
    }


def edge_case_schema():
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://clawhunt-2254-intel-eval-samples.example/schema/edge_case.schema.json",
        "title": "情报简报评测样例 · 边界样例标注",
        "description": "data/edge_cases.jsonl 每行一条边界样例：10 组跨来源转载改写变体 + 3 个没有正确原文链接的页面。",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "id", "kind", "source_id", "source_domain", "url", "title", "original_id",
            "repost_group", "published_at", "deadline", "deadline_raw", "link_type",
            "golden_text", "language", "content_class",
        ],
        "properties": {
            "id": {"type": "string", "pattern": r"^(v-g[0-9]{2}|e[0-9]{3})$"},
            "kind": {"type": "string", "enum": ["repost_variant", "broken_link_page"]},
            "source_id": {"type": "string", "enum": ["source-1", "source-2", "source-3"]},
            "source_domain": {
                "type": "string",
                "enum": ["gov-a.example", "assoc-b.example", "media-c.example"],
            },
            "url": {
                "type": "string",
                "pattern": r"^https://(gov-a|assoc-b|media-c)\.example/articles/[a-z0-9-]+\.html$",
            },
            "title": {"type": "string", "minLength": 8, "maxLength": 120},
            "original_id": {
                "type": "string", "pattern": r"^[abcd][0-9]{3}$",
                "description": "被转载/被误链的原始文章编号",
            },
            "repost_group": {"type": ["string", "null"], "pattern": r"^g[0-9]{2}$"},
            "published_at": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
            "deadline": {"type": ["string", "null"], "pattern": r"^\d{4}-\d{2}-\d{2}$"},
            "deadline_raw": {"type": ["string", "null"], "maxLength": 120},
            "link_type": {
                "type": "string",
                "enum": ["correct", "wrong_path", "wrong_target", "missing"],
                "description": "原文链接状态；broken_link_page 只允许后三种",
            },
            "link_href": {
                "type": ["string", "null"],
                "description": "页面标注的原文链接地址；missing 时为 null",
            },
            "changes": {
                "type": "array", "maxItems": 6,
                "items": {"type": "string", "minLength": 4, "maxLength": 120},
                "description": "改写点说明；转载变体必填",
            },
            "note": {
                "type": "string", "maxLength": 200,
                "description": "链接异常说明；断链页必填",
            },
            "golden_text": {"type": "string", "minLength": 40, "maxLength": 2000},
            "language": {"type": "string", "const": "zh-CN"},
            "content_class": {"type": "string", "const": "fictional"},
        },
        "allOf": [
            {
                "if": {"properties": {"kind": {"const": "repost_variant"}}},
                "then": {
                    "required": ["changes"],
                    "properties": {
                        "repost_group": {"type": "string", "pattern": r"^g[0-9]{2}$"},
                        "link_type": {"const": "correct"},
                    },
                },
            },
            {
                "if": {"properties": {"kind": {"const": "broken_link_page"}}},
                "then": {
                    "required": ["note"],
                    "properties": {
                        "repost_group": {"type": "null"},
                        "link_type": {"enum": ["wrong_path", "wrong_target", "missing"]},
                    },
                },
            },
        ],
    }


def main():
    out = os.path.join(REPO, "schema")
    os.makedirs(out, exist_ok=True)
    for name, obj in (("annotation.schema.json", annotation_schema()),
                      ("edge_case.schema.json", edge_case_schema())):
        path = os.path.join(out, name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write(NL)
        # 立即回读验证可解析
        json.load(open(path, encoding="utf-8"))
        print("wrote %s (bytes=%d)" % (name, os.path.getsize(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
