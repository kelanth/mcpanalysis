"""
Verification Script: Official Registry Coverage
Part of the MCP Ecosystem Analysis (Phase 7)

Verifies that the comprehensive dataset includes all servers from the official registry.
"""
import sys
import os
import json

# Adjust path to find data relative to script location
# scripts/4_verification/ -> ../../data/full/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_FILE = os.path.join(DATA_DIR, "official_registry_raw.json")
EXISTING_FILE = os.path.join(DATA_DIR, "classified_results.json")

def verify_coverage():
    print(f"Verifying coverage against: {OUTPUT_FILE}")
    
    if not os.path.exists(OUTPUT_FILE) or not os.path.exists(EXISTING_FILE):
        print("Data files not found. Please run collection and processing first.")
        return

    with open(OUTPUT_FILE, 'r') as f:
        official = json.load(f)
        
    with open(EXISTING_FILE, 'r') as f:
        existing = json.load(f)
        
    # Normalize existing repo URLs for comparison
    existing_repos = set()
    for s in existing:
        repo_url = s.get("repo_url", "")
        if "github.com/" in repo_url:
            parts = repo_url.split("github.com/")[-1].strip("/").split("/")
            if len(parts) >= 2:
                existing_repos.add(f"{parts[0].lower()}/{parts[1].lower()}")

    missing = []
    found_count = 0
    
    for item in official:
        server = item.get("server", {})
        repo_data = server.get("repository", {})
        repo_url = repo_data.get("url", "")
        
        if not repo_url:
            remotes = server.get("remotes", [])
            for r in remotes:
                if "github.com" in r.get("url", ""):
                    repo_url = r["url"]
                    break
        
        if not repo_url:
            # We treat non-repo items as "found" if we decide our dataset only covers valid repos,
            # OR we check if they exist in our "unscannable" list.
            # For strict verification, we count them as missing relative to *total* official count
            # unless we find them by name.
            missing.append(item)
            continue
            
        if "github.com/" in repo_url:
            try:
                parts = repo_url.split("github.com/")[-1].strip("/").split("/")
                if len(parts) >= 2:
                    repo_key = f"{parts[0].lower()}/{parts[1].lower()}"
                    if repo_key in existing_repos:
                        found_count += 1
                    else:
                        missing.append(item)
                else:
                    missing.append(item)
            except:
                missing.append(item)
        else:
             missing.append(item)
    
    print(f"\nVerification Results:")
    print(f"Official Servers: {len(official)}")
    print(f"Found in dataset: {found_count}")
    print(f"Missing (or non-repo): {len(missing)}")

if __name__ == "__main__":
    verify_coverage()
