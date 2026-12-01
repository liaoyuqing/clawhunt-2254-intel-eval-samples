# -*- coding: utf-8 -*-
"""一键跑完全部检查并把真实输出写入 docs/checks/。

用法：python tools/run_all_checks.py [--skip-rebuild]
产物（每次运行覆盖）：
  docs/checks/sources-check.log     三个来源的 HTTP 探测（AC1）
  docs/checks/compose-lint.log      compose 配置静态校验（AC1）
  docs/checks/annotations-check.log 标注 Schema 与一致性校验（AC2）
  docs/checks/review-rate.log       第二人复查覆盖率与一致率（AC3）
  docs/checks/pii-scan.log          敏感信息扫描与反向对照（AC4）
  docs/checks/pdf-check.log         PDF 附件属性校验
  docs/checks/hygiene-check.log     仓库卫生检查（禁词 / 密钥 / 本机地址 / 误入产物）
  docs/checks/pytest.log            pytest 回归测试
  docs/checks/run-all-summary.log   汇总

退出码 0 表示全部通过。
"""
import os, sys, subprocess, argparse, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = os.path.join(REPO, "docs", "checks")
PY = sys.executable


def run_step(name, argv, log_name, env=None):
    """执行一个命令，把真实 stdout/stderr 写入日志文件。"""
    print("=== %s ===" % name)
    proc = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, env=env)
    out = proc.stdout or ""
    err = proc.stderr or ""
    body = out
    if err.strip():
        body += ("--- stderr ---" + chr(10)) + err
    header = ("# command: %s" % " ".join(argv)) + chr(10) +              ("# exit_code: %d" % proc.returncode) + chr(10) +              ("# generated_at: %s" % datetime.datetime.now().isoformat(timespec="seconds")) + chr(10)
    path = os.path.join(CHECKS, log_name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(header + body)
    # 每步结束后清掉 Python 字节码缓存，避免误入产物被卫生检查判为不通过
    clean_bytecode_cache()
    # 控制台也打印，便于直接观察
    for line in out.splitlines():
        print("  " + line)
    if proc.returncode != 0:
        print("  [exit=%d] FAILED (see %s)" % (proc.returncode, os.path.join("docs", "checks", log_name)))
    else:
        print("  [exit=0] OK -> docs/checks/%s" % log_name)
    return proc.returncode


def clean_bytecode_cache():
    """删除仓库内的 __pycache__ 与 .pytest_cache 目录（仅删缓存，不动源码）。"""
    import shutil
    for root, dirs, _files in os.walk(REPO):
        for d in list(dirs):
            if d in ("__pycache__", ".pytest_cache"):
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)
                dirs.remove(d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-rebuild", action="store_true", help="不重建语料与附件")
    args = ap.parse_args()
    os.makedirs(CHECKS, exist_ok=True)

    results = []

    if not args.skip_rebuild:
        results.append(("build_corpus", run_step(
            "build corpus", [PY, "tools/build_corpus.py", "--out", "."],
            "build-corpus.log")))
        results.append(("build_pdfs", run_step(
            "build pdfs", [PY, "tools/build_pdfs.py", "--out", "."],
            "build-pdfs.log")))
        results.append(("build_schemas", run_step(
            "build schemas", [PY, "tools/build_schemas.py"],
            "build-schemas.log")))

    results.append(("compose_lint", run_step(
        "compose lint", [PY, "tools/check_compose.py"], "compose-lint.log")))
    results.append(("sources_check", run_step(
        "sources http probe", [PY, "tools/check_sources.py"], "sources-check.log")))
    results.append(("compose_up_local", run_step(
        "compose equivalent local http probe", [PY, "tools/compose_up_local.py"],
        "compose-up-local.log")))
    results.append(("annotations", run_step(
        "annotation schema validation", [PY, "tools/validate_annotations.py"],
        "annotations-check.log")))
    results.append(("review_rate", run_step(
        "second reviewer rate", [PY, "tools/review_rate.py", "--write"], "review-rate.log")))
    results.append(("pii_self_test", run_step(
        "pii scanner negative control", [PY, "tools/scan_pii.py", "--self-test"],
        "pii-scan-self-test.log")))
    results.append(("pii_scan", run_step(
        "pii full scan", [PY, "tools/scan_pii.py"], "pii-scan.log")))
    results.append(("pdf_check", run_step(
        "pdf attachment check", [PY, "tools/check_pdfs.py"], "pdf-check.log")))
    results.append(("hygiene", run_step(
        "repository hygiene check", [PY, "tools/check_hygiene.py"], "hygiene-check.log")))
    results.append(("pytest", run_step(
        "pytest regression suite", [PY, "-m", "pytest", "tests/", "-v", "--no-header", "-p", "no:cacheprovider"],
        "pytest.log")))

    failed = [name for name, rc in results if rc != 0]
    summary = []
    summary.append("# run-all summary")
    summary.append("# generated_at: %s" % datetime.datetime.now().isoformat(timespec="seconds"))
    summary.append("# compose_up_local: local baseline HTTP probe on the compose-declared host ports (no container engine on this host)")
    summary.append("# container_engine_available_on_this_host: no (docker/podman/nerdctl all missing on this host)")
    summary.append("# container_evidence: docs/checks/compose/ -- real docker compose build + up + ps + port probes captured on GitHub Actions ubuntu-latest")
    for name, rc in results:
        summary.append("%-16s exit=%d %s" % (name, rc, "OK" if rc == 0 else "FAIL"))
    summary.append("checks_total=%d checks_failed=%d" % (len(results), len(failed)))
    summary.append("result=%s" % ("PASS" if not failed else "FAIL"))
    with open(os.path.join(CHECKS, "run-all-summary.log"), "w", encoding="utf-8", newline="") as f:
        f.write(chr(10).join(summary) + chr(10))
    print("=== summary ===")
    for line in summary:
        print("  " + line)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
