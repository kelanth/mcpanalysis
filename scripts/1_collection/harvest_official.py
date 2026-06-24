"""
Collection Script: Official Registry Harvest
Part of the MCP Ecosystem Analysis (Phase 1)

Harvests the complete official MCP registry list from registry.modelcontextprotocol.io
using cursor-based pagination.
"""
import sys
import os
import httpx
import json
import time

# Adjust path to find data relative to script location
# scripts/1_collection/ -> ../../data/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_FILE = os.path.join(DATA_DIR, "official_registry_raw.json")

def harvest_official():
    base_url = "https://registry.modelcontextprotocol.io/v0.1/servers"
    all_servers = []
    cursor = None
    
    print(f"Starting official registry harvest to {OUTPUT_FILE}...")
    
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    
    while True:
        url = base_url
        if cursor:
            url += f"?cursor={cursor}"
            
        try:
            resp = httpx.get(url, timeout=30, follow_redirects=True)
            if resp.status_code != 200:
                print(f"Error {resp.status_code}: {resp.text}")
                break
                
            data = resp.json()
            servers = data.get("servers", [])
            if not servers:
                break
                
            all_servers.extend(servers)
            print(f"Fetched {len(servers)} servers. Total: {len(all_servers)}")
            
            metadata = data.get("metadata", {})
            cursor = metadata.get("nextCursor")
            
            if not cursor:
                break
            
            time.sleep(0.5)
            
        except Exception as e:
            print(f"Exception: {e}")
            break
            
    print(f"Harvest complete. Total servers: {len(all_servers)}")
    
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(all_servers, f, indent=2)

if __name__ == "__main__":
    harvest_official()
