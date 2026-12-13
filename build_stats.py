"""Build assets/stats.svg from fetched JSON snapshots.

Run in GitHub Actions after fetch step. Expects in cwd:
  contrib.json (contributionsCollection GraphQL result)
  commits.txt  (commit count this year)
  stars.txt    (total stars)
"""
import json
import subprocess
import datetime
from pathlib import Path

STARS = int(Path("stars.txt").read_text().strip() or 0)
COMMITS = int(Path("commits.txt").read_text().strip() or 0)
c = json.loads(Path("contrib.json").read_text())
PRS = c["totalPullRequestContributions"]
ISSUES = c["totalIssueContributions"]
TOTAL_CONTRIB = c["contributionCalendar"]["totalContributions"]
REPOS_CONTRIB = 0
# repos contributed to: distinct repos in contribution calendar
REPOS_CONTRIB = len(c.get("commitContributionsByRepository") or [])

# streak: compute from calendar (current + longest)
days = sorted(
    (datetime.date.fromisoformat(day["date"]), day["contributionCount"])
    for week in c["contributionCalendar"]["weeks"]
    for day in week["contributionDays"]
)
active = [d for d, n in days if n > 0]
current = 0
if active:
    # count back from today (or last active day)
    today = datetime.date.today()
    start = active[-1] if active[-1] >= today else today
    probe = start
    active_set = set(active)
    while probe in active_set:
        current += 1
        probe -= datetime.timedelta(days=1)
    # if last active day < today, streak broken; count only if gap <= today
    if active[-1] < today - datetime.timedelta(days=1):
        current = 0
longest = run = 0
prev = None
for d in active:
    run = run + 1 if prev and (d - prev).days == 1 else 1
    longest = max(longest, run)
    prev = d

# languages from GitHub language API across own repos
LANGS = json.loads(subprocess.run(
    ["gh", "api", "users/St4rkXc/repos?per_page=100", "--jq",
     '[.[].language] | map(select(. != null))'],
    capture_output=True, text=True).stdout or "[]")

# fallback: reuse cached percentages if API call fails
import collections
counts = collections.Counter(LANGS)
total = sum(counts.values()) or 1
top5 = counts.most_common(5)
PERCENTS = {n: round(v / total * 100, 2) for n, v in top5}
# blend in existing snapshot for repos without primary language? keep simple: top5 by bytes
# Use languages endpoint per repo for accuracy is heavy; use primary-language distribution.

NAME_SHADES = ["#111111", "#333333", "#555555", "#777777", "#999999"]
LABELS = {
    "Stars Earned": STARS, "Commits This Year": COMMITS,
    "Pull Requests": PRS, "Issues": ISSUES, "Repos Contributed": REPOS_CONTRIB,
}
STREAK_LABELS = {
    "Total Contributions": TOTAL_CONTRIB,
    "Current Streak": current, "Longest Streak": longest,
}


def fmt(n):
    return f"{n:,}"


rows = []
y = 330
for i, (name, pct) in enumerate(top5):
    shade = NAME_SHADES[i]
    w = round(pct / 100 * 880)
    rows.append(f'''      <text x="60" y="{y}" font-size="16" font-weight="700" fill="#111111">{name}</text>
      <text x="940" y="{y}" text-anchor="end" font-size="14" fill="#999999">{pct:.0f}%</text>
      <rect x="60" y="{y + 14}" width="880" height="6" rx="3" fill="#f0f0f0"/>
      <rect class="bar b{i + 1}" x="60" y="{y + 14}" width="{max(w, 6)}" height="6" rx="3" fill="{shade}"/>''')
    y += 66

stat_cells = ""
for i, (label, val) in enumerate(LABELS.items()):
    x = 60 + i * 176
    stat_cells += f'''
      <text x="{x}" y="150" font-size="40" font-weight="800" fill="#111111">{fmt(val)}</text>
      <text x="{x}" y="178" font-size="13" fill="#999999">{label}</text>'''

streak_cells = ""
for i, (label, val) in enumerate(STREAK_LABELS.items()):
    x = 60 + i * 340
    streak_cells += f'''
      <text x="{x}" y="760" font-size="40" font-weight="800" fill="#111111">{fmt(val)}</text>
      <text x="{x}" y="788" font-size="13" fill="#999999">{label}</text>'''

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="810" viewBox="0 0 1000 810" role="img" aria-label="GitHub stats for Dhiyo Wikantara">
  <style>
    text {{ font-family: Manrope, 'Helvetica Neue', Helvetica, Arial, sans-serif; }}
    .in {{ opacity: 0; animation: rise .7s ease-out forwards; }}
    .d1 {{ animation-delay: .1s; }} .d2 {{ animation-delay: .3s; }} .d3 {{ animation-delay: .5s; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    .bar {{ transform: scaleX(0); transform-origin: left center; animation: grow 1s cubic-bezier(.2,.7,.2,1) forwards; }}
    .b1 {{ animation-delay: .6s; }} .b2 {{ animation-delay: .7s; }} .b3 {{ animation-delay: .8s; }} .b4 {{ animation-delay: .9s; }} .b5 {{ animation-delay: 1s; }}
    @keyframes grow {{ to {{ transform: scaleX(1); }} }}
  </style>
  <defs><clipPath id="frame"><rect width="1000" height="810" rx="12"/></clipPath></defs>
  <g clip-path="url(#frame)">
    <rect width="1000" height="810" fill="#ffffff"/>
    <g class="in d1">
      <text x="60" y="86" font-size="12" letter-spacing="5" fill="#888888">GITHUB STATS</text>{stat_cells}
    </g>
    <line x1="60" y1="228" x2="940" y2="228" stroke="#ececec" stroke-width="1"/>
    <g class="in d2">
      <text x="60" y="282" font-size="12" letter-spacing="5" fill="#888888">MOST USED LANGUAGES</text>
{chr(10).join(rows)}
    </g>
    <line x1="60" y1="648" x2="940" y2="648" stroke="#ececec" stroke-width="1"/>
    <g class="in d3">
      <text x="60" y="702" font-size="12" letter-spacing="5" fill="#888888">CONTRIBUTION STREAK</text>{streak_cells}
    </g>
  </g>
</svg>
'''
Path("assets").mkdir(exist_ok=True)
Path("assets/stats.svg").write_text(svg)
print("built", len(svg), "bytes")
