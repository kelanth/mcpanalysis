"""
Collection Script: PulseMCP Harvest
Part of the MCP Ecosystem Analysis (Phase 1)

Harvests server listings from PulseMCP via HTML scraping.
"""
import asyncio
import httpx
import json
import os
import re
from bs4 import BeautifulSoup

# Relative paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data", "raw")
OUTPUT_FILE = os.path.join(DATA_DIR, "pulsemcp_raw.json")

async def harvest_pulsemcp():
    print(f"Starting PulseMCP harvest to {OUTPUT_FILE}...")
    
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    all_servers = []
    async with httpx.AsyncClient(follow_redirects=True) as client:
        # Based on observed page count ~210 pages
        for p in range(1, 220): 
            url = f"https://www.pulsemcp.com/servers?page={p}"
            try:
                resp = await client.get(url, timeout=30)
                if resp.status_code != 200:
                    print(f"Status {resp.status_code} on page {p}")
                    break
                
                soup = BeautifulSoup(resp.text, 'html.parser')
                # Find links starting with /servers/
                links = soup.find_all('a', href=re.compile(r'^/servers/[^/]+$'))
                
                page_count = 0
                for link in links:
                    name_el = link.find('h3')
                    full_name = name_el.get_text(strip=True) if name_el else "Unknown"
                    
                    # Deduplicate within page if needed, but append all for raw
                    entry = {
                        "name": full_name,
                        "url": f"https://pulsemcp.com{link['href']}",
                        "source": "pulsemcp",
                        "page": p
                    }
                    all_servers.append(entry)
                    page_count += 1
                
                if page_count == 0:
                    print(f"No entries found on page {p}, likely end.")
                    break
                    
                if p % 10 == 0:
                    print(f"Page {p} done. Total found: {len(all_servers)}")
                
                await asyncio.sleep(0.2) # Rate limit kindness
                
            except Exception as e:
                print(f"PulseMCP error on page {p}: {e}")
                break
                
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(all_servers, f, indent=2)
    print(f"Harvest complete. Total servers: {len(all_servers)}")

if __name__ == "__main__":
    asyncio.run(harvest_pulsemcp())
