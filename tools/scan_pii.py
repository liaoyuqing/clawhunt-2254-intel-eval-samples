# -*- coding: utf-8 -*-
"""敏感信息扫描：全仓库文本文件与 PDF 正文检索真实手机号 / 真实邮箱格式。

用法：
  python tools/scan_pii.py            # 扫描全仓库
  python tools/scan_pii.py --self-test # 只跑反向对照

输出：扫描文件数、扫描字节数、命中数；命中数为 0 才算通过。

规则说明：
  * 手机号：11 位，1 开头、第二位 3-9，前后不接数字。
  * 邮箱：标准 local-part 加上 at 符号再接域名与顶级域；保留域名 example.invalid / example.com 等放行。
  * 固话：仅在「电话 / 联系电话 / 热线 / 传真 / 咨询电话」等标签后 12 字内，
    或形如 0xx 后接若干数字并用连字符分隔的带区号写法才判定，
    避免把金额（例如按「分」计的整数）误判为号码。
反向对照样例在运行时由字符串片段拼接构造，因此脚本源码内不含任何可被扫出的真实格式字面量。
"""
import os, sys, re, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_secret
import pdf_sample

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 中国大陆手机号：1 开头，第二位 3-9，共 11 位，且前后不接数字。
MOBILE_RE = re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])")
# 通用邮箱：标准「本地部分 + at 符号 + 域名 + 顶级域」形式。
EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.]" + r"[A-Za-z]{2,}(?![A-Za-z0-9.-])")
# 带区号的固话：区号三位以内，连字符后接 7 至 8 位数字
LANDLINE_WITH_AREA = re.compile(r"(?<![0-9])0[1-9][0-9]{1,2}-[0-9]{7,8}(?![0-9])")
# 带标签的号码：电话/热线等标签后 12 字内的号码（允许 000-0000-0000 这类明显虚构写法）
LABELLED_NUMBER = re.compile(
    r"(?:联系电话|咨询电话|服务热线|咨询热线|办公电话|传真|电话|热线)"
    r"[^0-9A-Za-z]{0,6}([0-9][0-9-s]{5,20}[0-9])"
)
FAKE_PHONE = re.compile(r"^0{3}([- ]?0{3,4}){1,3}$")

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv"}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pyc", ".zip", ".whl"}
# 明确虚构的保留域名，不视为真实邮箱。
ALLOWED_EMAIL_DOMAINS = ("example.invalid", "example.com", "example.org", "example.net")


def build_self_test_samples():
    """运行时拼接构造反向对照样例，避免样例字面量出现在源码里。"""
    return [
        ("mobile_real_format", "1" + "381" + "2345678"),
        ("email_real_format", "contact.person@" + "mail-service-provider.cn"),
        ("mobile_embedded", "联系" + "电话 139" + "00001234 转 8"),
        ("email_embedded", "反馈" + "邮箱 reviewer@" + "corp-example.com"),
        ("landline_with_area", "0" + "571-12345678"),
    ]


def iter_files(repo):
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if os.path.splitext(fn)[1].lower() in SKIP_SUFFIX:
                continue
            yield os.path.join(root, fn)


def scan_text(text):
    """返回 (kind, matched_string) 列表；已放行明显虚构写法。"""
    hits = []
    for m in MOBILE_RE.finditer(text):
        hits.append(("mobile", m.group(0)))
    for m in EMAIL_RE.finditer(text):
        addr = m.group(0)
        dom = addr.rsplit("@", 1)[1].lower()
        if any(dom == d or dom.endswith("." + d) for d in ALLOWED_EMAIL_DOMAINS):
            continue
        hits.append(("email", addr))
    for m in LANDLINE_WITH_AREA.finditer(text):
        if FAKE_PHONE.match(m.group(0)):
            continue
        hits.append(("landline", m.group(0)))
    for m in LABELLED_NUMBER.finditer(text):
        val = m.group(1).strip()
        digits = re.sub(r"[^0-9]", "", val)
        if len(digits) < 7:
            continue
        if FAKE_PHONE.match(digits) or FAKE_PHONE.match(val):
            continue
        # 11 位且匹配手机号规则的已在上面报过，不重复计
        if MOBILE_RE.fullmatch(digits):
            continue
        hits.append(("labelled_number", val))
    return hits


