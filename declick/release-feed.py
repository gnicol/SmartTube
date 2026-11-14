#!/usr/bin/env python3
"""Builds smarttube_declick.json, the update feed SmartTube ✦ checks.

SmartTube's updater shows the changelog of every feed entry newer than the installed version. So besides this build,
the feed keeps the fork's recent builds (a TV that skipped some sees all their notes) and upstream's stable releases
with their own notes, numbered upstream code x 10000: just below every fork build on that base, so a TV sees
upstream's notes exactly when its base moves to that version.

Usage: release-feed.py --base URL --name 32.74-declick.41 --code 24640041 --upstream-name 32.74
                       [--prev prev.json] [--prev-sha SHA] [--upstream upstream.json]
"""
import argparse
import json
import subprocess
import sys

KEEP_FORK = 10
KEEP_UPSTREAM = 10
MAX_LINES = 12


def load(path):
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def fork_lines(prev_sha, upstream_name, prev_upstream_name):
    """This build's notes: the fork's commits since the last release, and the upstream version if it changed."""
    lines = []
    if prev_upstream_name and prev_upstream_name != upstream_name:
        lines.append(f"Now built on SmartTube {upstream_name}")
    is_ancestor = bool(prev_sha) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", prev_sha, "HEAD"], capture_output=True).returncode == 0
    if is_ancestor:
        subjects = [s for s in git("log", "--no-merges", "--pretty=%s", f"{prev_sha}..HEAD").splitlines() if s]
        lines += ["✦ " + s for s in subjects[:MAX_LINES]]
    elif not lines:
        # First release, or history rewritten without an upstream change: fall back to the latest commit.
        lines.append("✦ " + git("log", "-1", "--pretty=%s"))
    return lines or ["Rebuilt with no changes"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--code", required=True, type=int)
    ap.add_argument("--upstream-name", required=True)
    ap.add_argument("--prev")
    ap.add_argument("--prev-sha", default="")
    ap.add_argument("--upstream")
    a = ap.parse_args()

    prev, upstream = load(a.prev), load(a.upstream)
    upstream_code = a.code // 10000

    def versions(feed, test):
        out = [(k, v) for k, v in feed.items()
               if k != "package" and isinstance(v, dict) and isinstance(v.get("versionCode"), int) and test(k)]
        return sorted(out, key=lambda kv: kv[1]["versionCode"], reverse=True)

    prev_fork = versions(prev, lambda k: "-declick." in k)
    prev_upstream_name = prev_fork[0][0].split("-declick.")[0] if prev_fork else ""

    feed = {"package": {
        "downloadUrlList": [a.base + "/smarttube_declick_armeabi-v7a.apk"],
        "downloadUrlList_armeabi-v7a": [a.base + "/smarttube_declick_armeabi-v7a.apk"],
        "downloadUrlList_arm64-v8a": [a.base + "/smarttube_declick_arm64-v8a.apk"],
        "downloadUrlList_x86": [a.base + "/smarttube_declick_x86.apk"],
    }}
    feed[a.name] = {"versionCode": a.code, "changelog": fork_lines(a.prev_sha, a.upstream_name, prev_upstream_name)}

    for name, entry in prev_fork:
        if len([k for k in feed if "-declick." in k]) >= KEEP_FORK:
            break
        if name != a.name and entry["versionCode"] < a.code:
            feed[name] = {k: v for k, v in entry.items() if k == "versionCode" or k.startswith("changelog")}

    kept = 0
    for name, entry in versions(upstream, lambda k: True):
        # Codes are keys in the updater's map, so never let an upstream entry land on this build's own code.
        if entry["versionCode"] > upstream_code or entry["versionCode"] * 10000 >= a.code or kept >= KEEP_UPSTREAM:
            continue
        feed[name] = {k: v for k, v in entry.items() if k.startswith("changelog")}
        feed[name]["versionCode"] = entry["versionCode"] * 10000
        kept += 1

    json.dump(feed, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
