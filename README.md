# Global MCP Ecosystem Analysis (Academic Release)

This repository contains the complete toolchain used to conduct analysis of the Model Context Protocol (MCP) ecosystem for the purpose of academic paper publication.

## 📂 Repository Structure

```
.
├── data/
├── scripts/
│   ├── 1_collection/              # Harvesters for various registries
│   │   ├── harvest_official.py    # Official Registry API
│   │   ├── harvest_mcpmarket.py   # MCPMarket (RSC/Headless)
│   │   ├── harvest_pulsemcp.py    # PulseMCP
│   │   └── ...
│   ├── 2_processing/              # Data pipeline
│   │   ├── deduplicate.py         # Merges sources -> master.json
│   │   ├── resolve_repos.py       # Resolves GitHub URLs
│   │   └── resolve_pulsemcp.py    # Scrapes PulseMCP detail pages
│   ├── 3_analysis/                # Technical analysis
│   │   └── auth_classifier.py     # Main logic for Auth & Transport detection
│   └── 4_verification/            # Quality assurance
│       ├── verify_coverage.py     # Checks official registry coverage
│       └── remote_probe.py        # Scans for live deployments
└── requirements.txt               # Dependencies
```

## 🚀 Reproduction Guide

To reproduce the full analysis from scratch:

### 1. Installation
```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Collection (Phase 1)
Run the harvesters to generate raw data in `data/`:
```bash
python scripts/1_collection/harvest_official.py
python scripts/1_collection/harvest_mcpmarket.py
# ... run others as needed
```

### 3. Processing (Phase 2)
Merge and deduplicate the raw data:
```bash
# Merge all raw files into master.json
python scripts/2_processing/deduplicate.py data/master.json data/official_registry_raw.json data/mcpmarket_raw.json ...

# Resolve GitHub URLs (requires GITHUB_TOKEN for high rate limits)
export GITHUB_TOKEN=your_token
python scripts/2_processing/resolve_pulsemcp.py # Scrape PulseMCP links
python scripts/2_processing/resolve_repos.py    # Resolve to canonical repos
```

### 4. Analysis (Phase 3)
Run the deep classification scan:
```bash
python scripts/3_analysis/auth_classifier.py
```
This generates `data/classified_results.json`, containing the final schema used in the academic report.

## 📜 License

MIT License. Free for academic and commercial use with attribution.
