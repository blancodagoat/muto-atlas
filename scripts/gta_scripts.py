#!/usr/bin/env python3
"""Search Rockstar's decompiled game scripts and the per-build native headers, offline.

  gta_scripts.py grep  <regex> [--files] [--limit N]   lines in the decompiled scripts
  gta_scripts.py uses  <NATIVE_NAME|0xHASH>            which scripts call a native, how often
  gta_scripts.py build <NATIVE_NAME|0xHASH>            the native's name in each PS4/old-build header

Needs the local clones from `gta_sources.py sync`. Uses ripgrep when it is on PATH.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gta_sources


def need(key):
    p = gta_sources.path(key)
    if not p:
        sys.exit("{} clone missing: run gta_sources.py sync --root DIR".format(key))
    return p


def rg(pattern, root, files_only=False):
    exe = shutil.which("rg")
    if exe:
        args = [exe, "-n", "--no-heading", "-g", "*.c", pattern, root]
        if files_only:
            args = [exe, "-c", "-g", "*.c", pattern, root]
        out = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return out.stdout.splitlines()
    rx = re.compile(pattern)
    lines = []
    for f in glob.glob(os.path.join(root, "**", "*.c"), recursive=True):
        n = 0
        with open(f, encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh, 1):
                if rx.search(line):
                    n += 1
                    if not files_only:
                        lines.append("{}:{}:{}".format(f, i, line.rstrip()))
        if files_only and n:
            lines.append("{}:{}".format(f, n))
    return lines


def resolve_name(query):
    if not query.lower().startswith("0x"):
        return query.upper()
    a8 = gta_sources.path("alloc8or", "natives.json")
    if a8:
        import json
        with open(a8, encoding="utf-8") as f:
            for ns in json.load(f).values():
                n = ns.get(query.upper()) or ns.get("0x" + query[2:].upper())
                if n:
                    return n["name"]
    return query


def cmd_grep(args):
    root = need("decompiled")
    lines = rg(args.regex, root, args.files)
    for line in lines[: args.limit]:
        print(line.replace(root + os.sep, "")[:300])
    if len(lines) > args.limit:
        print("... {} more".format(len(lines) - args.limit))
    return 0 if lines else 1


def cmd_uses(args):
    root = need("decompiled")
    name = resolve_name(args.native).lstrip("_")
    rows = rg(r"\b_?{}\(".format(re.escape(name)), root, files_only=True)
    rows.sort(key=lambda r: -int(r.rsplit(":", 1)[1]))
    for r in rows[: args.limit]:
        f, n = r.rsplit(":", 1)
        print("{:>5}  {}".format(n, f.replace(root + os.sep, "")))
    print("{} scripts call {}".format(len(rows), name))
    return 0 if rows else 1


def cmd_build(args):
    root = need("ps4natives")
    q = args.native.upper()
    hit = False
    for h in sorted(glob.glob(os.path.join(root, "natives_b*.h"))):
        with open(h, encoding="utf-8", errors="replace") as f:
            for line in f:
                if q in line.upper():
                    m = re.search(r"NATIVE_DECL\s+\S+\s+(\w+)\(", line)
                    print("{:<32} {}".format(os.path.basename(h), m.group(1) if m else line.strip()[:120]))
                    hit = True
                    break
    return 0 if hit else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("grep"); sp.add_argument("regex"); sp.add_argument("--files", action="store_true")
    sp.add_argument("--limit", type=int, default=40); sp.set_defaults(fn=cmd_grep)
    sp = sub.add_parser("uses"); sp.add_argument("native"); sp.add_argument("--limit", type=int, default=25)
    sp.set_defaults(fn=cmd_uses)
    sp = sub.add_parser("build"); sp.add_argument("native"); sp.set_defaults(fn=cmd_build)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
