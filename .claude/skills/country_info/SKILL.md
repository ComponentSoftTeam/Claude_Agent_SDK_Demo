---
name: country_info
description: Guide for fetching key country-level statistics (area, population, GDP, GDP in PPP, GDP per capita, GDP per capita in PPP) about ANY country in the world. Use this skill whenever the user asks about a country's economy, economic indicators, population, area, GDP, purchasing power, or wants to compare countries — regardless of which country or region is mentioned. This includes questions like "tell me about the economy of X", "what do you know about X's economy", "compare GDP of X and Y", or any mention of country-level economic data. For EU/EFTA/candidate countries, use the Eurostat script (Source 1). For all other countries (e.g. USA, Japan, Qatar, UK), use the World Bank script (Source 2). IMPORTANT: Always invoke this skill and fetch live data — never answer country economy questions from training knowledge alone.
---

# Country Info Skill

**MANDATORY**: This skill MUST be invoked whenever the user asks about the economy of ANY country — even general questions like "what do you know about X's economy". Never answer country economy questions from training knowledge alone. Always fetch live data using the appropriate source below, then supplement with contextual analysis.

This skill retrieves key country-level statistics from public statistical databases via MCP servers.

## Source 1: Eurostat (EU + EFTA + candidate countries)

**Preferred method**: Use the Eurostat extraction script (no MCP server needed):

### Script Location

`.claude/skills/country_info/scripts/eurostat_country_info.py`

### Usage

Run via Bash tool:

```bash
# Single country (human-readable table)
python .claude/skills/country_info/scripts/eurostat_country_info.py SK

# Multiple countries
python .claude/skills/country_info/scripts/eurostat_country_info.py DE FR HU NO

# JSON output (for programmatic use)
python .claude/skills/country_info/scripts/eurostat_country_info.py SK --json
```

Uses **ISO 3166-1 alpha-2** codes (e.g. DE, FR, SK, NO). Greece uses `EL` (not `GR`).

### Indicators Retrieved

| Metric | Eurostat Dataset | Unit |
|--------|-----------------|------|
| Area | `REG_AREA3` | km² |
| Population | `DEMO_PJAN` | persons |
| GDP (nominal) | `NAMA_10_GDP` | million EUR |
| GDP per capita | `NAMA_10_PC` | EUR per capita |
| GDP per capita (PPP) | `SDG_10_10` | PPS per capita |
| GDP in PPP (computed) | population × GDP/capita PPP | PPS |

### JSON Output Format

```json
[
  {
    "country_geo": "SK",
    "country_name": "Slovakia",
    "area_km2": 48702,
    "area_km2_year": "2026",
    "population": 5419451,
    "population_year": "2025",
    "gdp_nominal_meur": 136754.3,
    "gdp_nominal_meur_year": "2025",
    "gdp_per_capita_eur": 25060,
    "gdp_per_capita_eur_year": "2025",
    "gdp_per_capita_ppp": 29800,
    "gdp_per_capita_ppp_year": "2024",
    "gdp_ppp_computed": 161499639800,
    "gdp_ppp_computed_note": "population × GDP/capita PPP"
  }
]
```

### Fallback: Eurostat MCP server

If the script is unavailable, use the `eurostat` MCP server tools (prefixed `mcp__eurostat__`). See the MCP query patterns below.

---

## Eurostat Country Codes (GEO dimension)

Use ISO 2-letter codes in the `GEO` filter:

### EU-27 Member States

| Country | Code | | Country | Code |
|---------|------|-|---------|------|
| Austria | AT | | Italy | IT |
| Belgium | BE | | Latvia | LV |
| Bulgaria | BG | | Lithuania | LT |
| Croatia | HR | | Luxembourg | LU |
| Cyprus | CY | | Malta | MT |
| Czechia | CZ | | Netherlands | NL |
| Denmark | DK | | Poland | PL |
| Estonia | EE | | Portugal | PT |
| Finland | FI | | Romania | RO |
| France | FR | | Slovakia | SK |
| Germany | DE | | Slovenia | SI |
| Greece | EL | | Spain | ES |
| Hungary | HU | | Sweden | SE |
| Ireland | IE | | EU-27 aggregate | EU27_2020 |

