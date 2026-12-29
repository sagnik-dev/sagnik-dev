#!/usr/bin/env python3
"""Generate self-hosted SVG telemetry cards for sagnik-dev's profile README.

Data scope:
- Repository metrics and language bytes: public, non-fork repositories.
- Contribution metrics: GitHub's public contribution calendar for the last 365 days.
- No personal email or private profile details are requested or rendered.
"""
from __future__ import annotations

import html
import os
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

USERNAME = os.environ.get("GITHUB_USERNAME", "sagnik-dev")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = Path("profile")
API = "https://api.github.com"
LOCAL_TZ = ZoneInfo("Asia/Kolkata")

if not TOKEN:
    raise SystemExit("GITHUB_TOKEN is missing. Run this script inside GitHub Actions.")

SESSION = requests.Session()
SESSION.headers.update({
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "sagnik-dev-profile-telemetry",
})


def get_json(url: str, **kwargs):
    response = SESSION.get(url, timeout=30, **kwargs)
    response.raise_for_status()
    return response.json()


def post_graphql(query: str, variables: dict):
    response = SESSION.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": variables},
        timeout=45,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {payload['errors']}")
    return payload["data"]


def svg_start(width: int, height: int, title: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#071426"/><stop offset="100%" stop-color="#061d1b"/></linearGradient>
  <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#22c55e"/><stop offset="100%" stop-color="#2dd4bf"/></linearGradient>
  <filter id="glow"><feGaussianBlur stdDeviation="3.2" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="15" fill="url(#bg)" stroke="#14532d" stroke-width="1.5"/>
<path d="M18 48 H{width-18}" stroke="#164e3b" opacity=".8"/>
<circle cx="22" cy="23" r="4" fill="#f87171"/><circle cx="36" cy="23" r="4" fill="#fbbf24"/><circle cx="50" cy="23" r="4" fill="#4ade80"/>
<text x="68" y="27" font-family="Consolas,monospace" font-size="11" fill="#86efac" letter-spacing="1.4">{html.escape(title.upper())}</text>
'''


def text(x: int, y: int, value: str, size: int = 12, color: str = "#cbd5e1", weight: str = "normal") -> str:
    return f'<text x="{x}" y="{y}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}">{html.escape(str(value))}</text>\n'


def finish_svg(body: str) -> str:
    return body + "</svg>\n"


def write_svg(name: str, content: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(content, encoding="utf-8")


def collect_repositories():
    repos = []
    page = 1
    while True:
        batch = get_json(
            f"{API}/users/{USERNAME}/repos",
            params={"per_page": 100, "page": page, "type": "owner", "sort": "updated"},
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
        if page > 30:
            break
    own_repos = [r for r in repos if not r.get("fork", False)]
    stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)
    forks = sum(int(r.get("forks_count", 0)) for r in own_repos)
    return own_repos, stars, forks


def collect_languages(repos):
    totals = Counter()
    for repo in repos:
        url = repo.get("languages_url")
        if not url:
            continue
        try:
            language_map = get_json(url)
        except requests.RequestException as exc:
            print(f"Warning: couldn't read languages for {repo.get('full_name')}: {exc}", file=sys.stderr)
            continue
        for language, byte_count in language_map.items():
            totals[language] += int(byte_count)
    return totals


def collect_contributions():
    today = datetime.now(LOCAL_TZ).date()
    start = today - timedelta(days=364)
    query = '''
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    '''
    data = post_graphql(query, {
        "login": USERNAME,
        "from": f"{start.isoformat()}T00:00:00+05:30",
        "to": f"{today.isoformat()}T23:59:59+05:30",
    })
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    counts = {}
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            day_date = date.fromisoformat(day["date"])
            if start <= day_date <= today:
                counts[day_date] = int(day["contributionCount"])
    # Fill missing days so streak math always sees a continuous daily series.
    daily = [(start + timedelta(days=i), counts.get(start + timedelta(days=i), 0)) for i in range(365)]
    total = sum(count for _, count in daily)
    longest = run = 0
    for _, count in daily:
        if count > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    # A current streak may end today or yesterday; otherwise it is zero.
    current = 0
    idx = len(daily) - 1
    if idx >= 0 and daily[idx][1] == 0:
        idx -= 1
    while idx >= 0 and daily[idx][1] > 0:
        current += 1
        idx -= 1
    return total, current, longest, start, today


def card_stats(user, repos, stars, forks):
    width, height = 495, 190
    body = svg_start(width, height, "GitHub // account metrics")
    values = [
        ("PUBLIC REPOSITORIES", len(repos)),
        ("TOTAL STARS", stars),
        ("TOTAL FORKS", forks),
        ("FOLLOWERS", user.get("followers", 0)),
    ]
    positions = [(28, 91), (267, 91), (28, 151), (267, 151)]
    for (label, value), (x, y) in zip(values, positions):
        body += text(x, y - 14, label, 10, "#86a6a0", "600")
        body += text(x, y + 12, f"{int(value):,}", 24, "#f0fdf4", "700")
        body += f'<rect x="{x}" y="{y+21}" width="190" height="3" rx="1.5" fill="#12352d"/><rect x="{x}" y="{y+21}" width="{min(190, max(9, len(str(value))*13))}" height="3" rx="1.5" fill="url(#accent)" filter="url(#glow)"/>\n'
    body += text(28, 181, "PUBLIC REPOSITORY DATA", 8, "#4b8070")
    write_svg("stats.svg", finish_svg(body))


def card_languages(languages):
    width, height = 495, 250
    body = svg_start(width, height, "Repository // language distribution")
    ranked = languages.most_common(6)
    total = sum(languages.values())
    if not ranked or total == 0:
        body += text(28, 105, "No public language data available yet.", 14, "#cbd5e1")
    else:
        colors = ["#4ade80", "#2dd4bf", "#38bdf8", "#a78bfa", "#fbbf24", "#fb7185"]
        x0, y0, bar_w = 28, 78, 310
        for index, (language, amount) in enumerate(ranked):
            y = y0 + index * 27
            pct = amount / total * 100
            color = colors[index % len(colors)]
            body += text(x0, y, language, 11, "#e2e8f0", "600")
            body += text(445, y, f"{pct:.1f}%", 10, color, "600")
            body += f'<rect x="{x0}" y="{y+7}" width="{bar_w}" height="7" rx="3.5" fill="#102c28"/><rect x="{x0}" y="{y+7}" width="{bar_w*pct/100:.1f}" height="7" rx="3.5" fill="{color}"/>\n'
        body += text(28, 238, "BASED ON BYTES IN PUBLIC, NON-FORK REPOSITORIES", 8, "#4b8070")
    write_svg("top-langs.svg", finish_svg(body))


def card_streak(total, current, longest, start, today):
    width, height = 740, 155
    body = svg_start(width, height, "Contribution // activity streak")
    body += text(28, 78, "TOTAL CONTRIBUTIONS · LAST 365 DAYS", 10, "#86a6a0", "600")
    body += text(28, 117, f"{total:,}", 31, "#f0fdf4", "700")
    body += text(280, 78, "CURRENT STREAK", 10, "#86a6a0", "600")
    body += text(280, 117, f"{current} days", 27, "#4ade80", "700")
    body += text(520, 78, "LONGEST STREAK · 365D", 10, "#86a6a0", "600")
    body += text(520, 117, f"{longest} days", 27, "#2dd4bf", "700")
    body += text(28, 143, f"WINDOW: {start.isoformat()} → {today.isoformat()} · TIMEZONE: ASIA/KOLKATA", 8, "#4b8070")
    write_svg("streak.svg", finish_svg(body))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    user = get_json(f"{API}/users/{USERNAME}")
    repos, stars, forks = collect_repositories()
    languages = collect_languages(repos)
    total, current, longest, start, today = collect_contributions()
    card_stats(user, repos, stars, forks)
    card_languages(languages)
    card_streak(total, current, longest, start, today)
    print(f"Generated telemetry for @{USERNAME}: {len(repos)} public repos, {total} contributions in the last 365 days.")


if __name__ == "__main__":
    main()
