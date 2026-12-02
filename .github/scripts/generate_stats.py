#!/usr/bin/env python3
"""Generate GitHub stats + top-languages SVG cards for the profile (stdlib only).

Uses public data only. On any API failure exits non-zero and leaves existing
SVG files untouched.
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = "FrostSue"
PROFILE_REPO = "FrostSue"
OUT_DIR = "assets"
API = "https://api.github.com/graphql"

BG, TITLE, ICON, TEXT = "#16161e", "#7aa2f7", "#bb9af7", "#c0caf5"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
FALLBACK_COLOR = "#8a8fa8"
LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "HTML": "#e34c26", "CSS": "#563d7c", "Java": "#b07219", "C": "#555555",
    "C++": "#f34b7d", "C#": "#178600", "Go": "#00ADD8", "Rust": "#dea584",
    "Shell": "#89e051", "PowerShell": "#012456", "Kotlin": "#A97BFF",
    "Swift": "#F05138", "PHP": "#4F5D95", "Ruby": "#701516", "Dart": "#00B4AB",
    "Lua": "#000080", "Jupyter Notebook": "#DA5B0B", "Batchfile": "#C1F12E",
    "Dockerfile": "#384d54", "Vue": "#41b883", "SCSS": "#c6538c",
}

QUERY_USER = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
    }
  }
}
"""

QUERY_REPOS = """
query($login: String!, $after: String) {
  user(login: $login) {
    repositories(first: 50, after: $after, ownerAffiliations: OWNER,
                 privacy: PUBLIC, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        isArchived
        stargazerCount
        languages(first: 25, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def gql(token, query, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USER}-profile-stats",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    if data.get("errors") or not data.get("data") or not data["data"].get("user"):
        raise RuntimeError(f"GraphQL error: {data.get('errors')}")
    return data["data"]["user"]


def fetch(token):
    u = gql(token, QUERY_USER, {"login": USER})
    cc = u["contributionsCollection"]
    stats = {
        "followers": u["followers"]["totalCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "stars": 0,
        "repos": 0,
    }
    langs = {}
    after = None
    while True:
        repos = gql(token, QUERY_REPOS, {"login": USER, "after": after})["repositories"]
        for r in repos["nodes"]:
            stats["repos"] += 1
            stats["stars"] += r["stargazerCount"]
            if r["isArchived"] or r["name"].lower() == PROFILE_REPO.lower():
                continue
            for e in r["languages"]["edges"]:
                n = e["node"]
                cur = langs.setdefault(
                    n["name"],
                    {"size": 0, "color": LANG_COLORS.get(n["name"]) or n["color"] or FALLBACK_COLOR},
                )
                cur["size"] += e["size"]
        if not repos["pageInfo"]["hasNextPage"]:
            break
        after = repos["pageInfo"]["endCursor"]
    return stats, langs


def fmt(n):
    return f"{n:,}"


ICONS = {
    "stars": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z",
    "commits": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "prs": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354Z",
    "issues": "M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z",
    "repos": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
    "followers": "M2 5.5a3.5 3.5 0 1 1 5.898 2.549 5.508 5.508 0 0 1 3.034 4.084.75.75 0 1 1-1.482.235 4 4 0 0 0-7.9 0 .75.75 0 0 1-1.482-.236A5.507 5.507 0 0 1 3.102 8.05 3.493 3.493 0 0 1 2 5.5ZM11 4a3.001 3.001 0 0 1 2.22 5.018 5.01 5.01 0 0 1 2.56 3.012.749.749 0 0 1-.885.954.752.752 0 0 1-.549-.514 3.507 3.507 0 0 0-2.522-2.372.75.75 0 0 1-.574-.73v-.352a.75.75 0 0 1 .416-.672A1.5 1.5 0 0 0 11 5.5.75.75 0 0 1 11 4Zm-5.5-.5a2 2 0 1 0-.001 3.999A2 2 0 0 0 5.5 3.5Z",
}


def stats_svg(s):
    rows = [
        ("stars", "Total Stars", s["stars"]),
        ("commits", "Commits (last year)", s["commits"]),
        ("prs", "Pull Requests", s["prs"]),
        ("issues", "Issues", s["issues"]),
        ("repos", "Public Repos", s["repos"]),
        ("followers", "Followers", s["followers"]),
    ]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="467" height="195" viewBox="0 0 467 195" role="img" aria-labelledby="t">',
        f'<title id="t">{escape(USER)} GitHub Stats</title>',
        f'<rect width="467" height="195" rx="4.5" fill="{BG}"/>',
        f'<text x="25" y="35" font-family="{FONT}" font-size="18" font-weight="600" fill="{TITLE}">{escape(USER)}\'s GitHub Stats</text>',
    ]
    for i, (key, label, val) in enumerate(rows):
        y = 65 + i * 25
        out.append(
            f'<g transform="translate(25 {y})"><svg width="16" height="16" viewBox="0 0 16 16" y="-12">'
            f'<path fill="{ICON}" d="{ICONS[key]}"/></svg>'
            f'<text x="25" y="0" font-family="{FONT}" font-size="14" font-weight="600" fill="{TEXT}">{escape(label)}:</text>'
            f'<text x="215" y="0" font-family="{FONT}" font-size="14" font-weight="700" fill="{TEXT}">{escape(fmt(val))}</text></g>'
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def langs_svg(langs):
    top = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:6]
    total = sum(v["size"] for _, v in top) or 1
    w, h, bx, bw = 300, 165, 25, 250
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t">',
        '<title id="t">Top Languages</title>',
        f'<rect width="{w}" height="{h}" rx="4.5" fill="{BG}"/>',
        f'<text x="25" y="35" font-family="{FONT}" font-size="18" font-weight="600" fill="{TITLE}">Top Languages</text>',
        f'<clipPath id="bar"><rect x="{bx}" y="55" width="{bw}" height="8" rx="4"/></clipPath>',
        '<g clip-path="url(#bar)">',
    ]
    x = float(bx)
    for _, v in top:
        seg = bw * v["size"] / total
        out.append(f'<rect x="{x:.2f}" y="55" width="{seg:.2f}" height="8" fill="{escape(v["color"])}"/>')
        x += seg
    out.append("</g>")
    for i, (name, v) in enumerate(top):
        col, row = i % 2, i // 2
        cx, cy = bx + col * 125, 88 + row * 24
        pct = 100 * v["size"] / total
        out.append(
            f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{escape(v["color"])}"/>'
            f'<text x="{cx + 15}" y="{cy}" font-family="{FONT}" font-size="12" fill="{TEXT}">{escape(name)} {pct:.1f}%</text>'
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 1
    try:
        stats, langs = fetch(token)
        if not langs:
            raise RuntimeError("no language data")
        files = {
            "github-stats.svg": stats_svg(stats),
            "top-langs.svg": langs_svg(langs),
        }
    except Exception as exc:  # leave existing SVGs untouched
        print(f"Failed to generate stats: {exc}", file=sys.stderr)
        return 1
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, content in files.items():
        with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
    print("stats:", stats)
    top = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:6]
    print("langs:", [(n, v["size"]) for n, v in top])
    return 0


if __name__ == "__main__":
    sys.exit(main())
