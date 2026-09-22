# ============================================
# GITHUB STRATEGY CRAWLER
# Searches GitHub for trading strategies
# Extracts metadata only (no auto-import)
# Outputs to strategy_library_pending.json
# Manual review moves to strategy_library.json
# ============================================

import json
import os
import re
import time
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

REQUESTS_AVAILABLE = False
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    pass

PYGITHUB_AVAILABLE = False
try:
    from github import Github, GithubException, Auth
    PYGITHUB_AVAILABLE = True
except ImportError:
    pass

LIBRARY_FILE = Path("research/strategy_library.json")
PENDING_FILE = Path("research/strategy_library_pending.json")

SEARCH_QUERIES = [
    "trading strategy python forex",
    "trading bot cryptocurrency",
    "algorithmic trading backtest",
    "machine learning trading",
    "quantitative trading",
    "technical analysis indicators",
]

FILE_EXTS = {".py", ".ipynb", ".m", ".R", ".js"}
MAX_RESULTS_PER_QUERY = 10

INDICATOR_PATTERNS = [
    (r"\bRSI\b", "rsi"),
    (r"\bMACD\b", "macd"),
    (r"\bBollinger\s*Bands?\b", "bollinger_bands"),
    (r"\bSMA\b|\bSimple Moving Average\b", "sma"),
    (r"\bEMA\b|\bExponential Moving Average\b", "ema"),
    (r"\bATR\b|\bAverage True Range\b", "atr"),
    (r"\bADX\b|\bAverage Directional Index\b", "adx"),
    (r"\bStochastic\b", "stochastic"),
    (r"\bOBV\b|\bOn Balance Volume\b", "obv"),
    (r"\bIchimoku\b", "ichimoku"),
    (r"\bFibonacci\b", "fibonacci"),
    (r"\bIchimoku\b", "ichimoku"),
    (r"\bParabolic SAR\b", "parabolic_sar"),
    (r"\bVWAP\b", "vwap"),
    (r"\bHeikin.?Ashi\b", "heikin_ashi"),
    (r"\bElliott Wave\b", "elliott_wave"),
    (r"\bOrder Flow\b", "order_flow"),
    (r"\bMarket Profile\b", "market_profile"),
    (r"\bVolume Profile\b", "volume_profile"),
]

STRATEGY_KEYWORDS = [
    r"\bentry\b", r"\bexit\b", r"\bsignal\b",
    r"\bbuy\b", r"\bsell\b", r"\bshort\b",
    r"\blong\b", r"\bposition\b", r"\bstop.?loss\b",
    r"\btake.?profit\b", r"\btrailing\b",
    r"\bbacktest\b", r"\bstrategy\b",
]


