"""
Layer 1: Resolve org-level GitHub URLs to actual MCP repository URLs.

For the 5,417 servers where we only have github.com/username,
use the GitHub API to find the actual MCP-related repository.

Strategy:
1. GET /users/{username}/repos — list all repos
2. Score each repo by relevance to the server's canonical name
3. Prioritize repos with 'mcp' in the name
"""

import asyncio
import httpx
import json
import os
import re
from difflib import SequenceMatcher

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
INPUT_FILE = os.path.join(DATA_DIR, "master.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "master_resolved.json")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

CONCURRENCY = 5
SEMAPHORE = asyncio.Semaphore(CONCURRENCY)

def normalize(s):
    """Normalize a string for fuzzy matching."""
    return re.sub(r'[^a-z0-9]', '', s.lower())

def score_repo(repo_name, repo_desc, canonical_name, server_slug):
    """Score how likely a repo is the MCP server we're looking for."""
    score = 0
    repo_lower = repo_name.lower()
    desc_lower = (repo_desc or '').lower()
    name_norm = normalize(canonical_name)
    slug_norm = normalize(server_slug)
    
    # Strong signals
    if 'mcp' in repo_lower:
        score += 50
    if 'mcp-server' in repo_lower or 'mcp_server' in repo_lower:
        score += 30
    if 'model-context-protocol' in repo_lower or 'model_context_protocol' in repo_lower:
        score += 20
    if 'mcp' in desc_lower:
        score += 15
        
    # Name similarity
    repo_norm = normalize(repo_name)
    if name_norm and repo_norm:
        ratio = SequenceMatcher(None, name_norm, repo_norm).ratio()
        score += int(ratio * 40)
    if slug_norm and repo_norm:
        ratio = SequenceMatcher(None, slug_norm, repo_norm).ratio()
        score += int(ratio * 30)
        
    # Penalize very generic repos
    if repo_lower in ['.github', 'readme', 'profile', 'dotfiles', 'config']:
        score -= 100
        
    return score

async def resolve_one(server, client):
    """Resolve a single org-level URL to an actual repo."""
    async with SEMAPHORE:
        src = server.get('canonical_url', '').rstrip('/')
        
        # 1. Skip non-GitHub URLs entirely
        if 'github.com' not in src:
            server['resolution_method'] = 'skipped_non_github'
            return server
            
        parts = src.split('github.com/')[-1].split('/')
        
        # 2. Key Check: Is it already a full repo URL?
        if len(parts) >= 2:
            server['repo_url'] = src
            server['resolution_method'] = 'already_resolved'
            return server
            
        username = parts[0]
        if not username or '.' in username: # valid usernames don't have dots usually, domains do
            server['resolution_method'] = 'skipped_invalid_username'
            return server
        
        headers = {"Accept": "application/vnd.github+json"}
        if GITHUB_TOKEN:
            headers["Authorization"] = f"token {GITHUB_TOKEN}"
        
        try:
            # Fetch user's repos (up to 100, sorted by most recently updated)
            url = f"https://api.github.com/users/{username}/repos?sort=pushed&per_page=100"
            resp = await client.get(url, headers=headers, timeout=15)
            
            if resp.status_code in [403, 429]:
                # Rate limited — simplistic backoff
                server['resolution_method'] = 'rate_limited'
                return server
                
            if resp.status_code != 200:
                server['resolution_method'] = f'api_error_{resp.status_code}'
                return server
                
            repos = resp.json()
            if not repos:
                server['resolution_method'] = 'no_repos'
                return server
            
            # Score each repo
            canonical = server.get('name', '')
            slug = server.get('slug', '') # mcpmarket has slugs, others might not

            best_score = -1
            best_repo = None
            
            for repo in repos:
                s = score_repo(
                    repo.get('name', ''),
                    repo.get('description', ''),
                    canonical,
                    slug
                )
                if s > best_score:
                    best_score = s
                    best_repo = repo
            
            if best_repo and best_score > 10:
                server['repo_url'] = best_repo['html_url']
                server['repo_name'] = best_repo['name']
                server['repo_description'] = best_repo.get('description', '')
                server['repo_default_branch'] = best_repo.get('default_branch', 'main')
                server['resolution_score'] = best_score
                server['resolution_method'] = 'github_api_matched'
            else:
                # Fallback: just pick the first repo with 'mcp' in name
                mcp_repos = [r for r in repos if 'mcp' in r.get('name', '').lower()]
                if mcp_repos:
                    best = mcp_repos[0]
                    server['repo_url'] = best['html_url']
                    server['repo_name'] = best['name']
                    server['repo_description'] = best.get('description', '')
                    server['repo_default_branch'] = best.get('default_branch', 'main')
                    server['resolution_score'] = 25
                    server['resolution_method'] = 'mcp_keyword_fallback'
                else:
                    server['resolution_method'] = 'no_match'
                    
        except Exception as e:
            server['resolution_method'] = f'error:{str(e)[:50]}'
            
        return server

async def main():
    with open(INPUT_FILE, 'r') as f:
        servers = json.load(f)
    
    print(f"Resolving repos for {len(servers)} servers...")
    
    async with httpx.AsyncClient(follow_redirects=True) as client:
        tasks = [resolve_one(s, client) for s in servers]
        
        results = []
        for i, future in enumerate(asyncio.as_completed(tasks)):
            res = await future
            results.append(res)
            if (i + 1) % 200 == 0:
                resolved = sum(1 for r in results if r.get('repo_url'))
                print(f"Progress: {i+1}/{len(servers)} | Resolved: {resolved}")
    
    # Stats
    methods = {}
    for r in results:
        m = r.get('resolution_method', 'none')
        methods[m] = methods.get(m, 0) + 1
    
    total_resolved = sum(1 for r in results if r.get('repo_url'))
    print(f"\nFinal: {total_resolved}/{len(results)} repos resolved")
    print(f"Methods: {json.dumps(methods, indent=2)}")
    
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    asyncio.run(main())
