"""
Processing Script: Server Deduplication
Part of the MCP Ecosystem Analysis (Phase 2)

Merges raw server lists from multiple sources (PulseMCP, Smithery, Official)
and deduplicates them based on normalized repository URLs.

Usage:
    python deduplicate.py <output_file> <input_file1> <input_file2> ...
"""
import sys
import json
import re

def normalize_url(url):
    """Normalize a URL to its canonical GitHub repository form where possible."""
    url = url.strip().lower()
    
    # Handle Smithery
    if 'smithery.ai/server/' in url:
        path = url.split('smithery.ai/server/')[-1]
        if '/' in path: # looks like user/repo
            return f"https://github.com/{path}"
        return url # Still a smithery ref, may need deeper mapping
    
    # Handle GitHub
    if 'github.com' in url:
        # Strip branch/tree info
        match = re.match(r"(https://github\.com/[^/]+/[^/]+)", url)
        if match:
            return match.group(1)
            
    # Strip query parameters
    if '?' in url:
        url = url.split('?')[0]
        
    return url.rstrip('/')

def process_data(input_files, output_file):
    print(f"Deduplicating {len(input_files)} sources...")
    master = {}
    
    for filename in input_files:
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
                print(f"  Loaded {len(data)} entries from {filename}")
                
                for entry in data:
                    # Input format verification
                    # 1. Try MCPMarket/Standardized (source_code_url)
                    # 2. Try Official Registry (server -> repository -> url)
                    # 3. Try Generic (url, repo_url, homepage)
                    
                    raw_url = None
                    if 'source_code_url' in entry:
                        raw_url = entry['source_code_url']
                    elif 'server' in entry and isinstance(entry['server'], dict):
                        # Official registry format
                        repo = entry['server'].get('repository', {})
                        if isinstance(repo, dict):
                            raw_url = repo.get('url')
                        if not raw_url:
                            # Try remotes or websiteUrl if repo missing
                            raw_url = entry['server'].get('websiteUrl')
                    
                    if not raw_url:
                        # Try Smithery specific fields
                        if entry.get('source') == 'smithery' and 'raw_data' in entry:
                            rd = entry['raw_data']
                            # 1. Try homepage if it's a GitHub URL
                            homepage = rd.get('homepage', '')
                            if 'github.com' in homepage:
                                raw_url = homepage
                            # 2. Try qualifiedName (user/repo)
                            elif rd.get('qualifiedName') and '/' in rd.get('qualifiedName'):
                                raw_url = f"https://github.com/{rd['qualifiedName']}"
                    
                    if not raw_url:
                        raw_url = entry.get('url') or entry.get('repo_url') or entry.get('homepage')
                        
                    if not raw_url:
                        continue
                        
                    norm = normalize_url(raw_url)
                    
                    if norm not in master:
                        master[norm] = {
                            "name": entry.get('name') or entry.get('server', {}).get('name', 'Unknown'),
                            "original_url": raw_url,
                            "canonical_url": norm,
                            "slug": entry.get('id', '').replace('mcpmarket-', '') if 'mcpmarket' in entry.get('id', '') else None,
                            "registries": []
                        }
                        
                    # If we found a better URL for an existing generic entry, upgrade it
                    # (e.g. we had pulsemcp.com/... but now found github.com/...)
                    if 'github.com' in norm and 'github.com' not in master[norm]['canonical_url']:
                         master[norm]['canonical_url'] = norm
                         master[norm]['original_url'] = raw_url
                    
                    # Add source
                    source = entry.get('source', 'unknown')
                    if source == 'unknown' and entry.get('registry'): source = entry['registry']
                    if source == 'unknown' and 'server' in entry: source = 'official'
                    
                    if source not in master[norm]['registries']:
                        master[norm]['registries'].append(source)
                            
        except Exception as e:
            print(f"Error processing {filename}: {e}")
            
    print(f"Total unique servers: {len(master)}")
    
    with open(output_file, 'w') as f:
        json.dump(list(master.values()), f, indent=2)
    print(f"Written to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python deduplicate.py <output_file> <input_file1> ...")
        sys.exit(1)
    
    output = sys.argv[1]
    inputs = sys.argv[2:]
    process_data(inputs, output)
