#!/usr/bin/env python3
"""Refresh the "Currently Working On" section of README.md (stdlib only)."""
import datetime
import json
import os
import re
import sys
import urllib.request

USER = "FrostSue"
PROFILE_REPO = "FrostSue"
README = "README.md"
START = "<!-- WORKING-ON:START -->"
END = "<!-- WORKING-ON:END -->"
LIMIT = 3
URL = f"https://api.github.com/users/{USER}/repos?type=owner&sort=pushed&per_page=100"


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def clean(text):
    text = re.sub(r"\s+", " ", text or "").strip()
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("--", "&#45;&#45;")
    for ch in "\\`*_[]|~":
        text = text.replace(ch, "\\" + ch)
    return text


def fetch():
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "working-on-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:  # avoids the shared-runner limit on anonymous requests
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(URL, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        fail(f"GitHub API request failed ({type(exc).__name__})")
    if not isinstance(data, list):
        fail("unexpected API response")
    return data


def main():
    repos = [
        r
        for r in fetch()
        if not r.get("private")
        and not r.get("fork")
        and not r.get("archived")
        and r.get("name", "").lower() != PROFILE_REPO.lower()
        and r.get("html_url")
    ]
    repos.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    repos = repos[:LIMIT]
    if not repos:
        fail("no eligible repositories returned")

    lines = []
    for r in repos:
        line = f"- [**{clean(r['name'])}**]({r['html_url']})"
        desc = clean(r.get("description"))
        if desc:
            line += f" &mdash; {desc}"
        lines.append(line)

    with open(README, "r", encoding="utf-8", newline="") as f:
        content = f.read()
    nl = "\r\n" if "\r\n" in content else "\n"

    if content.count(START) != 1 or content.count(END) != 1:
        fail("markers missing or duplicated in README")
    s = content.index(START)
    e = content.index(END)
    if e < s:
        fail("markers out of order in README")

    today = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=3))
    ).strftime("%Y-%m-%d")  # Europe/Istanbul (fixed UTC+3)
    lines.append("")
    lines.append(f"<sub>Last updated: {today}</sub>")

    block = START + nl + nl.join(lines) + nl + END
    new = content[:s] + block + content[e + len(END):]
    if new != content:
        with open(README, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("README updated")
    else:
        print("README unchanged")


if __name__ == "__main__":
    main()
