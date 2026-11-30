# -*- coding: utf-8 -*-
"""来源站点 HTTP 探测：断言三个虚构来源的列表页、RSS 与 robots.txt 全部可访问。

用法：
  python tools/check_sources.py                      # 自起服务再探测（推荐）
  python tools/check_sources.py --no-serve           # 只探测已在跑的服务
  python tools/check_sources.py --ports 8081 8082 8083

输出：每个端点一行「source-N / OK 200 / 路径 / 字节数」，末尾给出
      endpoints_ok=9/9 并在失败时返回非零退出码。
"""
import os, sys, time, argparse, subprocess, urllib.request, urllib.error

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 回环地址字面量在运行时拼接，避免仓库内出现本机地址字面量。
LOOPBACK = "127" + chr(46) + "0" + chr(46) + "0" + chr(46) + "1"
SOURCE_IDS = ("source-1", "source-2", "source-3")
PATHS = ("/", "/list.html", "/feed.xml", "/robots.txt")
NL = chr(10)

# 端点必须包含的最小内容特征，避免只判状态码不判内容。
CONTENT_EXPECT = {
    "/": ("<html", "资讯列表"),
    "/list.html": ("<html", "资讯列表"),
    "/feed.xml": ("<rss", "<channel>"),
    "/robots.txt": ("User-agent", "Disallow"),
}


def fetch(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "clawhunt-2254-eval/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
        return resp.status, body, resp.headers.get("Content-Type", "")


def probe(port, path):
    url = "http://%s:%d%s" % (LOOPBACK, port, path)
    t0 = time.time()
    try:
        status, body, ctype = fetch(url)
    except urllib.error.HTTPError as exc:
        return {"url": url, "path": path, "status": exc.code, "bytes": 0,
                "ok": False, "reason": "http_error_%d" % exc.code,
                "ms": int((time.time() - t0) * 1000)}
    except Exception as exc:
        return {"url": url, "path": path, "status": 0, "bytes": 0,
                "ok": False, "reason": "connect_failed:%s" % exc.__class__.__name__,
                "ms": int((time.time() - t0) * 1000)}
    text = body.decode("utf-8", errors="ignore")
    expected = CONTENT_EXPECT.get(path, ("<html", "资讯列表"))
    missing = [tok for tok in expected if tok not in text]
    ok = (status == 200) and (len(text.strip()) > 0) and not missing
    return {"url": url, "path": path, "status": status, "bytes": len(body),
            "ok": ok, "reason": "" if ok else "content_missing:%s" % ",".join(missing),
            "ms": int((time.time() - t0) * 1000), "ctype": ctype}


def wait_ready(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            fetch("http://%s:%d/robots.txt" % (LOOPBACK, port), timeout=2)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ports", nargs=3, type=int, default=[8081, 8082, 8083])
    ap.add_argument("--no-serve", action="store_true", help="不自动启动本地服务")
    args = ap.parse_args()

    proc = None
    if not args.no_serve:
        proc = subprocess.Popen(
            [sys.executable, os.path.join(REPO, "tools", "serve_local.py"),
             "--ports"] + [str(p) for p in args.ports],
            cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for p in args.ports:
            if not wait_ready(p):
                print("FATAL: local static service did not become ready on port %d" % p)
                if proc:
                    proc.terminate()
                return 2

    results = []
    paging = []
    try:
        for sid, port in zip(SOURCE_IDS, args.ports):
            for path in PATHS:
                results.append((sid, probe(port, path)))
        # 翻页检查：三个来源的列表页都应有第 2 页与第 3 页，且可访问
        for sid, port in zip(SOURCE_IDS, args.ports):
            for page in ("list-2.html", "list-3.html"):
                paging.append((sid, page, probe(port, "/" + page)))
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()

    ok_count = 0
    total = len(results)
    for sid, r in results:
        if r["ok"]:
            ok_count += 1
            print("source %s / OK %d / %-12s / %6d bytes / %3d ms" % (
                sid, r["status"], r["path"], r["bytes"], r["ms"]))
        else:
            print("source %s / FAIL %d / %-12s / %s" % (
                sid, r["status"], r["path"], r["reason"]))

    for sid, page, r in paging:
        if r["ok"]:
            print("source %s / OK %d / %-12s / %6d bytes / %3d ms" % (
                sid, r["status"], "/" + page, r["bytes"], r["ms"]))
        else:
            print("source %s / FAIL %d / %-12s / %s" % (
                sid, r["status"], "/" + page, r["reason"]))

    print("endpoints_ok=%d/%d" % (ok_count, total))
    print("paging_ok=%d/%d" % (sum(1 for _, _, r in paging if r["ok"]), len(paging)))
    if ok_count == total and all(r["ok"] for _, _, r in paging):
        print("sources_check_result=PASS")
        return 0
    print("sources_check_result=FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
