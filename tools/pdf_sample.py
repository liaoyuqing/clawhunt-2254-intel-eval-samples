# -*- coding: utf-8 -*-
"""加密 PDF 样例的非秘密内容定义。

这里只放评测样例的明文内容与页脚（样例的公开部分），**不含任何口令**。
加密件的打开口令一律经环境变量 PDF_DECRYPT_PASSWORD 由 tools/pdf_secret.py 读取，
仓库内不保存口令字面量。build_pdfs.py 用本模块生成加密件；scan_pii.py 在未设置
口令时用本模块覆盖该样例的文本，保证全文扫描不留缺口。
"""
NL = chr(10)

ENCRYPTED_SAMPLE_PARAS = [
    "本文件为加密 PDF，用于评测流程中附件无法直接抽取正文的场景。",
    "文件用途：情报简报评测样例集中的加密附件样例。",
    "打开口令由评测方按需分发，本仓库不记录明文口令。",
    "全文内容为虚构测试数据，不含任何真实机构、真实企业或真实个人信息。",
]
ENCRYPTED_SAMPLE_FOOTER = "虚构评测附件 · 加密件"


def plaintext():
    """返回加密样例的明文内容（非秘密）。"""
    return NL.join(ENCRYPTED_SAMPLE_PARAS)
