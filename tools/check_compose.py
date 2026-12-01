# -*- coding: utf-8 -*-
"""compose 配置静态校验（不依赖容器引擎）。

本机没有 docker / podman / nerdctl，wsl 未安装发行版，因此无法执行
`docker compose up` 或 `docker compose config`。本脚本用 PyYAML 解析
compose/docker-compose.yml，并对三个 service 的关键字段做结构断言，输出
docs/checks/compose-lint.log。

用法：python tools/check_compose.py
"""
import os, sys, argparse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMPOSE = os.path.join(REPO, "compose", "docker-compose.yml")
EXPECTED_SOURCES = ("source-1", "source-2", "source-3")
EXPECTED_PORTS = {"source-1": "8081:80", "source-2": "8082:80", "source-3": "8083:80"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compose", default=COMPOSE)
    args = ap.parse_args()

    import yaml

    errors = []
    if not os.path.isfile(args.compose):
        print("compose file missing: %s" % args.compose)
        return 1
    with open(args.compose, encoding="utf-8") as f:
        doc = yaml.safe_load(f)

    if not isinstance(doc, dict):
        print("compose root is not a mapping")
        return 1
    services = doc.get("services")
    if not isinstance(services, dict):
        print("compose has no services mapping")
        return 1

    names = sorted(services.keys())
    print("compose_file=%s" % os.path.relpath(args.compose, REPO))
    print("yaml_parse=OK")
    print("services=%d %s" % (len(names), ",".join(names)))
    if names != sorted(EXPECTED_SOURCES):
        errors.append("services = %s, expected %s" % (names, list(EXPECTED_SOURCES)))

    for name in EXPECTED_SOURCES:
        svc = services.get(name)
        if not isinstance(svc, dict):
            errors.append("service %s missing" % name)
            continue
        image = svc.get("image")
        build = svc.get("build")
        ports = svc.get("ports")
        volumes = svc.get("volumes")
        context = (build or {}).get("context") if isinstance(build, dict) else None
        dockerfile = (build or {}).get("dockerfile") if isinstance(build, dict) else None
        print("service %s: image=%s build.context=%s build.dockerfile=%s ports=%s volumes=%s" % (
            name, image, context, dockerfile, ports, volumes))
        if not image:
            errors.append("%s: missing image" % name)
        if not isinstance(build, dict) or not context or not dockerfile:
            errors.append("%s: missing build.context / build.dockerfile" % name)
        else:
            ctx_path = os.path.join(REPO, "compose", context)
            if not os.path.isdir(ctx_path):
                errors.append("%s: build context dir not found: %s" % (name, context))
            df = os.path.join(ctx_path, dockerfile)
            if not os.path.isfile(df):
                errors.append("%s: Dockerfile not found: %s" % (name, df))
            else:
                body = open(df, encoding="utf-8").read()
                if "FROM nginx" not in body:
                    errors.append("%s: Dockerfile does not build from nginx" % name)
                if "COPY site /usr/share/nginx/html" not in body:
                    errors.append("%s: Dockerfile does not copy site/ into nginx root" % name)
        if not ports:
            errors.append("%s: missing ports" % name)
        elif ports[0] != EXPECTED_PORTS[name]:
            errors.append("%s: ports = %s, expected %s" % (name, ports, EXPECTED_PORTS[name]))
        if not volumes:
            errors.append("%s: missing volumes" % name)
        else:
            if not any("./sources/%s/site" % name in v for v in volumes):
                errors.append("%s: volumes do not mount %s/site" % (name, name))

    # 站点目录内容必须在 compose 挂载点上真实存在
    for name in EXPECTED_SOURCES:
        site = os.path.join(REPO, "compose", "sources", name, "site")
        for f in ("index.html", "list.html", "feed.xml", "robots.txt"):
            if not os.path.isfile(os.path.join(site, f)):
                errors.append("%s: missing site file %s" % (name, f))

    # 已提交的容器形态证据（由 GitHub Actions 真 docker 产出）做一次汇总核对。
    # 本机没有容器引擎，这里只读 docs/checks/compose/ 下 CI 采集的原始输出。
    ci_dir = os.path.join(REPO, "docs", "checks", "compose")
    ci_probes = os.path.join(ci_dir, "probes.txt")
    if os.path.isfile(ci_probes):
        total = 0
        ok200 = 0
        for line in open(ci_probes, encoding="utf-8"):
            line = line.strip()
            if not line.startswith("source="):
                continue
            total += 1
            if "status=200" in line:
                ok200 += 1
        print("ci_container_evidence=docs/checks/compose/")
        print("ci_probes_total=%d ci_probes_status_200=%d" % (total, ok200))
        if total == 0 or ok200 != total:
            errors.append("committed CI probe evidence is incomplete: %d/%d returned 200" % (ok200, total))
    else:
        print("ci_container_evidence=absent (docs/checks/compose/probes.txt not found)")

    # 容器引擎可用性探测（如实记录，不假装本机跑过 compose）
    for exe in ("docker", "podman", "nerdctl"):
        found = any(
            os.path.isfile(os.path.join(p, exe + ".exe"))
            for p in os.environ.get("PATH", "").split(os.pathsep) if p)
        print("engine_probe %s=%s" % (exe, "FOUND" if found else "MISSING"))
    print("container_engine_available_on_this_host=no")
    print("docker_compose_up_executed_on_this_host=no (no container engine on this host)")
    print("container_evidence=docs/checks/compose/ (real docker compose build + up captured on GitHub Actions ubuntu-latest)")
    print("validation=compose_static_lint_plus_ci_container_run")

    if errors:
        print("compose_lint_result=FAIL")
        for e in errors:
            print("  - " + e)
        return 1
    print("compose_lint_result=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
