"""
Collection Script: Smithery Harvest
Part of the MCP Ecosystem Analysis (Phase 1)

Harvests server listings from the Smithery registry API.
"""
import asyncio
import httpx
import json
import os

# Relative paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_FILE = os.path.join(DATA_DIR, "smithery_raw.json")

async def harvest_smithery():
    print(f"Starting Smithery harvest to {OUTPUT_FILE}...")
    
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    all_servers = []
    async with httpx.AsyncClient() as client:
        page = 1
        while True:
            url = f"https://registry.smithery.ai/servers?pageSize=100&page={page}"
            try:
                resp = await client.get(url, timeout=30)
                if resp.status_code != 200:
                    print(f"Error {resp.status_code} on page {page}")
                    break
                
                data = resp.json()
                servers = data.get('servers', [])
                if not servers:
                    break
                
                for s in servers:
                    slug = s.get('id', '')
                    all_servers.append({
                        "name": s.get('name', ''),
                        "url": f"https://smithery.ai/server/{slug}",
                        "source": "smithery",
                        "raw_data": s  # Keep raw metadata for potential future use
                    })
                
                print(f"Page {page} done. Total found: {len(all_servers)}")
                page += 1
                # safety break
                if page > 200: break 
            except Exception as e:
                print(f"Exception on page {page}: {e}")
                break
            
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(all_servers, f, indent=2)
    print(f"Harvest complete. Total servers: {len(all_servers)}")

if __name__ == "__main__":
    asyncio.run(harvest_smithery())
