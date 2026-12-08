"""GitHub in numbers: the two stats cards on my profile.

Drawn from the same public contributions calendar as the night city, so every number on the
profile agrees, plus the GitHub API for commits, pull requests, repos and languages.
Runs every morning in .github/workflows/stats.yml. A token in GITHUB_TOKEN is optional (it
only raises the API rate limit).

usage: python scripts/stats.py [user] [out_dir]
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

USER = sys.argv[1] if len(sys.argv) > 1 else "AlonaNezhenska"
OUT = sys.argv[2] if len(sys.argv) > 2 else "assets"
BG, LINE, INK, MUTED = "#0b0a10", "#24212d", "#f4f1ea", "#8a8597"
LIME, PINK, CYAN, VIOLET, AMBER = "#b6ff3b", "#ff4fa3", "#3fd8ff", "#a98bff", "#ffb03a"
FONT = "font-family=\"'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif\""


def get(url, accept="application/vnd.github+json"):
    h = {"User-Agent": "profile-stats", "Accept": accept}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30).read().decode("utf-8")


def api(path):
    return json.loads(get("https://api.github.com" + path))


# ---------- the contributions calendar (same parsing as city.py) ----------
page = get(f"https://github.com/users/{USER}/contributions", accept="text/html")
cells = {m.group(2): m.group(1)
         for m in re.finditer(r'<td[^>]*data-date="([\d-]+)"[^>]*id="(contribution-day-component-[\d-]+)"', page)}
counts = {}
for m in re.finditer(r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)</tool-tip>', page):
    t = m.group(2)
    counts[m.group(1)] = 0 if t.startswith("No contributions") else int(re.match(r"([\d,]+)", t).group(1).replace(",", ""))
days = sorted((dt.date.fromisoformat(d), counts.get(cid, 0)) for cid, d in cells.items())
if len(days) < 300:
    sys.exit(f"only found {len(days)} days, not overwriting the cards")

total = sum(n for _, n in days)
active = sum(1 for _, n in days if n)
# longest streak, with its dates
best = run = 0
best_end = run_start = best_start = None
for d, n in days:
    if n:
        run_start = d if run == 0 else run_start
        run += 1
        if run > best:
            best, best_start, best_end = run, run_start, d
    else:
        run = 0
# current streak: today still counts as "not broken yet" if it's early and nothing is in
i = len(days) - 1
if days[i][1] == 0:
    i -= 1
cur, cur_end = 0, days[i][0]
while i >= 0 and days[i][1]:
    cur += 1
    i -= 1
cur_start = days[i + 1][0] if cur else None

# ---------- the API ----------
user = api(f"/users/{USER}")
repos = [r for r in api(f"/users/{USER}/repos?per_page=100&type=owner") if not r["fork"]]
langs = {}
for r in repos:
    try:
        for k, v in api(f"/repos/{USER}/{r['name']}/languages").items():
            langs[k] = langs.get(k, 0) + v
    except Exception:
        pass
for k in ("HTML", "CSS", "Jupyter Notebook", "Batchfile", "Shell", "Dockerfile"):   # markup and glue, not languages I write in
    langs.pop(k, None)
top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
lang_total = sum(v for _, v in top) or 1


def search(q):
    try:
        return api(f"/search/issues?q={q}&per_page=1")["total_count"]
    except Exception:
        return None


prs = search(f"author:{USER}+type:pr")
issues = search(f"author:{USER}+type:issue")
try:
    commits = json.loads(get(f"https://api.github.com/search/commits?q=author:{USER}&per_page=1"))["total_count"]
except Exception:
    commits = None

fmt = lambda n: "–" if n is None else f"{n:,}"
short = lambda d: f"{d.day} {d.strftime('%b')}"
today = dt.date.today()
updated = f"updated {today.day} {today.strftime('%b %Y')}"
LC = [LIME, PINK, CYAN, VIOLET, AMBER]

# ---------- card 1: Alona's GitHub ----------
W1, H1 = 360, 190
rows = [("Contributions, last year", total, LIME), ("Commits", commits, PINK), ("Pull requests", prs, CYAN),
        ("Issues", issues, VIOLET), ("Public repos", user.get("public_repos"), AMBER)]
s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W1}" height="{H1}" viewBox="0 0 {W1} {H1}" {FONT} role="img" '
     f'aria-label="{USER} on GitHub: {total} contributions in the last year, {fmt(commits)} commits, {fmt(prs)} pull requests, {user.get("public_repos")} public repos">',
     f'<rect x=".5" y=".5" width="{W1-1}" height="{H1-1}" rx="14" fill="{BG}" stroke="{LINE}"/>',
     f'<text x="22" y="34" font-size="17" font-weight="700" fill="{LIME}">Alona\'s GitHub</text>']
for k, (label, val, col) in enumerate(rows):
    y = 60 + k * 21
    s.append(f'<circle cx="27" cy="{y-4}" r="4" fill="{col}"/><text x="40" y="{y}" font-size="13" fill="{INK}">{label}</text>'
             f'<text x="{W1-22}" y="{y}" font-size="13" font-weight="700" fill="{INK}" text-anchor="end">{fmt(val)}</text>')
# languages bar
x, y = 22, 168
for k, (name, v) in enumerate(top):
    w = (W1 - 44) * v / lang_total
    s.append(f'<rect x="{x:.1f}" y="{y-10}" width="{max(w-2,1):.1f}" height="6" rx="3" fill="{LC[k]}"><title>{name} {100*v/lang_total:.0f}%</title></rect>')
    x += w
legend = " · ".join(f"{n} {100*v/lang_total:.0f}%" for n, v in top[:4])
s.append(f'<text x="22" y="{y+10}" font-size="10.5" fill="{MUTED}">{legend}</text>')
s.append("</svg>")
open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8").write("\n".join(s))

# ---------- card 2: streak ----------
W2, H2 = 470, 190
c1, c2, c3 = 80, W2 / 2, W2 - 80
first = days[0][0]
s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W2}" height="{H2}" viewBox="0 0 {W2} {H2}" {FONT} role="img" '
     f'aria-label="{total} contributions in the last year, current streak {cur} days, longest streak {best} days">',
     f'<rect x=".5" y=".5" width="{W2-1}" height="{H2-1}" rx="14" fill="{BG}" stroke="{LINE}"/>',
     f'<line x1="{W2/3:.0f}" y1="28" x2="{W2/3:.0f}" y2="150" stroke="{LINE}"/><line x1="{2*W2/3:.0f}" y1="28" x2="{2*W2/3:.0f}" y2="150" stroke="{LINE}"/>',
     # total
     f'<text x="{c1}" y="78" font-size="28" font-weight="700" fill="{INK}" text-anchor="middle">{total:,}</text>',
     f'<text x="{c1}" y="106" font-size="13" fill="{CYAN}" text-anchor="middle">Contributions</text>',
     f'<text x="{c1}" y="128" font-size="11" fill="{MUTED}" text-anchor="middle">{short(first)} {first.year} – today</text>',
     # current streak ring + flame
     f'<circle cx="{c2}" cy="68" r="38" fill="none" stroke="{PINK}" stroke-width="5"/>',
     f'<rect x="{c2-11}" y="22" width="22" height="16" fill="{BG}"/>',
     f'<path d="M{c2} 21c5 6 8 9 8 14a8 8 0 0 1-16 0c0-3 2-5 4-7 0 3 1 5 3 5 1-4 0-8 1-12z" fill="{AMBER}"/>',
     f'<text x="{c2}" y="79" font-size="28" font-weight="700" fill="{INK}" text-anchor="middle">{cur}</text>',
     f'<text x="{c2}" y="128" font-size="14" font-weight="700" fill="{LIME}" text-anchor="middle">Current streak</text>',
     f'<text x="{c2}" y="148" font-size="11" fill="{MUTED}" text-anchor="middle">{f"{short(cur_start)} – {short(cur_end)}" if cur else "starts with the next commit"}</text>',
     # longest
     f'<text x="{c3}" y="78" font-size="28" font-weight="700" fill="{INK}" text-anchor="middle">{best}</text>',
     f'<text x="{c3}" y="106" font-size="13" fill="{CYAN}" text-anchor="middle">Longest streak</text>',
     f'<text x="{c3}" y="128" font-size="11" fill="{MUTED}" text-anchor="middle">{f"{short(best_start)} – {short(best_end)}" if best else "–"}</text>',
     f'<text x="{W2-16}" y="{H2-12}" font-size="10" fill="{MUTED}" text-anchor="end">{active} active days · {updated}</text>',
     "</svg>"]
open(os.path.join(OUT, "streak.svg"), "w", encoding="utf-8").write("\n".join(s))
print(f"stats: {total} contributions, streak {cur} (best {best}), commits {commits}, PRs {prs}, issues {issues}, "
      f"repos {user.get('public_repos')}, languages {top}")
