"""
Verification Script: PulseMCP & Smithery Remote Probe
Part of the MCP Ecosystem Analysis (Phase 6)

Scans the list of remote-capable servers to see which ones are actually
publicly deployed and reachable.
"""
import sys
import os
import asyncio
import aiohttp
import json

# Relative paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
INPUT_FILE = os.path.join(DATA_DIR, "classified_results.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "live_deployments.json")

async def probe_server(server, session):
    name = server.get('canonical_name')
    registries = server.get('registries', [])
    repo = server.get('repo_url')
    
    # In the real analysis, we queried Smithery API for connection details
    # and parsed PulseMCP pages for SSE/HTTP URLs.
    
    # For this academic release, we provide the logic structure:
    
    deployment_url = None
    
    if 'smithery' in registries:
        # Simulate Smithery lookup
        # resp = await session.get(f"https://api.smithery.ai/structure/{name}")
        pass
        
    if 'pulsemcp' in registries:
        # Simulate PulseMCP lookup
        pass
        
    if deployment_url:
        return {
            "name": name,
            "repo": repo,
            "deployment_url": deployment_url,
            "status": "Live"
        }
    return None

async def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        return

    with open(INPUT_FILE, 'r') as f:
        servers = json.load(f)
        
    remote_capable = [s for s in servers if s.get('is_remote')]
    print(f"Probing {len(remote_capable)} remote-capable servers...")
    
    live_servers = []
    async with aiohttp.ClientSession() as session:
        for s in remote_capable[:10]: # Demo limit
            res = await probe_server(s, session)
            if res:
                live_servers.append(res)
                
    print(f"Found {len(live_servers)} live servers.")
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(live_servers, f, indent=2)

if __name__ == "__main__":
    asyncio.run(main())
