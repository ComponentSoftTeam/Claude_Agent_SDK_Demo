#!/usr/bin/env python3
"""Fetch key country-level statistics from the World Bank API.

Usage:
    python worldbank_country_info.py GBR
    python worldbank_country_info.py GBR FIN USA DEU
    python worldbank_country_info.py GBR --year 2023
    python worldbank_country_info.py GBR FIN --json

No authentication required. All data is public.
"""

import argparse
import json
import urllib.error
import urllib.request

BASE_URL = "https://api.worldbank.org/v2"

INDICATORS = {
    "area_km2": "AG.SRF.TOTL.K2",
    "population": "SP.POP.TOTL",
    "gdp_nominal_usd": "NY.GDP.MKTP.CD",
    "gdp_ppp_intl": "NY.GDP.MKTP.PP.CD",
    "gdp_per_capita_usd": "NY.GDP.PCAP.CD",
    "gdp_per_capita_ppp": "NY.GDP.PCAP.PP.CD",
}


def fetch_indicator(
    country_iso3: str, indicator_code: str, year: int | None = None
) -> dict:
    """Fetch a single indicator for a country. Returns the most recent non-null value."""
    if year:
        date_param = str(year)
    else:
        date_param = "2018:2025"

    url = (
        f"{BASE_URL}/country/{country_iso3}/indicator/{indicator_code}"
        f"?format=json&date={date_param}&per_page=20"
    )

    req = urllib.request.Request(url, headers={"User-Agent": "country-info-tool/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())

    if not isinstance(data, list) or len(data) < 2 or not data[1]:
        return {"year": None, "value": None}

    # Records come in descending year order; pick first non-null
    for record in data[1]:
        if record.get("value") is not None:
            return {"year": record["date"], "value": record["value"]}

    return {"year": None, "value": None}


def fetch_country(country_iso3: str, year: int | None = None) -> dict:
    """Fetch all indicators for a single country."""
    result = {"country_iso3": country_iso3.upper()}

    for key, indicator_code in INDICATORS.items():
        try:
            data = fetch_indicator(country_iso3, indicator_code, year)
            result[key] = data["value"]
            result[f"{key}_year"] = data["year"]
        except (urllib.error.URLError, json.JSONDecodeError, KeyError) as e:
            result[key] = None
            result[f"{key}_year"] = None
            result[f"{key}_error"] = str(e)

    return result


def format_number(value, decimals=0):
    if value is None:
        return "N/A"
    if abs(value) >= 1e12:
        return f"${value/1e12:,.{decimals}f}T"
    if abs(value) >= 1e9:
        return f"${value/1e9:,.{decimals}f}B"
    if abs(value) >= 1e6:
        return f"{value/1e6:,.{decimals}f}M"
    return f"{value:,.{decimals}f}"


def print_table(results: list[dict]):
    """Print results as a human-readable table."""
    for r in results:
        print(f"\n{'='*50}")
        print(f"  {r['country_iso3']}")
        print(f"{'='*50}")
        print(
            f"  Area:              {format_number(r.get('area_km2'), 0).replace('$','')} km²  ({r.get('area_km2_year', '?')})"
        )
        print(
            f"  Population:        {format_number(r.get('population'), 0).replace('$','')}  ({r.get('population_year', '?')})"
        )
        print(
            f"  GDP (nominal):     {format_number(r.get('gdp_nominal_usd'), 1)}  ({r.get('gdp_nominal_usd_year', '?')})"
        )
        print(
            f"  GDP (PPP):         {format_number(r.get('gdp_ppp_intl'), 1)}  ({r.get('gdp_ppp_intl_year', '?')})"
        )
        print(
            f"  GDP/capita:        {format_number(r.get('gdp_per_capita_usd'), 0)}  ({r.get('gdp_per_capita_usd_year', '?')})"
        )
        print(
            f"  GDP/capita (PPP):  {format_number(r.get('gdp_per_capita_ppp'), 0)}  ({r.get('gdp_per_capita_ppp_year', '?')})"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Fetch country statistics from World Bank API"
    )
    parser.add_argument(
        "countries", nargs="+", help="ISO3 country codes (e.g. GBR FIN DEU)"
    )
    parser.add_argument(
        "--year",
        type=int,
        default=None,
        help="Specific year (default: most recent available)",
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    results = []
    for code in args.countries:
        results.append(fetch_country(code, args.year))

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_table(results)


if __name__ == "__main__":
    main()
