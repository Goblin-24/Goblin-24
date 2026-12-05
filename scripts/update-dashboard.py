import os
import re
import requests
from datetime import datetime, timezone

TOKEN = os.environ.get("METRICS_TOKEN")
if not TOKEN:
    raise ValueError("METRICS_TOKEN environment variable not set.")

HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
USERNAME = "Goblin-24"

def fetch_stats():
    query = '''query($login: String!) { user(login: $login) { repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { totalCount nodes { stargazers { totalCount } } } pullRequests(states: MERGED) { totalCount } } }'''
    gql_resp = requests.post("https://api.github.com/graphql", json={"query": query, "variables": {"login": USERNAME}}, headers=HEADERS, timeout=30)
    gql_resp.raise_for_status()
    user_data = gql_resp.json().get("data", {}).get("user", {})
    repos = user_data.get("repositories", {}).get("totalCount", 0)
    stars = sum(node.get("stargazers", {}).get("totalCount", 0) for node in user_data.get("repositories", {}).get("nodes", []))
    prs = user_data.get("pullRequests", {}).get("totalCount", 0)
    commit_resp = requests.get(f"https://api.github.com/search/commits?q=author:{USERNAME}", headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}, timeout=30)
    commit_resp.raise_for_status()
    commits = commit_resp.json().get("total_count", 0)
    return {"commits": int(commits), "prs": int(prs), "repos": int(repos), "stars": int(stars)}

def update_svg(stats):
    filepath = "assets/id-dashboard.svg"
    with open(filepath, "r", encoding="utf-8") as f: content = f.read()
    content = re.sub(r'(<text[^>]*id="stat-commits"[^>]*>)\d+(</text>)', rf'\g<1>{stats["commits"]}\g<2>', content)
    content = re.sub(r'(<text[^>]*id="stat-prs"[^>]*>)\d+(</text>)', rf'\g<1>{stats["prs"]}\g<2>', content)
    content = re.sub(r'(<text[^>]*id="stat-repos"[^>]*>)\d+(</text>)', rf'\g<1>{stats["repos"]}\g<2>', content)
    content = re.sub(r'(<text[^>]*id="stat-stars"[^>]*>)\d+(</text>)', rf'\g<1>{stats["stars"]}\g<2>', content)
    formatted_date = datetime.now(timezone.utc).strftime("Last verified: %B %d, %Y")
    content = re.sub(r'(<text[^>]*id="stat-updated"[^>]*>)[^<]+(</text>)', rf'\g<1>{formatted_date}\g<2>', content)
    with open(filepath, "w", encoding="utf-8") as f: f.write(content)

if __name__ == "__main__": update_svg(fetch_stats())