### EFTA Countries (fresh data, 2025)

| Country | Code |
|---------|------|
| Switzerland | CH |
| Norway | NO |
| Iceland | IS |
| Liechtenstein | LI |

### EU Candidate Countries (fresh data, 2025)

| Country | Code |
|---------|------|
| Türkiye | TR |
| Serbia | RS |
| Montenegro | ME |
| North Macedonia | MK |
| Albania | AL |
| Bosnia and Herzegovina | BA |

**IMPORTANT**: Greece uses `EL` (not `GR`) in Eurostat.

**NOTE on UK**: Eurostat has UK data only up to **2019-2020** (post-Brexit cutoff). Use World Bank (Source 2) for current UK data. Exception: `SDG_10_10` still has UK PPP index data (2024).

---

## Datasets and Query Patterns

### 1. Area (km²)

**Dataset**: `REG_AREA3` (Area by NUTS 3 region)

```
mcp__eurostat__query_eurostat_data(
  dataset_id="REG_AREA3",
  filters="LANDUSE=L0008&GEO=<CODE>",
  last_n_observations=1
)
```

- `L0008` = total land area
- Filtering by a 2-letter country code (NUTS 0) gives the country total

### 2. Population

**Dataset**: `DEMO_PJAN` (Population on 1 January by age and sex)

```
mcp__eurostat__query_eurostat_data(
  dataset_id="DEMO_PJAN",
  filters="SEX=T&AGE=TOTAL&GEO=<CODE>",
  last_n_observations=1
)
```

- `SEX=T` = total (both sexes)
- `AGE=TOTAL` = all ages combined

### 3. Nominal GDP (current prices, million EUR)

**Dataset**: `NAMA_10_GDP`

```
mcp__eurostat__query_eurostat_data(
  dataset_id="NAMA_10_GDP",
  filters="UNIT=CP_MEUR&NA_ITEM=B1GQ&GEO=<CODE>",
  last_n_observations=1
)
```

- `CP_MEUR` = current prices, million euro
- `B1GQ` = GDP at market prices

### 4. GDP per capita, nominal (EUR per capita)

**Dataset**: `NAMA_10_PC`

```
mcp__eurostat__query_eurostat_data(
  dataset_id="NAMA_10_PC",
  filters="UNIT=CP_EUR_HAB&NA_ITEM=B1GQ&GEO=<CODE>",
  last_n_observations=1
)
```

- `CP_EUR_HAB` = current prices, euro per capita

### 5. GDP per capita in PPP (Purchasing Power Standard)

**Dataset**: `SDG_10_10` (Purchasing power adjusted GDP per capita)

```
mcp__eurostat__query_eurostat_data(
  dataset_id="SDG_10_10",
  filters="GEO=<CODE>",
  last_n_observations=1
)
```

This returns TWO rows per country:
- `EXP_PPS_EU27_2020_HAB` = **absolute value** in PPS per capita (e.g. 39,200)
- `VI_PPS_EU27_2020_HAB` = **index** where EU27=100 (e.g. 98)

Use the `EXP_PPS_EU27_2020_HAB` row for GDP/capita in PPP.

### 6. Total GDP in PPP

**Not directly available** as a single dataset with unit `CP_PPPS` (the MCP server does not support this unit filter reliably).

**Workaround**: Compute from population and GDP/capita in PPP:
```
GDP_PPP = Population × GDP_per_capita_PPP
```

---

## Critical Query Gotchas

1. **Always put GEO inside `filters`**, not in the `geo` parameter. The `filters` approach returns properly filtered, labeled CSV. The `geo` parameter often returns all countries.

2. **Use `last_n_observations=1`** to get the most recent year only. Without it, you get the full time series.

3. **PPP unit codes (`CP_PPPS`, `CP_PPS_HAB`) do not work** on `NAMA_10_GDP` / `NAMA_10_PC` via this MCP server. Always use `SDG_10_10` for PPP-adjusted per-capita figures instead.

