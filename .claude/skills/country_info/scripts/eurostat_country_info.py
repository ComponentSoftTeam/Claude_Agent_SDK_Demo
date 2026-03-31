#!/usr/bin/env python3
"""Fetch key country-level statistics from the Eurostat SDMX REST API.

Usage:
    python eurostat_country_info.py SK
    python eurostat_country_info.py DE FR HU
    python eurostat_country_info.py DE --json

Covers EU-27, EFTA, and EU candidate countries. No authentication required.
"""

import argparse
import json
import urllib.error
import urllib.request

BASE_URL = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data"

# Each entry: (dataset_id, path_template with {geo} placeholder)
# Dimension orders discovered from dataset metadata:
#   DEMO_PJAN:  freq.unit.age.sex.geo
#   REG_AREA3:  freq.landuse.unit.geo  (unit left empty = all)
#   NAMA_10_GDP: freq.unit.na_item.geo
#   NAMA_10_PC:  freq.unit.na_item.geo
#   SDG_10_10:   freq.indic_ppp.ppp_cat18.unit.geo
QUERIES = {
    "area_km2": ("REG_AREA3", "A.L0008..{geo}"),
    "population": ("DEMO_PJAN", "A.NR.TOTAL.T.{geo}"),
    "gdp_nominal_meur": ("NAMA_10_GDP", "A.CP_MEUR.B1GQ.{geo}"),
    "gdp_per_capita_eur": ("NAMA_10_PC", "A.CP_EUR_HAB.B1GQ.{geo}"),
    "gdp_per_capita_ppp": ("SDG_10_10", "A.EXP_PPS_EU27_2020_HAB.GDP.PC.{geo}"),
}

# ISO2 codes accepted by Eurostat (subset — any valid Eurostat geo code works)
KNOWN_CODES = {
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "EL",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",  # EU-27
    "CH",
    "NO",
    "IS",
    "LI",  # EFTA
    "TR",
    "RS",
    "ME",
    "MK",
    "AL",
    "BA",  # Candidates
    "UK",  # Historic (pre-2020 data only)
}


def fetch_indicator(geo: str, dataset_id: str, path: str) -> dict:
    """Fetch a single indicator. Returns most recent non-null value and year."""
    url = f"{BASE_URL}/{dataset_id}/{path}?format=JSON&lastNObservations=1"
    req = urllib.request.Request(url, headers={"User-Agent": "country-info-tool/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())

    if "error" in data:
        return {
            "year": None,
            "value": None,
            "error": data["error"][0].get("label", "Unknown"),
        }

    vals = data.get("value", {})
    if not vals:
        return {"year": None, "value": None}

    time_idx = data["dimension"]["time"]["category"]["index"]
    # Walk from most recent year backward to find a non-null value
    for year in sorted(time_idx, key=time_idx.get, reverse=True):
        idx_str = str(time_idx[year])
        if idx_str in vals and vals[idx_str] is not None:
            return {"year": year, "value": vals[idx_str]}

    return {"year": None, "value": None}


def fetch_country(geo: str) -> dict:
    """Fetch all indicators for a single country."""
    geo = geo.upper()
    result = {"country_geo": geo}

    # Try to get country name from the population query response
    try:
        url = f"{BASE_URL}/DEMO_PJAN/A.NR.TOTAL.T.{geo}?format=JSON&lastNObservations=1"
        req = urllib.request.Request(
            url, headers={"User-Agent": "country-info-tool/1.0"}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
        labels = (
            data.get("dimension", {})
            .get("geo", {})
            .get("category", {})
            .get("label", {})
        )
        result["country_name"] = labels.get(geo, geo)

        # Extract population from this response directly
        vals = data.get("value", {})
        time_idx = data["dimension"]["time"]["category"]["index"]
        for year in sorted(time_idx, key=time_idx.get, reverse=True):
            idx_str = str(time_idx[year])
            if idx_str in vals and vals[idx_str] is not None:
                result["population"] = vals[idx_str]
                result["population_year"] = year
                break
        else:
            result["population"] = None
            result["population_year"] = None
    except Exception as e:
        result["country_name"] = geo
        result["population"] = None
        result["population_year"] = None
        result["population_error"] = str(e)

    # Fetch remaining indicators (skip population, already fetched)
    for key, (dataset_id, path_tmpl) in QUERIES.items():
        if key == "population":
            continue
        path = path_tmpl.format(geo=geo)
        try:
            data = fetch_indicator(geo, dataset_id, path)
            result[key] = data["value"]
            result[f"{key}_year"] = data["year"]
            if "error" in data:
                result[f"{key}_error"] = data["error"]
        except (urllib.error.URLError, json.JSONDecodeError, KeyError) as e:
            result[key] = None
            result[f"{key}_year"] = None
            result[f"{key}_error"] = str(e)

    # Compute GDP in PPP = population × GDP/capita PPP
    pop = result.get("population")
    ppp_cap = result.get("gdp_per_capita_ppp")
    if pop and ppp_cap:
        result["gdp_ppp_computed"] = pop * ppp_cap
        result["gdp_ppp_computed_note"] = "population × GDP/capita PPP"
    else:
        result["gdp_ppp_computed"] = None

    return result


def format_number(value, unit="", decimals=0):
    if value is None:
        return "N/A"
    if abs(value) >= 1e12:
        return f"{unit}{value/1e12:,.{decimals}f}T"
    if abs(value) >= 1e9:
        return f"{unit}{value/1e9:,.{decimals}f}B"
    if abs(value) >= 1e6:
        return f"{unit}{value/1e6:,.{decimals}f}M"
    return f"{unit}{value:,.{decimals}f}"


def format_meur(value):
    """Format a value that is already in million EUR."""
    if value is None:
        return "N/A"
    if value >= 1e6:
        return f"€{value/1e6:,.1f}T"
    if value >= 1e3:
        return f"€{value/1e3:,.1f}B"
    return f"€{value:,.1f}M"


def print_table(results: list[dict]):
    """Print results as a human-readable table."""
    for r in results:
        name = r.get("country_name", r["country_geo"])
        print(f"\n{'='*50}")
        print(f"  {name} ({r['country_geo']})")
        print(f"{'='*50}")
        print(
            f"  Area:              {format_number(r.get('area_km2'), '', 0)} km²  ({r.get('area_km2_year', '?')})"
        )
        print(
            f"  Population:        {format_number(r.get('population'), '', 0)}  ({r.get('population_year', '?')})"
        )
        print(
            f"  GDP (nominal):     {format_meur(r.get('gdp_nominal_meur'))} EUR  ({r.get('gdp_nominal_meur_year', '?')})"
        )
        print(
            f"  GDP (PPP):         {format_number(r.get('gdp_ppp_computed'), '', 1)} PPS  ({r.get('gdp_per_capita_ppp_year', '?')})"
        )
        print(
            f"  GDP/capita:        €{format_number(r.get('gdp_per_capita_eur'), '', 0)}  ({r.get('gdp_per_capita_eur_year', '?')})"
        )
        print(
            f"  GDP/capita (PPP):  {format_number(r.get('gdp_per_capita_ppp'), '', 0)} PPS  ({r.get('gdp_per_capita_ppp_year', '?')})"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Fetch country statistics from Eurostat SDMX API"
    )
    parser.add_argument(
        "countries", nargs="+", help="ISO2 country codes (e.g. SK DE FR)"
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    results = []
    for code in args.countries:
        results.append(fetch_country(code))

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_table(results)


if __name__ == "__main__":
    main()
