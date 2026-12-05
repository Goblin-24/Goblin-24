import os
import re
from datetime import datetime, timezone
import requests

TOKEN = os.environ.get("METRICS_TOKEN", "").strip()
if not TOKEN:
    raise ValueError("METRICS_TOKEN environment variable not set.")

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
}
USERNAME = "Goblin-24"


def fetch_stats():
    # 1. Fetch all public repos (including forks) and merged PRs via GraphQL
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazers {
              totalCount
            }
          }
        }
        pullRequests(states: MERGED) {
          totalCount
        }
      }
    }
    """

    resp = requests.post(
        "https://github.com",
        json={"query": query, "variables": {"login": USERNAME}},
        headers=HEADERS,
        timeout=30,
    )
    gql = resp.json()

    if "errors" in gql or not gql.get("data") or not gql["data"].get("user"):
        raise RuntimeError(f"GitHub API error ({resp.status_code}): {gql}")

    user_data = gql["data"]["user"]

    repos = user_data["repositories"]["totalCount"]
    stars = sum(
        node["stargazers"]["totalCount"]
        for node in user_data["repositories"]["nodes"]
    )
    prs = user_data["pullRequests"]["totalCount"]

    # 2. Fetch all-time commits across all branches/repos via Commit Search API
    commit_resp = requests.get(
        f"https://github.com:{USERNAME}",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github.cloak-preview+json",
        },
        timeout=30,
    )
    commit_data = commit_resp.json()
    if commit_resp.status_code != 200 or "total_count" not in commit_data:
        raise RuntimeError(f"Commit search error ({commit_resp.status_code}): {commit_data}")

    commits = commit_data["total_count"]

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