4. **Multiple countries**: Separate codes with `+` in the filter value, e.g. `GEO=DE+FR+HU`. However, this sometimes causes the filter to be ignored and returns all countries. For reliable results, **query one country at a time**.

5. **Data freshness**: GDP and population data is typically provisional (`p` flag) for the most recent year. Area data may show a future year (e.g. 2026) as Eurostat pre-publishes geographic data.

---

## Example: Full Country Profile for France

Query all 5 datasets with `GEO=FR`:

| Indicator | Dataset | Filters | Expected result |
|-----------|---------|---------|-----------------|
| Area | `REG_AREA3` | `LANDUSE=L0008&GEO=FR` | 633,886 km² |
| Population | `DEMO_PJAN` | `SEX=T&AGE=TOTAL&GEO=FR` | ~68.9M (2025) |
| Nominal GDP | `NAMA_10_GDP` | `UNIT=CP_MEUR&NA_ITEM=B1GQ&GEO=FR` | ~2,979,085 M EUR (2025) |
| GDP/capita | `NAMA_10_PC` | `UNIT=CP_EUR_HAB&NA_ITEM=B1GQ&GEO=FR` | ~43,350 EUR (2025) |
| GDP/capita PPP | `SDG_10_10` | `GEO=FR` | ~39,200 PPS (2024) |

GDP in PPP (computed): 68,882,600 × 39,200 = ~2,700 billion PPS

---

## Useful Discovery Tools

- `mcp__eurostat__search_datasets(query="...")` — find dataset IDs by keyword
- `mcp__eurostat__get_dataset_info(dataset_id="...")` — inspect dimensions
- `mcp__eurostat__get_available_values(dataset_id="...", dimension="...")` — list valid filter codes
- `mcp__eurostat__list_popular_datasets()` — curated list by category

---

## Source 2: World Bank API (non-EU countries)

For countries **not in the EU** (e.g. UK, USA, Japan, China) or as a **fallback** when Eurostat data is unavailable, use the World Bank extraction script.

### Script Location

`.claude/skills/country_info/scripts/worldbank_country_info.py`

### Usage

Run via Bash tool:

```bash
# Single country (human-readable table)
python .claude/skills/country_info/scripts/worldbank_country_info.py GBR

# Multiple countries
python .claude/skills/country_info/scripts/worldbank_country_info.py GBR USA JPN

# JSON output (for programmatic use)
python .claude/skills/country_info/scripts/worldbank_country_info.py GBR --json

# Specific year
python .claude/skills/country_info/scripts/worldbank_country_info.py GBR --year 2023
```

### Country Codes

Uses **ISO 3166-1 alpha-3** codes:

| Country | Code | | Country | Code |
|---------|------|-|---------|------|
| United Kingdom | GBR | | United States | USA |
| Japan | JPN | | China | CHN |
| Canada | CAN | | Australia | AUS |
| Switzerland | CHE | | Norway | NOR |
| South Korea | KOR | | Brazil | BRA |
| India | IND | | Turkey | TUR |

Full list: any valid ISO3 code works.

### Indicators Retrieved

| Metric | World Bank Indicator | Unit |
|--------|---------------------|------|
| Area | `AG.SRF.TOTL.K2` | sq km |
| Population | `SP.POP.TOTL` | persons |
| GDP (nominal) | `NY.GDP.MKTP.CD` | current USD |
| GDP (PPP) | `NY.GDP.MKTP.PP.CD` | current international $ |
| GDP per capita | `NY.GDP.PCAP.CD` | current USD |
| GDP per capita (PPP) | `NY.GDP.PCAP.PP.CD` | current international $ |

### Data Freshness

- Economic indicators (GDP, population): typically available for the **prior year** (i.e. 2024 data available in early 2025)
- Area: lags by 1-2 years
- The script automatically picks the **most recent non-null** value within 2018-2025
- No authentication required — the API is fully public

### JSON Output Format

