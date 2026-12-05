import os
import re
from datetime import datetime, timezone
import requests

TOKEN = os.environ.get("METRICS_TOKEN")
if not TOKEN:
    raise ValueError("METRICS_TOKEN environment variable not set.")

HEADERS = {"Authorization": f"Bearer {TOKEN}"}
USERNAME = "Goblin-24"


def fetch_stats():
    query = """
    {
      user(login: "%s") {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes { stargazers { totalCount } }
        }
        pullRequests(states: MERGED) { totalCount }
      }
    }
    """ % USERNAME

    gql = requests.post(
        "https://api.github.com/graphql",
        json={"query": query},
        headers=HEADERS,
        timeout=30,
    ).json()
    user_data = gql.get("data", {}).get("user", {})

    repos = user_data.get("repositories", {}).get("totalCount", 0)
    stars = sum(
        node["stargazers"]["totalCount"]
        for node in user_data.get("repositories", {}).get("nodes", [])
    )
    prs = user_data.get("pullRequests", {}).get("totalCount", 0)

    commit_resp = requests.get(
        f"https://api.github.com/search/commits?q=author:{USERNAME}",
        headers={**HEADERS, "Accept": "application/vnd.github.cloak-preview"},
        timeout=30,
    ).json()
    commits = commit_resp.get("total_count", 0)

    return {"commits": commits, "prs": prs, "repos": repos, "stars": stars}


def update_svg(stats):
    filepath = "assets/id-dashboard.svg"
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    for key, val in stats.items():
        content = re.sub(
            rf'(<text[^>]*id="stat-{key}"[^>]*>)\d+(</text>)',
            rf"\g<1>{val}\g<2>",
            content,
        )

    today = datetime.now(timezone.utc).strftime("%B %d, %Y")
    content = re.sub(
        r'(<text[^>]*id="stat-updated"[^>]*>)[^<]+(</text>)',
        rf"\g<1>Last verified: {today}\g<2>",
        content,
    )

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Updated stats ({today}): {stats}")


if __name__ == "__main__":
    update_svg(fetch_stats())
