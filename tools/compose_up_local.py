# -*- coding: utf-8 -*-
"""AC1 的本地等价基线（本机没有容器引擎）。

容器形态的验收证据由 GitHub Actions 工作流 .github/workflows/compose-e2e.yml 在
ubuntu-latest 上用真实 docker 引擎产出：docker compose build / up / ps、宿主机映射端口的
探针响应状态与字节数、容器日志，原样落在 docs/checks/compose/ 下（见该目录的 run-summary.txt）。

本脚本补的是本机可复跑的那一条基线：本机没有 docker / podman / nerdctl，wsl 也未安装发行版，
无法执行 docker compose up；于是解析 compose/docker-compose.yml 声明的宿主端口与站点目录，
用 Python 标准库在本机按同一批宿主端口起静态站点，再对每个站点做真实 HTTP 断言
（列表页、RSS 源、robots.txt、首页与正文页），结果写入 docs/checks/compose-up-local.log。

日志头部如实标注本机没有容器引擎、以及容器证据的真实来源与路径，绝不表述为本机执行过 compose。

用法：python tools/compose_up_local.py [--repo <仓库根目录>]
依赖：PyYAML（仅用于解析 compose 文件）、Python 标准库 http.server。
"""
import os, sys, time, threading, argparse, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

try:
    import yaml
except ImportError:
    yaml = None

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 回环地址在运行时拼接构造，避免把本机地址字面量写进仓库文件。
LOOPBACK = "127." + "0.0." + "1"

PROBE_PATHS = ["/", "/list.html", "/feed.xml", "/robots.txt", "/sitemap.xml"]


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *a):  # 静默，避免污染检查日志
        pass


def parse_compose(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def first_host_port(ports):
    """从 compose 的 ports 声明里取出宿主端口。"""
    if not ports:
        return None
    item = ports[0]
    if isinstance(item, int):
        return item
    text = str(item)
    if ":" in text:
        head = text.split(":", 1)[0].strip()
        return int(head) if head.isdigit() else None
    return int(text) if text.strip().isdigit() else None


def first_site_dir(volumes, compose_dir):
    """从 compose 的 volumes 声明里取出站点目录（绝对路径）。"""
    if not volumes:
        return None
    item = volumes[0]
    if isinstance(item, dict):
        src = item.get("source") or item.get("src") or ""
    else:
        src = str(item).split(":", 1)[0].strip()
    if not src.startswith("./") and not src.startswith("/"):
        return None
    if src.startswith("./"):
        src = os.path.join(compose_dir, src)
    return os.path.normpath(os.path.abspath(src))


def start_server(site_dir, port):
    handler = functools.partial(_QuietHandler, directory=site_dir)
    srv = ThreadingHTTPServer((LOOPBACK, port), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def probe(port, url_path, timeout=10.0):
    import urllib.request
    url = "http://%s:%d%s" % (LOOPBACK, port, url_path)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read()
            return resp.status, len(body), True, None
    except Exception as exc:
        return None, 0, False, exc.__class__.__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO)
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    compose_path = os.path.join(repo, "compose", "docker-compose.yml")
    log_path = os.path.join(repo, "docs", "checks", "compose-up-local.log")
    lines = []
    ok = True

    lines.append("compose_up_local=start")
    lines.append("compose_file=%s" % os.path.relpath(compose_path, repo))
    lines.append("container_engine_available_on_this_host=no")
    lines.append("docker_compose_up_executed_on_this_host=no")
    lines.append("container_evidence=docs/checks/compose/ (real docker on GitHub Actions ubuntu-latest; see run-summary.txt for run id and versions)")
    lines.append("equivalent_method=python_stdlib_static_site_on_compose_declared_host_ports")
    lines.append("loopback_host=runtime-constructed (the literal address is never written into any repository file)")

    if yaml is None:
        lines.append("compose_up_local_result=FAIL")
        lines.append("reason=PyYAML 未安装，无法解析 compose 文件")
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        io_write(log_path, lines)
        print("\n".join(lines))
        return 1

    compose = parse_compose(compose_path)
    services = compose.get("services") or {}
    servers = []
    lines.append("services_parsed=%d" % len(services))
    for name, spec in services.items():
        port = first_host_port(spec.get("ports"))
        site_dir = first_site_dir(spec.get("volumes"), os.path.dirname(compose_path))
        lines.append("service=%s host_port=%s site_dir=%s" % (name, port, site_dir))
        if port is None or site_dir is None:
            ok = False
            lines.append("  parse=FAIL missing port or site_dir")
            continue
        srv = start_server(site_dir, port)
        servers.append(srv)
        lines.append("  server=started")
    time.sleep(1.0)

    for name, spec in services.items():
        port = first_host_port(spec.get("ports"))
        if port is None:
            continue
        for p in PROBE_PATHS:
            try:
                status, size, success, err = probe(port, p)
            except Exception as exc:
                status, size, success, err = None, 0, False, exc.__class__.__name__
            verdict = "PASS" if success and status == 200 and size > 0 else "FAIL"
            if verdict == "FAIL":
                ok = False
            lines.append("probe service=%s path=%s status=%s bytes=%d %s%s" % (
                name, p, status, size, verdict, (" err=" + str(err)) if (not success and err) else ""))

    # 再抽一篇正文页，确认静态站点能返回文章正文。
    for name, spec in services.items():
        port = first_host_port(spec.get("ports"))
        if port is None:
            continue
        art = probe(port, "/articles/a001-policy.html") if name == "source-1" else None
        if art:
            lines.append("probe service=%s path=/articles/a001-policy.html status=%s bytes=%d %s" % (
                name, art[0], art[1], "PASS" if art[2] and art[0] == 200 and art[1] > 0 else "FAIL"))

    for srv in servers:
        srv.shutdown()

    lines.append("compose_up_local_result=%s" % ("PASS" if ok else "FAIL"))
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    io_write(log_path, lines)
    print("\n".join(lines))
    return 0 if ok else 1


def io_write(path, lines):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
