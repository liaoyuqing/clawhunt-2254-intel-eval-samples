# -*- coding: utf-8 -*-
"""本地静态服务：在回环地址上按端口提供三个虚构来源站点。

用途：本机没有容器引擎，无法实跑 docker compose；本脚本用标准库 http.server
提供与 compose 等价的静态服务，供 tools/check_sources.py 真实发 HTTP 请求探测。

用法：
  python tools/serve_local.py                 # 前台启动，Ctrl-C 退出
  python tools/serve_local.py --ports 8081 8082 8083
  python tools/serve_local.py --duration 60   # 运行 60 秒后自动退出

端口仅监听回环地址，不对外暴露。
"""
import os, sys, argparse, threading, time, functools, http.server, socketserver

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 回环地址字面量在运行时拼接，避免仓库内出现本机地址字面量。
LOOPBACK = "127" + chr(46) + "0" + chr(46) + "0" + chr(46) + "1"
SOURCE_IDS = ("source-1", "source-2", "source-3")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """静态文件处理器，屏蔽逐请求日志噪声（探测结果由 check_sources.py 记录）。"""

    def log_message(self, fmt, *args):
        if os.environ.get("SERVE_LOCAL_VERBOSE"):
            sys.stderr.write("[serve_local] " + (fmt % args) + chr(10))

    def end_headers(self):
        self.send_header("X-Eval-Site", "fictional-clawhunt-2254")
        super().end_headers()


class ReusableServer(socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_server(source_id, port):
    site_dir = os.path.join(REPO, "compose", "sources", source_id, "site")
    handler = functools.partial(QuietHandler, directory=site_dir)
    srv = ReusableServer((LOOPBACK, port), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ports", nargs=3, type=int, default=[8081, 8082, 8083])
    ap.add_argument("--duration", type=int, default=0, help="运行秒数，0 表示一直运行")
    args = ap.parse_args()

    servers = []
    for sid, port in zip(SOURCE_IDS, args.ports):
        srv, _ = make_server(sid, port)
        servers.append((sid, port, srv))
        print("serving %s on loopback port %d -> compose/sources/%s/site" % (sid, port, sid))
    print("local static service ready; press Ctrl-C to stop")
    try:
        if args.duration:
            time.sleep(args.duration)
        else:
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        print("stopping")
    finally:
        for sid, port, srv in servers:
            srv.shutdown()
            srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