```json
[
  {
    "country_iso3": "GBR",
    "area_km2": 243610,
    "area_km2_year": "2023",
    "population": 69226000,
    "population_year": "2024",
    "gdp_nominal_usd": 3686033044482.13,
    "gdp_nominal_usd_year": "2024",
    "gdp_ppp_intl": 4292669008496.52,
    "gdp_ppp_intl_year": "2024",
    "gdp_per_capita_usd": 53246.37,
    "gdp_per_capita_usd_year": "2024",
    "gdp_per_capita_ppp": 62009.49,
    "gdp_per_capita_ppp_year": "2024"
  }
]
```

---

## When to Use Which Source

| Country | Source | Notes |
|---------|--------|-------|
| EU-27 member state | **Eurostat** (Source 1) | Native EUR values, PPP in PPS, most authoritative |
| EFTA (CH, NO, IS, LI) | **Eurostat** (Source 1) | Fresh 2025 data, same quality as EU members |
| EU candidates (TR, RS, ME, MK, AL, BA) | **Eurostat** (Source 1) | Fresh 2025 data for population & GDP; area may have gaps |
| United Kingdom | **World Bank** (Source 2) | Eurostat UK data stopped at 2019-2020 (Brexit). Exception: `SDG_10_10` has UK PPP index through 2024 |
| Any other non-European country | **World Bank** (Source 2) | Global coverage, USD-denominated |
| Cross-region USD comparison | **World Bank** (Source 2) | When you need all countries in the same currency (USD) |

---

## Report Synthesis and Display (MANDATORY)

After fetching data from the appropriate source(s), you MUST synthesize the findings into a comprehensive country economy report and display it on screen. This step is automatic — do not ask the user for permission.

**CRITICAL — The on-screen report IS the report that will be exported to files. They are the same document.** Do NOT summarize on screen and write a longer version to the file. The on-screen text and any exported files must contain identical content. The report must be at least 1000 words.

### Required report sections (ALL mandatory, ALL with full detail)

Your report MUST contain every applicable section with complete data — not summaries, not bullet-point overviews, but the actual detailed findings:

1. **Country Overview** — official name, capital, region, area (km²), population, population density
2. **GDP & Economic Output** — nominal GDP (with currency and year), GDP in PPP (with year), GDP growth trend if multiple years requested
3. **Per Capita Indicators** — GDP per capita (nominal), GDP per capita in PPP, comparison to regional averages or EU27 average where applicable
4. **Economic Structure & Context** — key industries, major trading partners, economic model (e.g. oil-dependent, export-driven, services-based), membership in economic blocs (EU, EFTA, GCC, ASEAN, etc.)
5. **Recent Economic Developments** — current economic situation, inflation trends, employment, notable reforms or challenges (from training knowledge, clearly labelled as context)
6. **Comparative Position** — how the country ranks among its regional peers on GDP, GDP per capita, and PPP metrics

If any section has no data (e.g., a metric unavailable from the API), state that explicitly — do not silently skip the section.

### Workflow

1. **Display the FULL report on screen**: Write out the complete report with ALL sections above as your response text. This is the primary deliverable the user sees.

2. **Create output directory** via Bash:
   ```
   mkdir -p /tmp/reports/{session_id}/
   ```
   Use a unique session identifier (e.g. a short hash or timestamp) for `{session_id}`.

3. **Save the EXACT same report as Markdown** to `/tmp/reports/{session_id}/country_report.md` using the Write tool. Copy the report you just displayed — same sections, same data, same length.

---

## Export Format Prompt

After displaying the report and saving the Markdown file, ask the user:

> "Would you like to export the report? I can generate a PDF, a Word document (docx), a slide deck (pptx), and/or a spreadsheet (xlsx)."

