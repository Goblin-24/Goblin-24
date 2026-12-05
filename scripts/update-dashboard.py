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
    "X-GitHub-Api-Version": "2022-11-28",
}
USERNAME = "Goblin-24"


def fetch_stats():
    # 1. Fetch all public repos (including forks), stars, merged PRs, and yearly commits via GraphQL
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
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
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
    if not resp.text.strip():
        raise RuntimeError(f"Empty GraphQL response (HTTP {resp.status_code})")

    gql = resp.json()
    if "errors" in gql or not gql.get("data") or not gql["data"].get("user"):
        raise RuntimeError(f"GitHub GraphQL error ({resp.status_code}): {gql}")

    user_data = gql["data"]["user"]

    repos = user_data["repositories"]["totalCount"]
    stars = sum(
        node["stargazers"]["totalCount"]
        for node in user_data["repositories"]["nodes"]
    )
    prs = user_data["pullRequests"]["totalCount"]

    contrib = user_data["contributionsCollection"]
    gql_commits = contrib["totalCommitContributions"] + contrib["restrictedContributionsCount"]

    # 2. Fetch all-time commits across all branches/repos via standard Commit Search API
    commits = gql_commits
    commit_resp = requests.get(
        f"https://github.com:{USERNAME}",
        headers=HEADERS,
        timeout=30,
    )
    if commit_resp.status_code == 200 and commit_resp.text.strip():
        try:
            commit_data = commit_resp.json()
            if "total_count" in commit_data:
                commits = max(gql_commits, commit_data["total_count"])
        except ValueError:
            pass  # Safely fall back to GraphQL commit count if search returns non-JSON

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
