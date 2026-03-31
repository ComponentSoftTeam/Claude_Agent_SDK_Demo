#!/usr/bin/env python3
"""Fetch financial data from the EODHD API.

Usage:
    python eodhd_data.py search "Apple Inc" [--limit 15] [--exchange US] [--type stock]
    python eodhd_data.py fundamentals AAPL.US [--sections General,Highlights,Valuation] [--no-financials]
    python eodhd_data.py bulk-fundamentals US --symbols AAPL,MSFT,GOOG
    python eodhd_data.py history AAPL.US [--from 2024-01-01] [--to 2025-01-01] [--period d]
    python eodhd_data.py price AAPL.US [--also MSFT.US,GOOG.US]
    python eodhd_data.py us-quotes AAPL.US,TSLA.US
    python eodhd_data.py news AAPL.US [--from 2025-01-01] [--to 2025-03-01] [--limit 50]
    python eodhd_data.py sentiment AAPL.US [--from 2025-01-01] [--to 2025-03-01]
    python eodhd_data.py word-weights AAPL.US [--from 2025-01-01] [--to 2025-03-01] [--limit 20]
    python eodhd_data.py exchanges
    python eodhd_data.py exchange-tickers US [--delisted] [--type common_stock]
    python eodhd_data.py exchange-details US [--from 2025-01-01] [--to 2025-06-01]
    python eodhd_data.py symbol-changes [--from 2024-01-01] [--to 2025-01-01]
    python eodhd_data.py user

Reads EODHD_API_KEY from environment or .env file. No authentication required for 'demo' key.
All output is JSON.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from pathlib import Path

# Load .env if python-dotenv is available
try:
    from dotenv import load_dotenv, find_dotenv

    load_dotenv(find_dotenv(usecwd=True))
except ImportError:
    pass

EODHD_API_BASE = "https://eodhd.com/api"
EODHD_API_KEY = os.environ.get("EODHD_API_KEY", "demo")

_last_request_time: float = 0.0
_RATE_LIMIT_DELAY: float = 0.1  # 100 ms between requests


def _rate_limit() -> None:
    global _last_request_time
    now = time.monotonic()
    elapsed = now - _last_request_time
    if elapsed < _RATE_LIMIT_DELAY:
        time.sleep(_RATE_LIMIT_DELAY - elapsed)
    _last_request_time = time.monotonic()


def _inject_token(url: str) -> str:
    if "api_token=" in url:
        return url
    if not EODHD_API_KEY:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}api_token={EODHD_API_KEY}"


def api_get(url: str, timeout: int = 30) -> any:
    """Make a GET request to the EODHD API. Returns parsed JSON."""
    url = _inject_token(url)
    _rate_limit()
    req = urllib.request.Request(url, headers={"User-Agent": "eodhd-data-tool/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode()[:500]
        except Exception:
            pass
        return {"error": f"HTTP {e.code}: {e.reason}", "detail": body}
    except Exception as e:
        return {"error": str(e)}


def output(data) -> None:
    """Print JSON to stdout."""
    print(json.dumps(data, indent=2))


def die(msg: str) -> None:
    print(json.dumps({"error": msg}), file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_search(args):
    url = f"{EODHD_API_BASE}/search/{urllib.parse.quote(args.query, safe='')}?fmt=json&limit={args.limit}"
    if args.exchange:
        url += f"&exchange={urllib.parse.quote(args.exchange)}"
    if args.type:
        url += f"&type={urllib.parse.quote(args.type)}"
    if args.bonds_only:
        url += "&bonds_only=1"
    output(api_get(url))


def cmd_fundamentals(args):
    ticker = args.ticker
    if "." not in ticker:
        die("Ticker must be in SYMBOL.EXCHANGE format (e.g. AAPL.US)")

    # Detect asset type via General
    general = api_get(f"{EODHD_API_BASE}/fundamentals/{ticker}?fmt=json&filter=General")
    if not isinstance(general, dict) or "Type" not in general:
        die(f"Failed to get General section for {ticker}")

    asset_type = str(general.get("Type", "")).strip().lower()

    # Determine sections
    if args.sections:
        chosen = [s.strip() for s in args.sections.split(",")]
    elif asset_type == "common stock":
        chosen = [
            "General",
            "Highlights",
            "Valuation",
            "SharesStats",
            "Technicals",
            "SplitsDividends",
            "AnalystRatings",
            "Holders",
            "InsiderTransactions",
            "outstandingShares",
            "Earnings",
        ]
    elif asset_type == "etf":
        chosen = ["General", "Technicals", "ETF_Data"]
    elif asset_type == "fund":
        chosen = ["General", "MutualFund_Data"]
    else:
        chosen = ["General"]

    assembled = {"General": general}

    # Fetch non-financial sections in bulk
    non_general = [s for s in chosen if s != "General" and s.lower() != "financials"]
    if non_general:
        bulk = api_get(
            f"{EODHD_API_BASE}/fundamentals/{ticker}?fmt=json&filter={','.join(non_general)}"
        )
        if isinstance(bulk, dict) and "error" not in bulk:
            assembled.update(bulk)

    # Financials for Common Stock
    if asset_type == "common stock" and not args.no_financials:
        fin = {}
        for stmt in ("Balance_Sheet", "Cash_Flow", "Income_Statement"):
            fin[stmt] = {}
            for period in ("quarterly", "yearly"):
                block = api_get(
                    f"{EODHD_API_BASE}/fundamentals/{ticker}?fmt=json&filter=Financials::{stmt}::{period}"
                )
                fin[stmt][period] = block
        assembled["Financials"] = fin

    output(assembled)


def cmd_bulk_fundamentals(args):
    url = f"{EODHD_API_BASE}/bulk-fundamentals/{urllib.parse.quote_plus(args.exchange)}?fmt=json"
    if args.symbols:
        url += f"&symbols={urllib.parse.quote_plus(args.symbols)}"
    if args.offset is not None:
        url += f"&offset={args.offset}"
    if args.limit is not None:
        url += f"&limit={args.limit}"
    output(api_get(url))


def cmd_history(args):
    url = f"{EODHD_API_BASE}/eod/{args.ticker}?period={args.period}&order={args.order}&fmt=json"
    if getattr(args, "from"):
        url += f"&from={getattr(args, 'from')}"
    if args.to:
        url += f"&to={args.to}"
    output(api_get(url))


def cmd_price(args):
    url = f"{EODHD_API_BASE}/real-time/{args.ticker}?fmt=json"
    if args.also:
        url += f"&s={args.also}"
    output(api_get(url))


def cmd_us_quotes(args):
    url = f"{EODHD_API_BASE}/us-quote-delayed?s={args.symbols}&fmt=json"
    output(api_get(url))


def cmd_news(args):
    url = f"{EODHD_API_BASE}/news?fmt=json&limit={args.limit}&offset={args.offset}"
    if args.ticker:
        url += f"&s={args.ticker}"
    if args.tag:
        url += f"&t={args.tag}"
    if getattr(args, "from"):
        url += f"&from={getattr(args, 'from')}"
    if args.to:
        url += f"&to={args.to}"
    output(api_get(url))


def cmd_sentiment(args):
    url = f"{EODHD_API_BASE}/sentiments?fmt=json&s={args.symbols}"
    if getattr(args, "from"):
        url += f"&from={getattr(args, 'from')}"
    if args.to:
        url += f"&to={args.to}"
    output(api_get(url))


def cmd_word_weights(args):
    url = f"{EODHD_API_BASE}/news-word-weights?s={args.ticker}&fmt=json"
    if getattr(args, "from"):
        url += f"&filter[date_from]={getattr(args, 'from')}"
    if args.to:
        url += f"&filter[date_to]={args.to}"
    if args.limit is not None:
        url += f"&page[limit]={args.limit}"
    output(api_get(url))


def cmd_exchanges(args):
    output(api_get(f"{EODHD_API_BASE}/exchanges-list/?fmt=json"))


def cmd_exchange_tickers(args):
    url = f"{EODHD_API_BASE}/exchange-symbol-list/{args.exchange}?fmt=json"
    if args.delisted:
        url += "&delisted=1"
    if args.type:
        url += f"&type={args.type}"
    output(api_get(url))


def cmd_exchange_details(args):
    url = f"{EODHD_API_BASE}/exchange-details/{args.exchange}?fmt=json"
    if getattr(args, "from"):
        url += f"&from={getattr(args, 'from')}"
    if args.to:
        url += f"&to={args.to}"
    output(api_get(url))


def cmd_symbol_changes(args):
    url = f"{EODHD_API_BASE}/symbol-change-history?fmt=json"
    if getattr(args, "from"):
        url += f"&from={getattr(args, 'from')}"
    if args.to:
        url += f"&to={args.to}"
    output(api_get(url))


def cmd_user(args):
    output(api_get(f"{EODHD_API_BASE}/user"))


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Fetch financial data from the EODHD API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="command", required=True)

    # search
    s = sub.add_parser("search", help="Search for instruments by name, ticker, or ISIN")
    s.add_argument("query", help="Search query (company name, ticker, or ISIN)")
    s.add_argument(
        "--limit", type=int, default=15, help="Max results (1-500, default 15)"
    )
    s.add_argument("--exchange", help="Exchange code filter (e.g. US, LSE)")
    s.add_argument(
        "--type", help="Instrument type: all, stock, etf, fund, bond, index, crypto"
    )
    s.add_argument("--bonds-only", action="store_true", help="Only return bonds")
    s.set_defaults(func=cmd_search)

    # fundamentals
    s = sub.add_parser("fundamentals", help="Get fundamentals for a ticker")
    s.add_argument("ticker", help="SYMBOL.EXCHANGE (e.g. AAPL.US)")
    s.add_argument(
        "--sections",
        help="Comma-separated sections (e.g. General,Highlights,Valuation)",
    )
    s.add_argument(
        "--no-financials", action="store_true", help="Skip Financials (reduces output)"
    )
    s.set_defaults(func=cmd_fundamentals)

    # bulk-fundamentals
    s = sub.add_parser("bulk-fundamentals", help="Bulk fundamentals for an exchange")
    s.add_argument("exchange", help="Exchange code (e.g. US, NASDAQ, LSE)")
    s.add_argument("--symbols", help="Comma-separated symbols (e.g. AAPL,MSFT,GOOG)")
    s.add_argument("--offset", type=int, help="Pagination offset")
    s.add_argument("--limit", type=int, help="Max symbols (1-500)")
    s.set_defaults(func=cmd_bulk_fundamentals)

    # history
    s = sub.add_parser("history", help="Historical EOD stock prices")
    s.add_argument("ticker", help="SYMBOL.EXCHANGE (e.g. AAPL.US)")
    s.add_argument("--from", dest="from", help="Start date YYYY-MM-DD")
    s.add_argument("--to", help="End date YYYY-MM-DD")
    s.add_argument(
        "--period",
        default="d",
        choices=["d", "w", "m"],
        help="d=daily, w=weekly, m=monthly",
    )
    s.add_argument(
        "--order", default="a", choices=["a", "d"], help="a=ascending, d=descending"
    )
    s.set_defaults(func=cmd_history)

    # price
    s = sub.add_parser("price", help="Live (delayed) stock price quote")
    s.add_argument("ticker", help="SYMBOL.EXCHANGE (e.g. AAPL.US)")
    s.add_argument(
        "--also", help="Additional symbols comma-separated (e.g. MSFT.US,GOOG.US)"
    )
    s.set_defaults(func=cmd_price)

    # us-quotes
    s = sub.add_parser("us-quotes", help="US extended-hours delayed quotes")
    s.add_argument("symbols", help="Comma-separated tickers (e.g. AAPL.US,TSLA.US)")
    s.set_defaults(func=cmd_us_quotes)

    # news
    s = sub.add_parser("news", help="Financial news articles")
    s.add_argument("ticker", nargs="?", help="SYMBOL.EXCHANGE (e.g. AAPL.US)")
    s.add_argument("--tag", help="Topic tag (e.g. technology)")
    s.add_argument("--from", dest="from", help="Start date YYYY-MM-DD")
    s.add_argument("--to", help="End date YYYY-MM-DD")
    s.add_argument(
        "--limit", type=int, default=50, help="Number of articles (1-1000, default 50)"
    )
    s.add_argument("--offset", type=int, default=0, help="Pagination offset")
    s.set_defaults(func=cmd_news)

    # sentiment
    s = sub.add_parser("sentiment", help="Sentiment scores for tickers")
    s.add_argument("symbols", help="Comma-separated tickers (e.g. AAPL.US,BTC-USD.CC)")
    s.add_argument("--from", dest="from", help="Start date YYYY-MM-DD")
    s.add_argument("--to", help="End date YYYY-MM-DD")
    s.set_defaults(func=cmd_sentiment)

    # word-weights
    s = sub.add_parser("word-weights", help="News word frequency/weights")
    s.add_argument("ticker", help="SYMBOL.EXCHANGE (e.g. AAPL.US)")
    s.add_argument("--from", dest="from", help="Start date YYYY-MM-DD")
    s.add_argument("--to", help="End date YYYY-MM-DD")
    s.add_argument("--limit", type=int, help="Number of top words")
    s.set_defaults(func=cmd_word_weights)

    # exchanges
    s = sub.add_parser("exchanges", help="List all available exchanges")
    s.set_defaults(func=cmd_exchanges)

    # exchange-tickers
    s = sub.add_parser("exchange-tickers", help="List tickers on an exchange")
    s.add_argument("exchange", help="Exchange code (e.g. US, LSE)")
    s.add_argument("--delisted", action="store_true", help="Include delisted tickers")
    s.add_argument(
        "--type", help="Filter: common_stock, preferred_stock, stock, etf, fund"
    )
    s.set_defaults(func=cmd_exchange_tickers)

    # exchange-details
    s = sub.add_parser(
        "exchange-details", help="Exchange metadata, trading hours, holidays"
    )
    s.add_argument("exchange", help="Exchange code (e.g. US, LSE)")
    s.add_argument("--from", dest="from", help="Holiday filter start YYYY-MM-DD")
    s.add_argument("--to", help="Holiday filter end YYYY-MM-DD")
    s.set_defaults(func=cmd_exchange_details)

    # symbol-changes
    s = sub.add_parser("symbol-changes", help="Ticker symbol change history (US only)")
    s.add_argument("--from", dest="from", help="Start date YYYY-MM-DD")
    s.add_argument("--to", help="End date YYYY-MM-DD")
    s.set_defaults(func=cmd_symbol_changes)

    # user
    s = sub.add_parser("user", help="API account details and usage")
    s.set_defaults(func=cmd_user)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
