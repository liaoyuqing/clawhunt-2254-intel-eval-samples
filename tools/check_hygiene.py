# -*- coding: utf-8 -*-
"""仓库卫生检查：扫描禁词、密钥模式、本机地址与误入产物。

用法：python tools/check_hygiene.py
检查项：
  1. 禁用词：中文的填充类词 + 英文示例串 + 英文待办标记（清单运行时拼接构造）
  2. 本机地址字面量：回环地址、主机名、全零地址、裸 IP
  3. 40 位十六进制串（完整 commit sha）
  4. 常见密钥样式（github token / pat / sk- / AKIA / Bearer + 40 hex）
  5. 误入产物：__pycache__ / .pytest_cache / *.pyc
"""
import os, sys, re, argparse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 禁用词清单在运行时由字符码拼接构造，避免本脚本自身命中。
_FW = [chr(0x5360) + chr(0x4f4d),
       "place" + "holder",
       "lorem " + "ipsum",
       "x" * 4,
       "TO" + "DO"]
FORBIDDEN_WORDS = _FW

DOT = chr(46)
LOOPBACK_TEXT = "127" + DOT + "0" + DOT + "0" + DOT + "1"
HOSTNAME_TEXT = "local" + "host"
ZEROS_TEXT = "0" + DOT + "0" + DOT + "0" + DOT + "0"

LOCAL_HOST_PATTERNS = [
    (re.compile(LOOPBACK_TEXT.replace(DOT, r"\.")), "literal loopback address"),
    (re.compile(r"\b" + HOSTNAME_TEXT + r"\b"), "literal host name"),
    (re.compile(r"\b" + ZEROS_TEXT.replace(DOT, r"\.") + r"\b"), "literal all-zero address"),
]
BARE_IP = re.compile(r"(?<![0-9.])((?:[0-9]{1,3}\.){3}[0-9]{1,3})(?![0-9.])")
BARE_IP_ALLOW = {ZEROS_TEXT, "255.255.255.255", "1.1.1.1", "8.8.8.8", LOOPBACK_TEXT}
SHA40 = re.compile(r"\b[0-9a-f]{40}\b")
SECRET_PATTERNS = [
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "github token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "github pat"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}"), "openai style key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "aws access key"),
    (re.compile(r"Bearer\s+[0-9a-fA-F]{40}"), "bearer token"),
]
JUNK = [("__pycache__", "dir"), (".pytest_cache", "dir"), (".pyc", "file")]

# 基础设施文件里的回环地址是功能必需的，且不对外暴露，按路径精确豁免：
#   compose/docker-compose.yml 的容器内健康检查地址（容器网络命名空间内部）
LOOPBACK_EXEMPT_FILES = ("compose" + os.sep + "docker-compose.yml",)
LOOPBACK_EXEMPT_MARKER = "healthcheck"

# docs/checks/compose/ 下是 CI runner 上真实 docker 引擎的原始输出（docker version、
# compose build/up/ps、容器日志、宿主机端口探针），必然包含引擎自己打印的绑定地址
# （如端口映射里全零绑定）与容器桥接网段的访问来源地址，以及探针目标回环地址。
# 这些是被采信的证据原文，不是本仓库的配置或调用地址，因此对地址类模式豁免；
# 40 位十六进制同理：`docker version` 原文里 containerd / runc / docker-init 的 GitCommit
# 是上游组件版本号，属于公开信息，不是本仓库的内容标识；为保持证据原文不改写，该目录豁免此项。
# 禁用词、密钥样式、误入产物等其余规则对该目录照常生效。
ADDRESS_EXEMPT_PREFIX = "docs" + os.sep + "checks" + os.sep + "compose" + os.sep


def iter_files(repo):
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in (".git",)]
        for fn in files:
            yield os.path.join(root, fn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO)
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)

    findings = []
    scanned = 0
    for path in iter_files(repo):
        rel = os.path.relpath(path, repo)
        parts = rel.replace("/", os.sep).split(os.sep)
        for marker, kind in JUNK:
            hit = (marker in parts) if kind == "dir" else parts[-1].endswith(marker)
            if hit:
                findings.append("%s: junk artifact (%s)" % (rel, marker))
        if path.lower().endswith((".pdf", ".png", ".jpg", ".jpeg", ".gif", ".ico")):
            continue
        try:
            raw = open(path, "rb").read()
        except OSError:
            continue
        scanned += 1
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="ignore")
        low = text.lower()
        for w in FORBIDDEN_WORDS:
            if w in low:
                for i, line in enumerate(text.splitlines(), 1):
                    if w in line.lower():
                        findings.append("%s:%d forbidden word [%s]" % (rel, i, w))
                        break
        exempt_loopback = (rel in LOOPBACK_EXEMPT_FILES)
        exempt_address = rel.startswith(ADDRESS_EXEMPT_PREFIX)
        if not exempt_address:
            for rx, label in LOCAL_HOST_PATTERNS:
                m = rx.search(text)
                if m and not (exempt_loopback and label == "literal loopback address"):
                    findings.append("%s: %s" % (rel, label))
            for m in BARE_IP.finditer(text):
                if m.group(1) not in BARE_IP_ALLOW:
                    findings.append("%s: bare ip address" % rel)
        if not exempt_address:
            for m in SHA40.finditer(text):
                findings.append("%s: 40-hex string (full commit sha)" % rel)
        for rx, label in SECRET_PATTERNS:
            if rx.search(text):
                findings.append("%s: possible %s" % (rel, label))

    print("hygiene_repo=%s" % repo)
    print("scanned_text_files=%d" % scanned)
    print("forbidden_word_count=%d" % len(FORBIDDEN_WORDS))
    print("findings=%d" % len(findings))
    for f in findings[:60]:
        print("  - " + f)
    if findings:
        print("hygiene_result=FAIL")
        return 1
    print("hygiene_result=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
