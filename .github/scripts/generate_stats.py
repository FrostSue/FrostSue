#!/usr/bin/env python3
"""Generate the stats, top-languages and featured-project SVG cards (stdlib only).

Every card is written twice, as <name>-dark.svg and <name>-light.svg.

Uses public data only. On any API failure exits non-zero and leaves existing
SVG files untouched.
"""
import json
import os
import sys
import textwrap
import urllib.request
from xml.sax.saxutils import escape

USER = "FrostSue"
PROFILE_REPO = "FrostSue"
OUT_DIR = "assets"
API = "https://api.github.com/graphql"

# Featured project -> card text (None: use the repository description).
FEATURED = {
    "Phone-Tether-Tunnel": "Shares your phone's VLESS tunnel with a Windows PC over USB or Hotspot, "
                           "routing all desktop traffic including Discord voice (UDP).",
    "Winter-Desk": "Ambient winter desktop companion for Windows featuring window-aware snowfall "
                   "simulation, physics, and interactive decorations.",
    "LinguaDash": "Fast-paced English vocabulary challenge game built with Flutter and Dart.",
    "Free-UAV-Forecast": "Pre-flight drone weather inspection tool with wind interpolation and storm alerts.",
}

# Same sakura palette as https://frostsue.github.io
THEMES = {
    "dark": {
        "bg": "#19101f", "bg2": "#2b1834", "border": "#f472b6", "title": "#ffffff",
        "text": "#fce7f3", "muted": "#e9a8c9", "accent": "#fb7185", "track": "#4a2a55",
    },
    "light": {
        "bg": "#fff7fa", "bg2": "#fdeaf2", "border": "#db2777", "title": "#4a1d3a",
        "text": "#5b2a47", "muted": "#8a4a6c", "accent": "#e11d48", "track": "#f3c9db",
    },
}
W = 370  # shared card width: two cards plus the gap fit a 750px wide README
FONT = "-apple-system, 'Segoe UI', 'Noto Sans', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', Menlo, monospace"
FALLBACK_COLOR = "#8a8fa8"
PETAL = "M0-2C-7-7-6-15-2-17L0-15L2-17C6-15 7-7 0-2Z"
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
        description
        primaryLanguage { name color }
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
    langs, projects = {}, {}
    after = None
    while True:
        repos = gql(token, QUERY_REPOS, {"login": USER, "after": after})["repositories"]
        for r in repos["nodes"]:
            stats["repos"] += 1
            stats["stars"] += r["stargazerCount"]
            if r["name"] in FEATURED:
                projects[r["name"]] = r
            if r["isArchived"] or r["name"].lower() == PROFILE_REPO.lower():
                continue
            for e in r["languages"]["edges"]:
                n = e["node"]
                cur = langs.setdefault(n["name"], {"size": 0, "color": lang_color(n)})
                cur["size"] += e["size"]
        if not repos["pageInfo"]["hasNextPage"]:
            break
        after = repos["pageInfo"]["endCursor"]
    missing = [name for name in FEATURED if name not in projects]
    if missing:
        raise RuntimeError(f"featured repositories not found: {', '.join(missing)}")
    return stats, langs, projects


def lang_color(lang):
    return LANG_COLORS.get(lang["name"]) or lang["color"] or FALLBACK_COLOR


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


def text(x, y, content, size, fill, weight=400, family=FONT, anchor="start"):
    return (
        f'<text x="{x:g}" y="{y:g}" font-family="{family}" font-size="{size:g}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}">{escape(content)}</text>'
    )


def icon(key, x, y, size, fill):
    return (
        f'<svg x="{x:g}" y="{y:g}" width="{size}" height="{size}" viewBox="0 0 16 16">'
        f'<path fill="{fill}" d="{ICONS[key]}"/></svg>'
    )