Wait for the user's response. The user may request any combination or none:
- If the user wants **pdf**: proceed to PDF Generation.
- If the user wants **docx**: proceed to DOCX Generation.
- If the user wants **pptx**: proceed to PPTX Generation.
- If the user wants **xlsx**: proceed to XLSX Generation.
- **CRITICAL — Generate files ONE AT A TIME, sequentially (PDF → DOCX → PPTX → XLSX), never in parallel.** Parallel generation overloads memory and crashes the process. Complete each step fully (write script → run → verify output → let the app display the download icon) before starting the next one. Skip steps not requested.
- After each file is successfully generated, **pause and confirm** to the user that the file is ready for download before proceeding to the next format. This ensures the download icon appears on screen immediately.
- If the user says **no** (or any negative response): end the workflow normally.

---

## PDF Generation (only if user confirms)

Generate a professional PDF version of the country report using weasyprint.

### Workflow

1. **Write a Python conversion script** to `/tmp/reports/{session_id}/convert_to_pdf.py` using the Write tool. The script should:
   - Read `/tmp/reports/{session_id}/country_report.md`
   - Convert Markdown to HTML using the `markdown` library (with `tables` and `fenced_code` extensions)
   - Wrap the HTML in a styled template with professional formatting:
     - Font family: Liberation Sans, sans-serif
     - Margins: 2cm
     - Headings styled with color and spacing
     - Tables with borders and alternating row colors
   - Convert the HTML to PDF using `weasyprint.HTML(string=html).write_pdf(output_path)`
   - Output file: `/tmp/reports/{session_id}/country_report.pdf`
   - Print the output path on success

   Example script structure:
   ```python
   import markdown
   from weasyprint import HTML

   input_path = "/tmp/reports/{session_id}/country_report.md"
   output_path = "/tmp/reports/{session_id}/country_report.pdf"

   with open(input_path) as f:
       md_content = f.read()

   html_body = markdown.markdown(md_content, extensions=["tables", "fenced_code"])
   styled_html = f"""<!DOCTYPE html>
   <html><head><style>
   body {{ font-family: 'Liberation Sans', sans-serif; margin: 2cm; line-height: 1.6; }}
   h1 {{ color: #1a1a2e; border-bottom: 2px solid #16213e; padding-bottom: 0.3em; }}
   h2 {{ color: #16213e; margin-top: 1.5em; }}
   h3 {{ color: #0f3460; }}
   table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
   th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
   th {{ background-color: #16213e; color: white; }}
   tr:nth-child(even) {{ background-color: #f2f2f2; }}
   </style></head><body>{html_body}</body></html>"""

   HTML(string=styled_html).write_pdf(output_path)
   print(output_path)
   ```

2. **Run the script** via Bash:
   ```
   python /tmp/reports/{session_id}/convert_to_pdf.py
   ```

3. **Verify success**: If the script succeeds and prints the PDF path, tell the user: "The PDF report is ready for download." The app will automatically detect the PDF and show a download link.

4. **Handle failure**: If the script fails or the PDF file does not exist, tell the user: "The PDF report could not be generated, but the on-screen report above remains available." Do NOT retry more than once.

---

## DOCX Word Document Generation (only if user confirms)

Generate a professional Word document version of the country report using the `docx` npm package (docx-js). Follow the docx skill instructions for docx-js usage patterns.

### Workflow

