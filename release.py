#!/usr/bin/env python3
"""OpenPerf build and GitHub release helper.

Usage:
  python release.py build           build portable exe + setup exe
  python release.py publish         build, push to GitHub, replace all releases
  python release.py push            commit + push only (no release)
"""
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OWNER, REPO = "Verolelb", "OpenPerf"
OUT = os.path.join(ROOT, "release_files")


def version():
    src = open(os.path.join(ROOT, "openperf.py"), encoding="utf-8").read()
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', src, re.M)
    return m.group(1) if m else "0.0.0"


def run(cmd, **kw):
    shown = [re.sub(r"://[^:@/]+:[^@/]+@", "://***@", str(c)) for c in cmd]
    print(">", " ".join(shown))
    return subprocess.run(cmd, check=True, **kw)


def sync_setup_version(ver):
    path = os.path.join(ROOT, "setup.py")
    s = open(path, encoding="utf-8").read()
    s2 = re.sub(r'^VERSION = "[^"]*"', 'VERSION = "%s"' % ver, s, count=1, flags=re.M)
    if s2 != s:
        open(path, "w", encoding="utf-8").write(s2)


def build():
    ver = version()
    sync_setup_version(ver)
    os.makedirs(OUT, exist_ok=True)
    # 1. portable exe
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
         "--windowed", "--uac-admin", "--name", "OpenPerf", "--icon", "openperf.ico",
         "--add-data", "lib/lhm;lib/lhm", "--hidden-import", "win32pdh",
         "--hidden-import", "pystray._win32",
         "--collect-all", "pythonnet", "--collect-all", "clr_loader",
         "--collect-all", "pystray", "openperf.py"], cwd=ROOT)
    portable = os.path.join(OUT, "OpenPerf-%s-portable.exe" % ver)
    shutil.copy2(os.path.join(ROOT, "dist", "OpenPerf.exe"), portable)
    # 2. setup exe (embeds the portable exe)
    stage = os.path.join(ROOT, "build_setup")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    shutil.copy2(portable, os.path.join(stage, "OpenPerf.exe"))
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
         "--windowed", "--name", "OpenPerf-setup", "--icon", "openperf.ico",
         "--add-data", "build_setup/OpenPerf.exe;.",
         "--hidden-import", "winreg", "setup.py"], cwd=ROOT)
    setup = os.path.join(OUT, "OpenPerf-%s-setup.exe" % ver)
    shutil.copy2(os.path.join(ROOT, "dist", "OpenPerf-setup.exe"), setup)
    for p in (os.path.join(ROOT, "build"), os.path.join(ROOT, "build_setup"),
              os.path.join(ROOT, "OpenPerf.spec"), os.path.join(ROOT, "OpenPerf-setup.spec")):
        shutil.rmtree(p, ignore_errors=True)
        if os.path.isfile(p):
            os.remove(p)
    # keep dist/OpenPerf.exe for local use
    shutil.copy2(portable, os.path.join(ROOT, "dist", "OpenPerf.exe"))
    print("built:", portable)
    print("built:", setup)
    return portable, setup


def token():
    out = subprocess.run(["git", "credential", "fill"], cwd=ROOT, input=b"protocol=https\nhost=github.com\n\n",
                         capture_output=True)
    for line in out.stdout.decode().splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    raise SystemExit("No GitHub token in git credential store")


def api(method, path, tok, data=None, files=None):
    import requests
    url = "https://api.github.com" + path
    headers = {"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
               "User-Agent": "OpenPerf-release"}
    r = requests.request(method, url, headers=headers, json=data, files=files, timeout=120)
    if r.status_code >= 400 and r.status_code != 404:
        raise SystemExit("GitHub API %s %s failed: %s %s" % (method, path, r.status_code, r.text[:300]))
    return r


def git(*args):
    run(["git", *args], cwd=ROOT)


def ensure_repo(tok):
    r = api("GET", "/repos/%s/%s" % (OWNER, REPO), tok)
    if r.status_code == 200:
        return
    api("POST", "/user/repos", tok, data={
        "name": REPO,
        "description": "Compact, resizable Windows performance monitor: CPU, GPU (3D, dedicated and shared memory), RAM, network, disks, temperatures, system tray icon and automatic updates.",
        "homepage": "https://github.com/%s/%s" % (OWNER, REPO),
        "has_issues": True, "has_wiki": False, "has_projects": False,
        "auto_init": False,
    })