def card(t, height, label, heading, body):
    """Common frame: gradient panel, faint blossom in the corner, '> heading'."""
    petals = "".join(f'<path d="{PETAL}" transform="rotate({i * 72})"/>' for i in range(5))
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-labelledby="t">',
        f'<title id="t">{escape(label)}</title>',
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{t["bg"]}"/><stop offset="1" stop-color="{t["bg2"]}"/></linearGradient>'
        f'<clipPath id="card"><rect width="{W}" height="{height}" rx="10"/></clipPath></defs>',
        f'<rect width="{W}" height="{height}" rx="10" fill="url(#bg)"/>',
        f'<g clip-path="url(#card)"><g transform="translate({W - 22} 20) rotate(14) scale(3.1)" '
        f'fill="{t["border"]}" opacity=".13">{petals}</g></g>',
        f'<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="9.5" fill="none" stroke="{t["border"]}" stroke-opacity=".32"/>',
        text(22, 36, ">", 16, t["accent"], 700, MONO),
        text(40, 36, heading, 16, t["title"], 700, MONO),
        *body,
        "</svg>",
    ]) + "\n"


def stats_svg(s, t):
    cells = [
        ("stars", "Total stars", s["stars"]),
        ("commits", "Commits (last year)", s["commits"]),
        ("repos", "Public repos", s["repos"]),
        ("prs", "Pull requests", s["prs"]),
        ("issues", "Issues", s["issues"]),
        ("followers", "Followers", s["followers"]),
    ]
    columns = (22, 134, 268)
    body = []
    for i, (key, label, val) in enumerate(cells):
        x, y = columns[i % 3], 82 + (i // 3) * 58
        body.append(icon(key, x, y - 15, 16, t["accent"]))
        body.append(text(x + 24, y, fmt(val), 22, t["title"], 700))
        body.append(text(x, y + 20, label, 12, t["muted"]))
    return card(t, 180, f"{USER} GitHub stats", "GitHub Stats", body)


def langs_svg(langs, t):
    top = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:6]
    total = sum(v["size"] for _, v in top) or 1
    bx, bw = 22, W - 44
    body = [
        f'<clipPath id="bar"><rect x="{bx}" y="58" width="{bw}" height="10" rx="5"/></clipPath>',
        f'<g clip-path="url(#bar)"><rect x="{bx}" y="58" width="{bw}" height="10" fill="{t["track"]}"/>',
    ]
    x = float(bx)
    for _, v in top:
        seg = bw * v["size"] / total
        body.append(f'<rect x="{x:.2f}" y="58" width="{max(seg - 1.5, 0.5):.2f}" height="10" fill="{escape(v["color"])}"/>')
        x += seg
    body.append("</g>")
    for i, (name, v) in enumerate(top):
        cx, cy = bx + (i % 2) * 172, 98 + (i // 2) * 27
        body.append(f'<circle cx="{cx + 5}" cy="{cy - 4.5}" r="5" fill="{escape(v["color"])}" stroke="{t["muted"]}" stroke-opacity=".5"/>')
        body.append(text(cx + 18, cy, name, 13, t["text"], 600))
        body.append(text(cx + 154, cy, f"{100 * v['size'] / total:.1f}%", 13, t["muted"], anchor="end"))
    return card(t, 180, "Top languages", "Top Languages", body)


def project_svg(repo, t):
    lines = textwrap.wrap(
        " ".join((FEATURED[repo["name"]] or repo["description"] or "").split()),
        width=48, max_lines=3, placeholder="…",
    )
    body = [text(22, 64 + i * 20, line, 13.5, t["text"]) for i, line in enumerate(lines)]
    x, lang = 22, repo["primaryLanguage"]
    if lang:
        body.append(f'<circle cx="27" cy="134.5" r="5" fill="{escape(lang_color(lang))}" stroke="{t["muted"]}" stroke-opacity=".5"/>')
        body.append(text(39, 139, lang["name"], 12.5, t["muted"], 600))
        x = 140
    body.append(icon("stars", x, 127.5, 14, t["accent"]))
    body.append(text(x + 20, 139, fmt(repo["stargazerCount"]), 12.5, t["muted"], 600))
    return card(t, 156, repo["name"], repo["name"], body)


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 1
    try:
        stats, langs, projects = fetch(token)
        if not langs:
            raise RuntimeError("no language data")
        files = {}
        for mode, theme in THEMES.items():
            files[f"github-stats-{mode}.svg"] = stats_svg(stats, theme)
            files[f"top-langs-{mode}.svg"] = langs_svg(langs, theme)
            for name, repo in projects.items():
                files[f"project-{name.lower()}-{mode}.svg"] = project_svg(repo, theme)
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
