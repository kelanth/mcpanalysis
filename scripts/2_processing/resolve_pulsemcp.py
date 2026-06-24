
import asyncio
import httpx
import json
import os
import re
from bs4 import BeautifulSoup

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
INPUT_FILE = os.path.join(DATA_DIR, "master.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "master.json") # In-place update

CONCURRENCY = 5
SEMAPHORE = asyncio.Semaphore(CONCURRENCY)

async def resolve_pulsemcp_entry(server, client):
    url = server.get('canonical_url', '')
    if 'pulsemcp.com/servers/' not in url:
        return server
        
    async with SEMAPHORE:
        try:
            resp = await client.get(url, timeout=15, follow_redirects=True)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'html.parser')
                # Look for the GitHub link.
                # It usually looks like a link to github.com with text containing "GitHub" or just the icon.
                # Strategy: Find all links to github.com, pick the one that looks like a repo (2 parts path)
                
                # Broad search for github links
                gh_links = soup.find_all('a', href=re.compile(r'https://github\.com/[^/]+/[^/]+'))
                
                best_link = None
                for link in gh_links:
                    href = link['href']
                    # Filter out common non-repo links
                    if any(x in href.lower() for x in ['/login', '/signup', '/search', '/topics', '/marketplace', '/pricing', '/join', '/features', '/contact']):
                        continue
                        
                    # Clean the URL
                    href = href.split('?')[0].split('#')[0].rstrip('/')
                    parts = href.split('github.com/')[-1].split('/')
                    
                    if len(parts) == 2:
                        best_link = href
                        break # Found a repo!
                
                if best_link:
                    server['original_url'] = url # Keep the pulse link as original origin source context if needed, but we usually track source in registries
                    server['canonical_url'] = best_link
                    server['repo_url'] = best_link
                    server['resolution_method'] = 'pulsemcp_scrape'
                else:
                    server['resolution_method'] = 'pulsemcp_scrape_failed_no_link'
            else:
                server['resolution_method'] = f'pulsemcp_scrape_error_{resp.status_code}'
                
        except Exception as e:
            server['resolution_method'] = f'pulsemcp_scrape_exception_{str(e)[:30]}'
            
    return server

async def main():
    with open(INPUT_FILE, 'r') as f:
        servers = json.load(f)
        
    print(f"Loaded {len(servers)} servers. identifying PulseMCP URLs...")
    
    pulse_servers = [s for s in servers if 'pulsemcp.com/servers/' in s.get('canonical_url', '')]
    print(f"Found {len(pulse_servers)} PulseMCP servers to resolve.")
    
    if not pulse_servers:
        print("No PulseMCP servers to resolve.")
        return

    async with httpx.AsyncClient() as client:
        tasks = [resolve_pulsemcp_entry(s, client) for s in pulse_servers]
        
        # Track progress
        total = len(tasks)
        completed = 0
        resolved_count = 0
        
        for future in asyncio.as_completed(tasks):
            res = await future
            completed += 1
            if res.get('resolution_method') == 'pulsemcp_scrape':
                resolved_count += 1
                
            if completed % 50 == 0:
                print(f"Progress: {completed}/{total} | Resolved: {resolved_count}", flush=True)
                
    # Save back to master
    print(f"Finished. Total resolved: {resolved_count}/{total}")
    
    # We modified the objects in the 'servers' list in place (because pulse_servers contained references)
    # So we can just dump 'servers'
    
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(servers, f, indent=2)
    print(f"Updated {OUTPUT_FILE}")

if __name__ == "__main__":
    asyncio.run(main())
