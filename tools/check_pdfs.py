# -*- coding: utf-8 -*-
"""校验 6 个 PDF 附件：文本层可抽取性、扫描件无文本层、加密件需口令。

用法：python tools/check_pdfs.py
输出：每个附件的字节数、页数、是否加密、抽取到的字符数，并断言期望成立。
"""
import os, sys, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_edge import ATTACHMENTS

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASSWORD = "clawhunt-2254-eval"


def main():
    from pypdf import PdfReader
    att_dir = os.path.join(REPO, "data", "attachments")
    rows = []
    failures = []
    for at in ATTACHMENTS:
        path = os.path.join(att_dir, at["file"])
        if not os.path.isfile(path):
            failures.append("missing file: %s" % at["file"])
            continue
        size = os.path.getsize(path)
        reader = PdfReader(path)
        encrypted = bool(reader.is_encrypted)
        if encrypted:
            opened = reader.decrypt(PASSWORD)
            pages = len(reader.pages)
            text = ""
            for pg in reader.pages:
                text += pg.extract_text() or ""
            status = "encrypted_openable"
        else:
            pages = len(reader.pages)
            text = ""
            for pg in reader.pages:
                text += pg.extract_text() or ""
            status = "text" if text.strip() else "no_text_layer"
        rows.append({"id": at["id"], "file": at["file"], "kind": at["kind"],
                     "bytes": size, "pages": pages, "encrypted": encrypted,
                     "extracted_chars": len(text.strip()), "status": status})
        if at["kind"] == "text" and not text.strip():
            failures.append("%s expected extractable text" % at["file"])
        if at["kind"] == "scanned" and text.strip():
            failures.append("%s expected NO text layer (scanned)" % at["file"])
        if at["kind"] == "encrypted" and not encrypted:
            failures.append("%s expected encrypted" % at["file"])
        if at["kind"] == "encrypted" and not text.strip():
            failures.append("%s expected text after decrypt" % at["file"])
    for r in rows:
        print("%-8s %-34s kind=%-9s bytes=%-7d pages=%d encrypted=%-5s chars=%-5d %s" % (
            r["id"], r["file"], r["kind"], r["bytes"], r["pages"], r["encrypted"],
            r["extracted_chars"], r["status"]))
    # 加密件在错误口令下必须打不开
    enc = [a for a in ATTACHMENTS if a["kind"] == "encrypted"][0]
    r2 = PdfReader(os.path.join(att_dir, enc["file"]))
    wrong = r2.decrypt("wrong-password")
    print("encrypted_wrong_password_decrypt_result=%s (expected 0)" % wrong)
    if wrong != 0:
        failures.append("encrypted file opened with wrong password")
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  - " + f)
        return 1
    print("pdf_check=OK count=%d" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