def push_git(tok, ver):
    git_url = "https://github.com/%s/%s.git" % (OWNER, REPO)
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        git("init", "-b", "main")
    git("config", "user.name", "Verolelb")
    git("config", "user.email", "kuro59@gmail.com")
    if "origin" not in subprocess.run(["git", "remote"], cwd=ROOT, capture_output=True, text=True).stdout:
        git("remote", "add", "origin", git_url)
    git("add", "-A")
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    if status.strip():
        git("commit", "-m", "OpenPerf %s" % ver)
    git("push", "-f", "--follow-tags", "https://Verolelb:%s@github.com/%s/%s.git" % (tok, OWNER, REPO), "main")
    print("pushed main")


def publish():
    tok = token()
    ver = version()
    ensure_repo(tok)
    portable, setup = build()
    push_git(tok, ver)
    # remove every old release and tag
    rels = api("GET", "/repos/%s/%s/releases" % (OWNER, REPO), tok).json()
    for rel in rels:
        api("DELETE", "/repos/%s/%s/releases/%s" % (OWNER, REPO, rel["id"]), tok)
        print("deleted release", rel.get("tag_name"))
    tags = api("GET", "/repos/%s/%s/tags" % (OWNER, REPO), tok).json()
    for t in tags:
        api("DELETE", "/repos/%s/%s/git/refs/tags/%s" % (OWNER, REPO, t["name"]), tok)
        print("deleted tag", t["name"])
    tag = "v" + ver
    api("POST", "/repos/%s/%s/git/refs" % (OWNER, REPO), tok,
        data={"ref": "refs/tags/" + tag, "sha": api("GET", "/repos/%s/%s/git/ref/heads/main"
                                                    % (OWNER, REPO), tok).json()["object"]["sha"]})
    body = ("First public release of **OpenPerf** — a small, resizable performance monitor for Windows.\n\n"
            "**What it does**\n\n"
            "- CPU: usage, frequency, cores, model and real temperature\n"
            "- GPU: 3D usage, dedicated and shared memory, temperature and model (NVIDIA)\n"
            "- RAM, network speed and all disks with free space\n"
            "- Tiny resizable window, always-on-top option, tray icon\n"
            "- 11 languages, follows the Windows display language\n"
            "- Start with Windows option, automatic updates\n\n"
            "**Download**\n\n"
            "- **Windows 10 / 11 (64-bit)** only.\n"
            "- `OpenPerf-%s-portable.exe`: portable version, no installation. Double-click to run. "
            "Accept the administrator prompt (needed for the CPU temperature).\n"
            "- `OpenPerf-%s-setup.exe`: installer. Copies OpenPerf to your user folder and creates shortcuts.\n\n"
            "**License**\n\n"
            "OpenPerf is free and open source, under the GNU General Public License v3.0 (see LICENSE). "
            "You can use, share and change it; modified versions must stay under the same license and give the source code.\n\n"
            "OpenPerf checks this page on start and installs new versions automatically." % (ver, ver))
    rel = api("POST", "/repos/%s/%s/releases" % (OWNER, REPO), tok, data={
        "tag_name": tag, "target_commitish": "main", "name": "OpenPerf " + ver,
        "body": body, "draft": False, "prerelease": False}).json()
    upload_url = rel["upload_url"].split("{")[0]
    import requests
    for path, ctype in ((portable, "application/vnd.microsoft.portable-executable"),
                        (setup, "application/vnd.microsoft.portable-executable")):
        name = os.path.basename(path)
        with open(path, "rb") as f:
            r = requests.post(upload_url + "?name=" + name, headers={
                "Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
                "Content-Type": ctype, "User-Agent": "OpenPerf-release"}, data=f, timeout=600)
        if r.status_code >= 400:
            raise SystemExit("upload failed: %s %s" % (r.status_code, r.text[:300]))
        print("uploaded", name)
    print("release:", rel["html_url"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    elif cmd == "push":
        tok = token()
        ensure_repo(tok)
        push_git(tok, version())
    elif cmd == "publish":
        publish()
    else:
        raise SystemExit("unknown command: " + cmd)
