"""
Collection Script: mcp.so Harvest
Part of the MCP Ecosystem Analysis (Phase 10 Extension)

Harvests server listings from mcp.so by parsing sitemaps and visiting project pages.
"""
import asyncio
import httpx
import json
import os
import re
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

# Relative paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data", "raw")
OUTPUT_FILE = os.path.join(DATA_DIR, "mcpso_raw.json")

async def fetch_sitemap_urls(client, sitemap_index_url):
    print(f"Fetching sitemap index: {sitemap_index_url}")
    urls = []
    try:
        resp = await client.get(sitemap_index_url, timeout=30)
        if resp.status_code != 200:
            print(f"Failed to fetch sitemap index: {resp.status_code}")
            return []
        
        # Parse index
        root = ET.fromstring(resp.content)
        # sitemap index uses namespace
        ns = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        
        sub_sitemaps = [elem.text for elem in root.findall('.//ns:loc', ns)]
        
        # Filter for projects
        project_sitemaps = [u for u in sub_sitemaps if 'sitemap_projects' in u]
        print(f"Found {len(project_sitemaps)} project sitemaps.")
        
        for sm_url in project_sitemaps:
            
            print(f"Fetching project sitemap: {sm_url}")
            r = await client.get(sm_url, timeout=30)
            if r.status_code == 200:
                sm_root = ET.fromstring(r.content)
                locs = [elem.text for elem in sm_root.findall('.//ns:loc', ns)]
                # Filter strictly for /server/ URLs just in case
                server_urls = [u for u in locs if '/server/' in u]
                urls.extend(server_urls)
                
    except Exception as e:
        print(f"Sitemap error: {e}")
        
    return urls

async def process_page(client, url, semaphore):
    async with semaphore:
        try:
            # print(f"Processing {url}...")
            resp = await client.get(url, timeout=15, follow_redirects=True)
            if resp.status_code != 200:
                print(f"Error {resp.status_code} fetching {url}")
                return None
                
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Name
            title_tag = soup.find('h1')
            name = title_tag.get_text(strip=True) if title_tag else "Unknown"
            
            # Find "Visit Server" or GitHub link
            # Strategy 1: Look for "Visit Server" text (robust to child tags like svg)
            repo_url = None
            for link in soup.find_all('a'):
                if link.get_text() and "Visit Server" in link.get_text():
                    possible_url = link.get('href')
                    if possible_url and "mcp.so" not in possible_url: # Avoid internal links if any
                        repo_url = possible_url
                        break
            
            # Strategy 2: Look for any github.com link in a reasonable spot if strategy 1 fails
            if not repo_url:
                gh_links = soup.find_all('a', href=re.compile(r"github\.com"))
                for link in gh_links:
                    href = link['href']
                    # Ignore the site's own repo/issues links and sharing links
                    if "chatmcp/mcpso" in href:
                        continue
                    if "share" in href or "mcp.so" in href:
                        continue
                        
                    repo_url = href
                    break
            
            if repo_url:
                print(f"Found: {name} -> {repo_url}")
                return {
                    "name": name,
                    "url": repo_url,
                    "source": "mcpso",
                    "mcpso_url": url
                }
            else:
                # print(f"No repo found for {name}")
                pass
                
        except Exception as e:
            print(f"Error processing {url}: {e}")
            
    return None

async def harvest_mcpso():
    print(f"Starting mcp.so harvest to {OUTPUT_FILE}...")
    
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0 (Compatible; AcademicResearch/1.0)"}) as client:
        # 1. Get List
        target_urls = await fetch_sitemap_urls(client, "https://mcp.so/sitemap.xml")
        print(f"Identified {len(target_urls)} target pages to scrape.")
        
        # 2. Process Pages with Concurrency
        sem = asyncio.Semaphore(10) # 10 concurrent requests
        tasks = [process_page(client, url, sem) for url in target_urls]
        
        results = []
        for i, coro in enumerate(asyncio.as_completed(tasks)):
            res = await coro
            if res:
                results.append(res)
            if (i+1) % 20 == 0:
                print(f"Progress: {i+1}/{len(target_urls)} processed. {len(results)} valid found.")
                
    # Save
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Harvest complete. Saved {len(results)} servers.")

if __name__ == "__main__":
    asyncio.run(harvest_mcpso())
