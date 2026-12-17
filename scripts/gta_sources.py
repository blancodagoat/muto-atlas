#!/usr/bin/env python3
"""Local clones of the public GTA V reference repos, used offline by the other scripts.

  gta_sources.py sync [--root DIR]   clone (depth 1) or fast-forward every repo, remember DIR
  gta_sources.py status              where each repo is, and its commit

Repos:
  alloc8or      alloc8or/gta5-nativedb-data        reverse-engineered native names, builds, comments
  durtyfree     DurtyFree/gta-v-data-dumps         data dumps (anims, peds, ptfx, world objects...)
  ps4natives    x3shakir/PS4-GTA-V-Natives         native headers per old build (names at that build)
  decompiled    calamity-inc/GTA-V-Decompiled-Scripts   Rockstar's game scripts, decompiled

The root is taken from the MUTO_GTA_SOURCES environment variable, else data/gta_sources.json
(written by sync), else none: every caller then falls back to its old online behaviour.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
CONFIG = os.path.join(DATA, "gta_sources.json")

REPOS = {
    "alloc8or": ("alloc8or/gta5-nativedb-data", "gta5-nativedb-data"),
    "durtyfree": ("DurtyFree/gta-v-data-dumps", "gta-v-data-dumps"),
    "ps4natives": ("x3shakir/PS4-GTA-V-Natives", "PS4-GTA-V-Natives"),
    "decompiled": ("calamity-inc/GTA-V-Decompiled-Scripts", "GTA-V-Decompiled-Scripts"),
}


def root():
    env = os.environ.get("MUTO_GTA_SOURCES")
    if env:
        return env
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f).get("root")
    except (OSError, ValueError):
        return None


def path(key, *parts):
    """Path inside a local clone, or None when that clone (or file) is not there."""
    base = root()
    if not base:
        return None
    p = os.path.join(base, REPOS[key][1], *parts)
    return p if os.path.exists(p) else None


def git(args, cwd=None):
    return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)


def cmd_sync(args):
    base = os.path.abspath(args.root or root() or "")
    if not args.root and not root():
        sys.exit("no root yet: pass --root DIR once")
    os.makedirs(base, exist_ok=True)
    failed = 0
    for key, (slug, folder) in REPOS.items():
        dest = os.path.join(base, folder)
        if os.path.isdir(os.path.join(dest, ".git")):
            r = git(["pull", "--ff-only", "-q"], cwd=dest)
            verb = "updated"
        else:
            r = git(["clone", "-q", "--depth", "1", "https://github.com/{}.git".format(slug), dest])
            verb = "cloned"
        if r.returncode:
            failed += 1
            print("FAIL  {:<11} {}".format(key, (r.stderr or r.stdout).strip()[:200]))
        else:
            print("ok    {:<11} {} {}".format(key, verb, dest))
    os.makedirs(DATA, exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump({"root": base}, f, indent=1)
    print("root saved in {}".format(CONFIG))
    return 1 if failed else 0


def cmd_status(args):
    base = root()
    print("root  {}".format(base or "(none: pass --root to sync)"))
    for key, (slug, folder) in REPOS.items():
        p = path(key)
        if not p:
            print("--    {:<11} missing".format(key))
            continue
        head = git(["log", "-1", "--format=%h %cs"], cwd=p).stdout.strip()
        print("ok    {:<11} {}  {}".format(key, head, p))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("sync"); sp.add_argument("--root"); sp.set_defaults(fn=cmd_sync)
    sp = sub.add_parser("status"); sp.set_defaults(fn=cmd_status)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