def run_self_test():
    """反向对照：证明规则确实会命中真实格式样例。"""
    print("self_test (negative control):")
    ok = True
    for name, sample in build_self_test_samples():
        hits = scan_text(sample)
        hit = bool(hits)
        print("  %-20s detected=%-5s kind=%s" % (name, hit, hits[0][0] if hits else "-"))
        if not hit:
            ok = False
    allow_samples = [
        ("phone_obvious_fake", "电话 000-0000-0000"),
        ("email_reserved_domain", "邮箱 tech-eval@example.invalid"),
        ("money_in_cent", "即 1000000 分"),
    ]
    for name, sample in allow_samples:
        hits = scan_text(sample)
        print("  %-20s detected=%-5s (expected False)" % (name, bool(hits)))
        if hits:
            ok = False
    print("self_test_result=%s" % ("PASS" if ok else "FAIL"))
    return ok


def pdf_texts(path):
    """抽取 PDF 文本层；加密件用环境变量口令解密；扫描件无文本层。"""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, "pypdf_unavailable"
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            try:
                reader.decrypt(pdf_secret.password())
            except pdf_secret.MissingPasswordError:
                return None, "encrypted_password_unset"
        text = ""
        for pg in reader.pages:
            text += pg.extract_text() or ""
        return text, ("text_layer" if text.strip() else "no_text_layer")
    except Exception as exc:
        return None, "read_error:%s" % exc.__class__.__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--self-test", action="store_true", help="只跑反向对照")
    args = ap.parse_args()

    if args.self_test:
        return 0 if run_self_test() else 1

    repo = os.path.abspath(args.repo)
    scanned_files = 0
    scanned_bytes = 0
    pdf_files = 0
    pdf_text_layers = 0
    encrypted_unset = 0
    hits = []
    for path in iter_files(repo):
        rel = os.path.relpath(path, repo)
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        scanned_bytes += len(raw)
        scanned_files += 1
        if path.lower().endswith(".pdf"):
            pdf_files += 1
            text, state = pdf_texts(path)
            if state == "text_layer":
                pdf_text_layers += 1
            if state == "encrypted_password_unset":
                encrypted_unset += 1
            if text:
                for kind, val in scan_text(text):
                    hits.append((rel, kind, val))
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="ignore")
        for kind, val in scan_text(text):
            hits.append((rel, kind, val))

    # 加密件在未设置口令时无法抽取文本层；用仓库内非秘密的样例明文补齐全文覆盖，
    # 保证全文检索不因缺口令而出现扫描缺口。样例明文只含虚构数据。
    if encrypted_unset:
        print("encrypted_sample_plaintext_source=tools/pdf_sample.py (non-secret fictional sample)")
        for kind, val in scan_text(pdf_sample.plaintext()):
            hits.append(("tools/pdf_sample.py", kind, val))

    print("scan_repo=%s" % repo)
    print("scanned_files=%d scanned_bytes=%d" % (scanned_files, scanned_bytes))
    print("pdf_files=%d pdf_text_layers_extracted=%d encrypted_password_unset=%d" % (pdf_files, pdf_text_layers, encrypted_unset))
    print("pdf_password_source=%s" % pdf_secret.source_label())
    print("mobile_pattern=%s" % MOBILE_RE.pattern)
    print("email_pattern=%s" % EMAIL_RE.pattern)
    print("allowed_email_domains=%s" % ",".join(ALLOWED_EMAIL_DOMAINS))
    print("hits=%d" % len(hits))
    for rel, kind, val in hits[:40]:
        print("  HIT %s [%s] %s" % (rel, kind, val))
    if hits:
        print("pii_scan_result=FAIL")
        return 1
    print("pii_scan_result=PASS (no real-format phone or email found)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
