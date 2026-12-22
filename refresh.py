"""Refresh the public activity graphic and the latest pull requests."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from urllib.request import Request, urlopen

QUERY = """
query {
  user(login:"shahkavya23") {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { weekday contributionLevel } }
      }
    }
  }
  recent: search(type:ISSUE,first:5,query:"author:shahkavya23 is:pr is:public sort:created-desc") {
    issueCount
    nodes { ... on PullRequest { title url merged state } }
  }
  merged: search(type:ISSUE,first:1,query:"author:shahkavya23 is:pr is:public is:merged") { issueCount }
  active: search(type:ISSUE,first:1,query:"author:shahkavya23 is:pr is:public is:open") { issueCount }
}
"""


def fetch():
    request = Request("https://api.github.com/graphql",
                      data=json.dumps({"query": QUERY}).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError([e["message"] for e in result["errors"]])
    data = result["data"]
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    cells = [(x, day["weekday"], levels.index(day["contributionLevel"]))
             for x, week in enumerate(calendar["weeks"]) for day in week["contributionDays"]]
    counts = [calendar["totalContributions"]] + [data[k]["issueCount"] for k in ("recent", "merged", "active")]
    return cells, counts, data["recent"]["nodes"]


def draw(cells, counts, stamp):
    palette = ["#21313b", "#155952", "#239982", "#64d9ad", "#ffad6e"]
    pieces = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="271" viewBox="0 0 1000 271">',
              '<style>text{font-family:Arial,sans-serif;fill:#bed0db}.bg{fill:#101920}.lvl0{fill:#21313b}'
              '@media(prefers-color-scheme:light){.bg{fill:#f1f7f6}text{fill:#253743}.lvl0{fill:#d7e3e5}}'
              '@media(prefers-reduced-motion:reduce){.trail{display:none}}</style>',
              '<rect class="bg" width="1000" height="271" rx="16"/>']
    for i, (label, value, color) in enumerate(zip(
            ["Contributions · 1 yr", "Public PRs", "Merged PRs", "Open PRs"], counts,
            ["#37b99b", "#619bde", "#ae88ed", "#ed9154"])):
        x = 27 + i * 252
        pieces.append(f'<text x="{x}" y="47" style="fill:{color}" font-size="39" font-weight="bold">{value}</text>'
                      f'<text x="{x}" y="74" font-size="20">{label}</text>')
    points = []
    step = 946 / (max(x for x, y, level in cells) + 1)
    for col, row, level in sorted(cells):
        x, y = round(27 + step * col), 94 + 18 * row
        pieces.append(f'<rect class="lvl{level}" x="{x}" y="{y}" rx="3" width="14" height="14" fill="{palette[level]}"/>')
        if level:
            points.append(f'{x+7},{y+7}')
    if points:
        route = "M27,155 L" + " ".join(points) + " L975,155"
        for j in range(7):
            pieces.append(f'<circle class="trail" cx="0" cy="0" r="{7-j*.6}" fill="#ffab65" opacity="{1-j*.11}">'
                          f'<animateMotion dur="27s" begin="{-1+j*.053}s" repeatCount="indefinite" path="{route}"/></circle>')
    pieces.append(f'<text x="27" y="250" font-size="17">GitHub activity   /   {stamp}</text>'
                  '<text x="971" y="250" text-anchor="end" font-size="17">View public pull requests ↗</text></svg>')
    return "\n".join(pieces)


def update(cells, counts, prs, stamp):
    lines = []
    for pr in prs:
        match = re.fullmatch(r"https://github.com/([\w.-]+/[\w.-]+)/pull/(\d+)", pr["url"])
        if not match:
            continue
        title = re.sub(r"[^\w ,:.()/+-]", "", pr["title"])[:90].strip()
        status = "Merged" if pr["merged"] else pr["state"].title()
        lines.append(f'- **{status}** · [{match[1]}#{match[2]}]({pr["url"]}) · {title}')
    readme = Path("README.md")
    before, rest = readme.read_text().split("<!-- recent -->")
    _, after = rest.split("<!-- endrecent -->")
    readme.write_text(before + "<!-- recent -->\n\n" + "\n".join(lines) + "\n\n<!-- endrecent -->" + after)
    Path("assets/activity.svg").write_text(draw(cells, counts, stamp))


if __name__ == "__main__":
    update(*fetch(), datetime.now(timezone.utc).strftime("%d %b %Y"))