1. **Write a Node.js script** to `/tmp/reports/{session_id}/create_docx.js` using the Write tool. The script should use the globally installed `docx` package. Structure the document with:

   - **Title page**: Country name, "Economy Report", date
   - **Table of Contents**: Auto-generated from headings
   - **All report sections** from the on-screen report, with tables for numeric data

   **Important**: Populate every section with actual data from the research. Do NOT use placeholder text. Use:
   - `HeadingLevel.HEADING_1` for main sections
   - `HeadingLevel.HEADING_2` for subsections
   - `Table` with styled headers for economic data
   - Consistent styling matching the PDF (colors: #1a1a2e for headings, #16213e for subheadings)

2. **Run the script** via Bash:
   ```
   node /tmp/reports/{session_id}/create_docx.js
   ```

3. **Validate the output** via Bash:
   ```
   python .claude/skills/docx/scripts/office/validate.py /tmp/reports/{session_id}/country_report.docx
   ```
   If validation fails, unpack, fix, and repack following the docx skill instructions.

4. **Verify success**: If the script prints the DOCX path, tell the user: "The Word document is ready for download." The app will automatically detect the DOCX and show a download link.

5. **Handle failure**: If the script fails or the DOCX file does not exist, tell the user: "The Word document could not be generated, but the on-screen report and any previously generated files remain available." Do NOT retry more than once.

---

## PPTX Slide Deck Generation (only if user confirms)

Generate a professional slide deck summarizing the country economy report using PptxGenJS (Node.js). Follow the pptx skill instructions for PptxGenJS usage patterns.

### Workflow

1. **Write a Node.js script** to `/tmp/reports/{session_id}/create_deck.js` using the Write tool. The script should use the globally installed `pptxgenjs` package. Structure the deck as follows:

   **Slide structure (6–10 slides total):**
   - **Slide 1**: Title slide — Country name, "Economy Report", date
   - **Slide 2**: Country Overview — area, population, capital, region
   - **Slide 3**: GDP & Economic Output — nominal GDP, GDP in PPP, key figures in a table
   - **Slide 4**: Per Capita Indicators — GDP per capita nominal and PPP, regional comparison
   - **Slide 5–6**: Economic Structure & Context — key industries, trading partners, economic model
   - **Slide 7–8**: Recent Developments — current situation, trends, reforms
   - **Slide 9–10**: Comparative Position — regional ranking charts or tables

   **Important**: Populate every slide with actual data from the research. Do NOT use placeholder text. Each slide should have:
   - A clear title
   - Bullet points, tables, or key metrics from the research
   - Consistent styling (font: Arial, colors: #1a1a2e for headings, #333333 for body)

2. **Run the script** via Bash:
   ```
   node /tmp/reports/{session_id}/create_deck.js
   ```

3. **Verify success**: If the script prints the PPTX path, tell the user: "The slide deck is ready for download." The app will automatically detect the PPTX and show a download link.

4. **Handle failure**: If the script fails or the PPTX file does not exist, tell the user: "The slide deck could not be generated, but the on-screen report and any previously generated files remain available." Do NOT retry more than once.

---

## XLSX Spreadsheet Generation (only if user confirms)

Generate an Excel spreadsheet containing all tables from the country economy report using the xlsx agent skill. This gives the user structured, filterable data they can work with in Excel or Google Sheets.

### Workflow

1. **Invoke the xlsx skill** to create `/tmp/reports/{session_id}/country_tables.xlsx`. The spreadsheet should contain the following worksheets, each corresponding to a table from the report:

   **Worksheet structure:**
   - **Sheet 1 — "Key Indicators"**: Area (km²), population, population density, capital, region — one metric per row with value and year columns
   - **Sheet 2 — "GDP & Economic Output"**: Nominal GDP, GDP in PPP, GDP growth (if multi-year) — metric, value, currency/unit, and year columns
   - **Sheet 3 — "Per Capita Indicators"**: GDP per capita (nominal), GDP per capita (PPP), comparison to EU27/regional average — metric, value, currency/unit, and year columns
   - **Sheet 4 — "Comparative Position"**: Regional peer comparison table — country, GDP, GDP per capita, GDP per capita PPP columns (one row per peer country, if comparison data was gathered)

   **Important**: Populate every sheet with actual data from the research. Do NOT use placeholder data. Omit sheets for sections where no tabular data was produced (e.g., skip "Comparative Position" if only one country was queried with no peers).

   **Formatting requirements:**
   - Header row in each sheet should be bold with background color #16213e and white text
   - Column widths auto-fitted to content
   - Number formatting applied where appropriate (currency, percentages, integers for population)
   - Sheet tabs named clearly as listed above

2. **Verify success**: If the xlsx file is created at the expected path, tell the user: "The spreadsheet is ready for download." The app will automatically detect the XLSX and show a download link.

3. **Handle failure**: If the spreadsheet could not be generated, tell the user: "The spreadsheet could not be generated, but the on-screen report and any previously generated files remain available." Do NOT retry more than once.