class StrategyCrawler:
    def __init__(self, github_token: Optional[str] = None):
        self.github_token = github_token or os.getenv("GITHUB_TOKEN")
        self._github = None
        if PYGITHUB_AVAILABLE and self.github_token:
            self._github = Github(auth=Auth.Token(self.github_token))

    def crawl(self) -> List[Dict]:
        if not PYGITHUB_AVAILABLE:
            print("PyGithub not installed. Install with: pip install PyGithub")
            return self._demo_entries()

        if not self._github:
            print("No GitHub token. Using unauthenticated API (rate-limited).")
            self._github = Github()  # noqa: F821 (unauthenticated, falls back to deprecated path)

        all_entries = []
        seen_repos = set()

        for query in SEARCH_QUERIES:
            print(f"Searching: '{query}'...")
            try:
                repos = self._github.search_repositories(
                    query=f"language:Python {query}",
                    sort="stars", order="desc"
                )
                count = 0
                for repo in repos:
                    if repo.full_name in seen_repos:
                        continue
                    if count >= MAX_RESULTS_PER_QUERY:
                        break

                    entry = self._analyze_repo(repo)
                    if entry:
                        all_entries.append(entry)
                        seen_repos.add(repo.full_name)
                        count += 1

                    time.sleep(0.5)

                print(f"  Found {count} repos")
            except Exception as e:
                print(f"  Error searching '{query}': {e}")

        return all_entries

    def _analyze_repo(self, repo) -> Optional[Dict]:
        try:
            indicators = set()
            entry_exit_patterns = set()

            # Scan description + topics
            text = (repo.description or "") + " " + " ".join(repo.get_topics() if hasattr(repo, 'get_topics') else [])
            for pattern, name in INDICATOR_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    indicators.add(name)
            for pattern in STRATEGY_KEYWORDS:
                if re.search(pattern, text, re.IGNORECASE):
                    entry_exit_patterns.add(pattern.strip("\\b"))

            # Also scan README if available (1 API call)
            try:
                readme = repo.get_readme()
                readme_text = readme.decoded_content.decode("utf-8", errors="ignore")
                for pattern, name in INDICATOR_PATTERNS:
                    if re.search(pattern, readme_text, re.IGNORECASE):
                        indicators.add(name)
                for pattern in STRATEGY_KEYWORDS:
                    if re.search(pattern, readme_text, re.IGNORECASE):
                        entry_exit_patterns.add(pattern.strip("\\b"))
            except Exception:
                pass

            if not indicators and not entry_exit_patterns:
                return None

            return {
                "repo_name": repo.full_name,
                "url": repo.html_url,
                "stars": repo.stargazers_count,
                "description": repo.description or "",
                "language": repo.language,
                "topics": list(repo.get_topics()) if hasattr(repo, 'get_topics') else [],
                "indicators": sorted(indicators),
                "strategy_elements": sorted(list(entry_exit_patterns))[:15],
                "readme_scanned": True,
                "crawled_at": datetime.now().isoformat(),
                "status": "pending"
            }
        except Exception as e:
            print(f"  Error analyzing {repo.full_name}: {e}")
            return None

    def _demo_entries(self) -> List[Dict]:
        return [
            {
                "repo_name": "example/forex-ml-strategy",
                "url": "https://github.com/example/forex-ml-strategy",
                "stars": 150,
                "description": "ML-based forex trading strategy with RSI, MACD, and Bollinger Bands",
                "language": "Python",
                "indicators": ["rsi", "macd", "bollinger_bands", "sma", "ema"],
                "strategy_elements": ["entry", "exit", "signal", "stop_loss", "take_profit"],
                "files_scanned": ["strategy.py", "backtest.py", "indicators.py"],
                "crawled_at": datetime.now().isoformat(),
                "status": "pending",
                "note": "Demo entry - PyGithub not installed"
            },
            {
                "repo_name": "example/quant-research",
                "url": "https://github.com/example/quant-research",
                "stars": 320,
                "description": "Quantitative research: statistical arbitrage and pairs trading",
                "language": "Python",
                "indicators": ["atr", "rsi", "ema", "sma"],
                "strategy_elements": ["entry", "exit", "position", "backtest"],
                "files_scanned": ["pairs_trading.py", "cointegration.py", "research.ipynb"],
                "crawled_at": datetime.now().isoformat(),
                "status": "pending",
                "note": "Demo entry - PyGithub not installed"
            }
        ]


def load_pending() -> List[Dict]:
    if PENDING_FILE.exists():
        try:
            with open(PENDING_FILE) as f:
                return json.load(f)
        except:
            pass
    return []


def save_pending(entries: List[Dict]):
    PENDING_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(PENDING_FILE, "w") as f:
        json.dump(entries, f, indent=2, default=str)
    print(f"Saved {len(entries)} pending entries to {PENDING_FILE}")


def load_approved() -> List[Dict]:
    if LIBRARY_FILE.exists():
        try:
            with open(LIBRARY_FILE) as f:
                return json.load(f)
        except:
            pass
    return []


def approve_entry(repo_name: str):
    pending = load_pending()
    approved = load_approved()

    for entry in pending:
        if entry["repo_name"] == repo_name:
            entry["status"] = "approved"
            entry["approved_at"] = datetime.now().isoformat()
            approved.append(entry)
            pending.remove(entry)
            break

    with open(PENDING_FILE, "w") as f:
        json.dump(pending, f, indent=2, default=str)
    with open(LIBRARY_FILE, "w") as f:
        json.dump(approved, f, indent=2, default=str)
    print(f"Approved: {repo_name}")


def list_pending():
    pending = load_pending()
    if not pending:
        print("No pending strategies")
        return
    for i, entry in enumerate(pending, 1):
        print(f"{i}. {entry['repo_name']} ({entry.get('stars', 0)} stars)")
        print(f"   Indicators: {', '.join(entry.get('indicators', [])[:5])}")
        print(f"   Status: {entry.get('status', 'pending')}")


def run_crawl():
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("No GITHUB_TOKEN set. Using unauthenticated API (rate-limited).")
        print("Set GITHUB_TOKEN in .env for higher limits.")

    crawler = StrategyCrawler(token)
    entries = crawler.crawl()

    pending = load_pending()
    existing_names = {e["repo_name"] for e in pending}

    new_count = 0
    for entry in entries:
        if entry["repo_name"] not in existing_names:
            pending.append(entry)
            new_count += 1

    save_pending(pending)
    print(f"\nCrawl complete: {new_count} new entries, {len(pending)} total pending")
    return pending


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "approve":
        if len(sys.argv) > 2:
            approve_entry(sys.argv[2])
        else:
            list_pending()
            idx = input("Entry number to approve: ")
            pending = load_pending()
            if idx.isdigit() and 1 <= int(idx) <= len(pending):
                approve_entry(pending[int(idx) - 1]["repo_name"])
    elif len(sys.argv) > 1 and sys.argv[1] == "list":
        list_pending()
    else:
        run_crawl()
