import asyncio
from playwright.async_api import async_playwright
import json
import os
import random

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_FILE = os.path.join(BASE_DIR, "data", "mcpmarket_raw.json")
CATEGORIES = [
    "developer-tools",
    "api-development", 
    "data-science-ml",
    "productivity-workflow",
    "other"
]

async def harvest_rsc():
    print("Starting RSC Harvest...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        # 1. Capture Action ID
        print("Navigating to capture Action ID...")
        action_id = None
        
        # We need to capture the request header 'next-action'
        async def handle_request(request):
            nonlocal action_id
            if request.method == "POST" and "categories" in request.url:
                val = await request.header_value("next-action")
                if val:
                    action_id = val
                    print(f"CAPTURED ACTION ID: {action_id}")

        page.on("request", handle_request)
        
        # Go to a category and trigger scroll/load
        await page.goto("https://mcpmarket.com/categories/developer-tools", wait_until="domcontentloaded")
        
        # Scroll down to trigger "Load More" (infinite scroll)
        print("Scrolling to trigger server action...")
        for _ in range(5):
            await page.evaluate("window.scrollBy(0, 2000)")
            await asyncio.sleep(1)
            if action_id:
                break
        
        if not action_id:
            print("Failed to capture Action ID via scrolling. Trying fallback hardcoded ID...")
            action_id = "40f398607a30c770ca87700f82efdb4ce16a1e7b8c"
        
        # 2. Bulk Harvest Loop
        all_servers = {}
        
        for category in CATEGORIES:
            print(f"\nProcessing Category: {category}")
            page_num = 1
            has_more = True
            
            while has_more:
                print(f"  Fetching page {page_num} (limit=100)...")
                
                # We execute the fetch in the browser context to use cookies/WAF tokens
                # We pass the detected action_id and category
                rsc_json_str = await page.evaluate('''async ({cat, pid, act}) => {
                    const payload = [{
                        "categorySlug": cat,
                        "searchQuery": "$undefined",
                        "page": pid,
                        "limit": 100, 
                        "type": "server"
                    }];
                    
                    try {
                        const resp = await fetch(`https://mcpmarket.com/categories/${cat}`, {
                            method: "POST",
                            headers: {
                                "Next-Action": act,
                                "Next-Router-State-Tree": "%5B%22%22%2C%7B%22children%22%3A%5B%22categories%22%2C%7B%22children%22%3A%5B%22developer-tools%22%2C%7B%22children%22%3A%5B%22__PAGE__%22%2C%7B%7D%5D%7D%5D%7D%5D%7D%2Cnull%2Cnull%2Ctrue%5D",
                                "Content-Type": "text/plain;charset=UTF-8"
                            },
                            body: JSON.stringify(payload)
                        });
                        return await resp.text();
                    } catch (e) {
                        return "ERROR: " + e.message;
                    }
                }''', {"cat": category, "pid": page_num, "act": action_id})
                
                if "ERROR:" in rsc_json_str:
                    print(f"    Fetch Error: {rsc_json_str}")
                    break
                    
                # Parse RSC - Logic is tricky because it's a stream format, not pure JSON.
                # Format: 1:{"tools":[...]}
                # We need to extract the JSON part.
                # Usually it's one line prefixed by "1:" or similar.
                # Let's find the "tools" key in the string.
                
                count_new = 0
                try:
                    # quick parse hack
                    if '"tools":[' in rsc_json_str:
                        start = rsc_json_str.find('"tools":[') + 8 # after [
                        # Use a JSON parser on the array?
                        # It's safer to just extract the JSON object containing tools.
                        # Look for lines starting with digit + :
                        lines = rsc_json_str.split('\n')
                        for line in lines:
                            if '"tools":[' in line:
                                # Strip prefix "X:"
                                json_part = line[line.find('{'):]
                                data = json.loads(json_part)
                                tools = data.get("tools", [])
                                
                                if not tools:
                                    has_more = False
                                    break
                                    
                                for tool in tools:
                                    slug = tool.get("slug")
                                    if slug and slug not in all_servers:
                                        all_servers[slug] = tool
                                        count_new += 1
                                        
                                if len(tools) < 100:
                                    has_more = False
                                
                    else:
                        print("    No tools array found in response.")
                        has_more = False
                        
                except Exception as e:
                    print(f"    Parse Error: {e}")
                    has_more = False
                
                print(f"    Found {count_new} new servers. Total: {len(all_servers)}")
                
                if count_new == 0:
                    has_more = False
                    
                page_num += 1
                await asyncio.sleep(random.uniform(2, 4)) # Polite delay
                
        # Save results
        os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
        
        final_list = list(all_servers.values())
        print(f"\nHarvest Complete. Total Unique Servers: {len(final_list)}")
        
        with open(OUTPUT_FILE, "w") as f:
            json.dump(final_list, f, indent=2)
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(harvest_rsc())
