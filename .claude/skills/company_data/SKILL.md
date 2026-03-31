---
name: company_data
description: Guide for fetching and analyzing company financial data from multiple sources. Use this skill whenever the user asks about stock prices, company news, market search, forex, crypto, financial data, investor relations, annual reports, quarterly reports, or any company research task. Trigger whenever the conversation involves looking up, fetching, or analyzing financial instrument prices, market data, news, or company filings. Also use this skill to advise on which EODHD plan is needed for more advanced data (fundamentals, technicals, screener, etc.). Also triggers for email correspondence lookup with a company or internal order/pack event history queries.
---

# Company Data Skill

This skill uses four complementary data sources:

1. **EODHD API Script** — structured market data (prices, news, sentiment, fundamentals)
2. **Investor Relations Web Pages** — official company filings (annual/quarterly reports, presentations)
3. **MS365 Email Script** — correspondence history with the company (emails sent to and received from their mail domains)
4. **MSSQL Database** — internal order/pack event history for the company (last 24 months)

Use EODHD as the primary source for market data (prices, news, sentiment, fundamentals). EODHD has a full-featured subscription with virtually unlimited API calls per day — use the script freely without worrying about call budgets. **Always include `fundamentals` (and `bulk-fundamentals` when comparing multiple companies) in every company research query** to get structured financial statements, valuation ratios, and company profile data. Supplement with investor relations pages for the latest quarterly/yearly report documents (PDFs, presentations).

**IMPORTANT — Mail domain prerequisite**: Before searching *any* data source, check whether the user's prompt includes the company's mail domain(s) (e.g. `@acme.com`). If not, ask the user to provide them. Sources 3 and 4 depend on knowing the company identity, and confirming the domain up-front avoids wasted API calls on the other sources too.

---

## Source 1: EODHD Financial Data

### Script Location

`.claude/skills/company_data/scripts/eodhd_data.py`

### Current Plan: Full-Featured (All-In-One)

The active subscription is a **full-featured plan** with virtually **unlimited API calls per day**. Use the script freely without worrying about call budgets or rate limits.

**Mandatory for company research:** Always run `fundamentals` (and `bulk-fundamentals` when comparing multiple companies) in every search about a company.

### Usage

Run via Bash tool. All output is JSON.

```bash
# Search for instruments
python .claude/skills/company_data/scripts/eodhd_data.py search "Apple Inc"
python .claude/skills/company_data/scripts/eodhd_data.py search "Nokia" --exchange HE --limit 5

# Fundamentals (MANDATORY for every company lookup)
python .claude/skills/company_data/scripts/eodhd_data.py fundamentals AAPL.US
python .claude/skills/company_data/scripts/eodhd_data.py fundamentals AAPL.US --sections General,Highlights,Valuation
python .claude/skills/company_data/scripts/eodhd_data.py fundamentals AAPL.US --no-financials

# Bulk fundamentals (for comparing multiple companies)
python .claude/skills/company_data/scripts/eodhd_data.py bulk-fundamentals US --symbols AAPL,MSFT,GOOG

# Historical EOD prices
python .claude/skills/company_data/scripts/eodhd_data.py history AAPL.US --from 2024-01-01 --to 2025-01-01
python .claude/skills/company_data/scripts/eodhd_data.py history AAPL.US --period w

# Live (delayed) price
python .claude/skills/company_data/scripts/eodhd_data.py price AAPL.US
python .claude/skills/company_data/scripts/eodhd_data.py price AAPL.US --also MSFT.US,GOOG.US

# US extended-hours quotes
python .claude/skills/company_data/scripts/eodhd_data.py us-quotes AAPL.US,TSLA.US

# Company news
python .claude/skills/company_data/scripts/eodhd_data.py news AAPL.US --from 2025-01-01 --limit 20

# Sentiment
python .claude/skills/company_data/scripts/eodhd_data.py sentiment AAPL.US

# News word weights
python .claude/skills/company_data/scripts/eodhd_data.py word-weights AAPL.US --from 2025-01-01

# Exchanges
python .claude/skills/company_data/scripts/eodhd_data.py exchanges
python .claude/skills/company_data/scripts/eodhd_data.py exchange-tickers US --type common_stock
python .claude/skills/company_data/scripts/eodhd_data.py exchange-details US

# Symbol changes
python .claude/skills/company_data/scripts/eodhd_data.py symbol-changes --from 2024-01-01

# Account info
python .claude/skills/company_data/scripts/eodhd_data.py user
```

---

### Key Conventions

**Ticker format**: `SYMBOL.EXCHANGE` (e.g., `AAPL.US`, `TSLA.US`, `BP.LSE`, `GSPC.INDX`)

**Common exchange codes**:
- `US` — US stocks (NYSE, NASDAQ, etc.)
- `LSE` — London Stock Exchange
- `XETRA` — Germany (Frankfurt)
- `PA` — Paris (Euronext)
- `TO` — Toronto
- `INDX` — Indices (e.g., `GSPC.INDX` = S&P 500, `IXIC.INDX` = NASDAQ)
- `FOREX` — Currency pairs (e.g., `EURUSD.FOREX`)
- `CC` — Cryptocurrencies (e.g., `BTC-USD.CC`, `ETH-USD.CC`)

**Date format**: `YYYY-MM-DD` everywhere

**Unknown ticker?** Run `search` first.

---

### Available Subcommands

| Task | Subcommand |
|------|------------|
| Search by company name, ticker, or ISIN | `search QUERY` |
| Fundamentals (financials, valuation, profile) | `fundamentals TICKER` |
| Bulk fundamentals for multiple tickers | `bulk-fundamentals EXCHANGE --symbols SYM1,SYM2` |
| Historical EOD prices | `history TICKER` |
| Live quote (delayed) | `price TICKER` |
| US extended-hours quotes | `us-quotes SYMBOLS` |
| Company news articles | `news TICKER` |
| Sentiment score | `sentiment SYMBOLS` |
| News word frequency/weights | `word-weights TICKER` |
| List all exchanges | `exchanges` |
| List tickers on an exchange | `exchange-tickers EXCHANGE` |
| Exchange details (timezone, hours, holidays) | `exchange-details EXCHANGE` |
| Ticker symbol change history | `symbol-changes` |
| API account details and usage | `user` |

**Always run `fundamentals` for every company lookup.** Use `bulk-fundamentals` when comparing multiple companies.

> **Large result handling:** The full `fundamentals` response can exceed 90,000 characters. Use `--sections General,Highlights,Valuation` or `--no-financials` to reduce output size. Alternatively, redirect output to a file and use `Read`/`Grep` to extract specific sections.

---

## Common Workflows

### "What's the current price of X?"
1. If ticker unknown: `python .claude/skills/company_data/scripts/eodhd_data.py search "Company Name"`
2. `python .claude/skills/company_data/scripts/eodhd_data.py price TICKER` for the live/delayed quote

### "Show me price history for X"
1. `python .claude/skills/company_data/scripts/eodhd_data.py history TICKER --from YYYY-MM-DD --to YYYY-MM-DD`
2. Use `--period w` or `--period m` for less data if daily is too large

### "What's in the news about X?"
1. `python .claude/skills/company_data/scripts/eodhd_data.py news TICKER --from YYYY-MM-DD`
2. `python .claude/skills/company_data/scripts/eodhd_data.py sentiment TICKER` for a quick bullish/bearish reading

### "Compare two stocks"
1. `python .claude/skills/company_data/scripts/eodhd_data.py fundamentals TICKER` for each (financial statements, valuation ratios)
2. `python .claude/skills/company_data/scripts/eodhd_data.py history TICKER` for each
3. `python .claude/skills/company_data/scripts/eodhd_data.py price TICKER` for each

### "Give me a summary / overview / tell me about company X"
**MANDATORY: You MUST execute ALL 4 sources below. Do NOT stop after sources 1–2. Every company research task requires all four.**

**Source 1 — EODHD market data (run via Bash):**
1. `python .claude/skills/company_data/scripts/eodhd_data.py search "Company Name"` to identify the ticker and exchange
2. `python .claude/skills/company_data/scripts/eodhd_data.py fundamentals TICKER` for full financial data — **MANDATORY**. If output is very large, use `--sections General,Highlights,Valuation` or `--no-financials` to reduce. Alternatively, redirect to a file and use `Read`/`Grep` to extract key sections.
3. `python .claude/skills/company_data/scripts/eodhd_data.py price TICKER` for the current price
4. `python .claude/skills/company_data/scripts/eodhd_data.py news TICKER --from YYYY-MM-DD` for recent developments (last 30 days)
5. `python .claude/skills/company_data/scripts/eodhd_data.py sentiment TICKER` for market sentiment
6. `WebSearch` for company background using: `"[Company Name]" about business description`
   - Do NOT append year numbers to the query; the search engine returns current results

**Source 2 — Investor Relations (MANDATORY — DO NOT SKIP):**
6. Use `WebSearch` to find the company's investor relations page and locate links to the latest quarterly and yearly reports. Follow the full IR Page workflow (Source 2 section below).

**Source 3 — MS365 Email correspondence (MANDATORY — DO NOT SKIP):**
7. Extract the bare domain from the user's input (strip `@` and quotes, e.g. `"@nokia.com"` → `nokia.com`)
8. Run via Bash: `python .claude/skills/company_data/scripts/ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" --top 50`
   Replace the domain and date accordingly (date = 24 months before today).
9. List each email with sender, recipient(s), date, and subject

**Source 4 — MSSQL Database order/pack events (MANDATORY — DO NOT SKIP):**
10. Run via Bash: `python .claude/skills/company_data/scripts/mssql_data.py query "SELECT ope.* FROM order_pack_event ope INNER JOIN customer c ON ope.customer = c.id WHERE c.name LIKE '%CompanyName%' AND ope.actual_report_date >= DATEADD(MONTH, -24, GETDATE()) ORDER BY ope.actual_report_date DESC"`
    Replace `CompanyName` with the actual company name.
11. Present the results in a table or summary

---

## Tips

- **API calls**: Full-featured plan with virtually unlimited calls. Use the script freely.
- **Splits & dividends**: Available in EOD data — `history` returns adjusted prices by default.
- **Forex**: Use `EURUSD.FOREX`, `GBPUSD.FOREX`, etc. Live data delayed ~1 minute.
- **Crypto**: Use `BTC-USD.CC`, `ETH-USD.CC`, etc. Same subcommands as stocks.
- **Searching bonds**: Use `search QUERY --bonds-only` or `search QUERY --type bond`.
- **Data history**: Full plan provides 30+ years of historical data.

---

## Source 2: Investor Relations Web Pages

Use this source alongside EODHD fundamentals for quarterly and yearly reports. While `get_fundamentals_data` provides structured financial statement data, IR pages offer the original report documents (PDFs, presentations) with management commentary, guidance, and supplementary materials not available via API.

### Workflow

#### Step 1 — Find the IR homepage
Use `WebSearch` with a query like:
```
"[Company Name]" investor relations site
```
Pick the official result (typically `investors.[company].com` or `[company].com/investors`). Do not guess URLs — rely on search results.

#### Step 2 — Locate report links
Use `WebSearch` with a targeted query to find the latest reports directly, for example:
```
[Company Name] annual report 2025 quarterly results site:[company-domain]
```
This avoids 403 errors that commonly occur when using `WebFetch` on IR pages. Look for results pointing to:
- **Annual reports** (10-K, 20-F, or equivalent): typically on the company's newsroom or `/financials` page
- **Quarterly reports** (10-Q, earnings releases): typically on the newsroom or results pages

Only fall back to `WebFetch` if the web search does not return direct links to the reports.

#### Step 3 — Return the links
Once the relevant report pages or PDF links are found, present them to the user with labels:
- Latest annual report (with year)
- Latest quarterly report (with period, e.g., Q3 2025)

Do not download or summarize report contents unless the user explicitly asks. Further processing steps will be defined separately.

### Notes
- Many European companies publish reports in both local language and English — prefer English when available.
- IR pages vary significantly in structure; navigate patiently using `WebFetch` on sub-pages as needed.
- If the IR homepage is not found via search, try appending `/investors` or `/investor-relations` to the company's main domain as a fallback (only if you are confident of the main domain).

---

## Source 3: MS365 Email Correspondence

Search the target user's mailbox for all emails exchanged with the company's mail domain(s). This surfaces the history of direct communication — sales threads, support cases, invoices, meeting invitations, etc.

### Script Location

`.claude/skills/company_data/scripts/ms365_mail.py`

### Prerequisites

- The script uses client credentials (app-only) auth. No interactive login needed — credentials are loaded from `.env` automatically.
- You **must** know the company's mail domain(s) before searching. If the prompt does not include them, ask the user.

### Usage

Run via Bash tool. All output is JSON.

```bash
# Verify authentication
python .claude/skills/company_data/scripts/ms365_mail.py verify

# Search emails with KQL (domain + date range)
python .claude/skills/company_data/scripts/ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" --top 50

# Search with custom field selection
python .claude/skills/company_data/scripts/ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" --top 50 --select id,subject,from,toRecipients,receivedDateTime

# Get a single message by ID
python .claude/skills/company_data/scripts/ms365_mail.py get MESSAGE_ID
```

### Workflow

#### Step 1 — Confirm mail domain(s)
If not provided in the prompt, ask: *"What are the email domains for this company? (e.g. @acme.com, @acme.co.uk)"*

#### Step 2 — Extract the domain string
The user may provide the domain in various formats: `nokia.com`, `@nokia.com`, `"@nokia.com"`, etc. **Always strip any leading `@` and surrounding quotes to get the bare domain** (e.g. `nokia.com`). Use the **full domain** (without `@`) in the KQL `from:` and `to:` fields — never truncate, split, or prefix with `@`.

#### Step 3 — Search for emails
Run the search via Bash:

```bash
python .claude/skills/company_data/scripts/ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" --top 50
```

Replace `nokia.com` with the actual company domain and `2024-03-09` with 24 months before today. Search each domain separately if there are multiple.

> **Note:** KQL `search` cannot be combined with `filter` or `orderby`. Use KQL date syntax (`received>=YYYY-MM-DD`) inside the search string for date filtering. Results come back in relevance order, not date order.

#### Step 4 — Present results
List each email with:
- **Sender** (name + address)
- **Recipient(s)** (name + address)
- **Date** (received date)
- **Subject**

Sort by date (newest first). Do not fetch or display email bodies unless the user explicitly asks.

### Notes
- Corporate domains sometimes differ from the company's public website (e.g. `@corp.acme.com`). If initial results are empty, ask the user to confirm the domain.
- To read a specific email's full content, use the `get` subcommand with the message ID from the search results.

---

## Source 4: MSSQL Database — Order/Pack Events

Query the internal MSSQL database for the company's recent order and pack event history. This provides operational data about the business relationship.

### Script Location

`.claude/skills/company_data/scripts/mssql_data.py`

### Usage

Run via Bash tool. All output is JSON.

```bash
# List all tables
python .claude/skills/company_data/scripts/mssql_data.py list-tables

# Describe a table's columns
python .claude/skills/company_data/scripts/mssql_data.py describe order_pack_event
python .claude/skills/company_data/scripts/mssql_data.py describe customer

# Run a read-only SQL query
python .claude/skills/company_data/scripts/mssql_data.py query "SELECT TOP 10 * FROM customer WHERE name LIKE '%Nokia%'"

# Query with row limit
python .claude/skills/company_data/scripts/mssql_data.py query "SELECT * FROM customer" --limit 20
```

### Workflow

#### Step 1 — Query order_pack_event with customer join
Fetch all rows from `order_pack_event` joined with `customer`, filtering by company name and the 24-month window:

```bash
python .claude/skills/company_data/scripts/mssql_data.py query "SELECT ope.* FROM order_pack_event ope INNER JOIN customer c ON ope.customer = c.id WHERE c.name LIKE '%CompanyName%' AND ope.actual_report_date >= DATEADD(MONTH, -24, GETDATE()) ORDER BY ope.actual_report_date DESC"
```

If multiple customers match the name, present them to the user and ask which one to use. If no rows match, try shorter or alternative name variants before giving up.

#### Step 2 — Present results
Display the results in a table. Monetary columns (`expected_amount`, `expected_amount_HUF`, `expected_amount_EUR`, `expected_amount_currency`, `vat`) are automatically sanitized to "XXX" by the script — no manual redaction needed. If the result set is large, summarize key statistics (total count, date range, any notable patterns) and offer to show the full data.

### Notes
- The script enforces read-only access — only SELECT queries are allowed.
- If you are unsure about the table schema, use the `describe` subcommand on `customer` and `order_pack_event` first.
- The 24-month window is calculated from today's date using `DATEADD(MONTH, -24, GETDATE())`.

---

## Step 5 — Report Synthesis and Display (MANDATORY)

After completing all four data sources, you MUST synthesize the findings into a single comprehensive research report. This step is automatic — do not ask the user for permission.

### Required report sections (ALL mandatory, ALL with full detail)

Your report MUST contain every one of these sections with complete data — not summaries, not bullet-point overviews, but the actual detailed findings:

1. **Company Overview** — full business description, headquarters, number of employees, sector/industry, founding year, CEO
2. **Key Financial Highlights** — revenue (last 3 years with YoY change), net income, EPS, operating margin, profit margin, EBITDA — with actual numbers in a table
3. **Valuation Ratios** — P/E, forward P/E, P/B, P/S, EV/EBITDA, PEG ratio, dividend yield — with actual numbers
4. **Balance Sheet Highlights** — total assets, total liabilities, total equity, cash & equivalents, total debt, debt-to-equity ratio
5. **Stock Performance** — current price, currency, 52-week high/low, market capitalization, average volume, YTD performance
6. **Recent News** — at least 5 news headlines with dates and 1-2 sentence summaries each
7. **Market Sentiment** — sentiment score, bullish/bearish indicators
8. **Investor Relations** — links to latest annual report and quarterly report, key takeaways from IR pages
9. **Email Correspondence History** — table of all emails found (sender, recipient, date, subject)
10. **Internal Order/Pack Event History** — table or detailed summary of MSSQL query results

If any section has no data (e.g., no emails found, no orders), state that explicitly — do not silently skip the section.

### Workflow — Write first, then display verbatim

**You MUST follow these three steps in this exact order. Do NOT skip or reorder them.**

1. **Create output directory and save the FULL report as Markdown FIRST**:
   - Create the directory via Bash: `mkdir -p /tmp/reports/{session_id}/`
     (use a unique session identifier, e.g. a short hash or timestamp, for `{session_id}`)
   - Write the complete report (at least 2000 words, all 10 sections with full data) to `/tmp/reports/{session_id}/research_report.md` using the Write tool.
   - This file is the single source of truth — it must contain every section, every table, every data point. Do NOT write a summary or abbreviated version.

2. **Read the saved file back and display it VERBATIM in the chat**:
   - Use the Read tool to read `/tmp/reports/{session_id}/research_report.md`.
   - Output the ENTIRE file contents as your chat response — copy-paste it word for word, character for character.
   - Do NOT summarize, shorten, abbreviate, paraphrase, or omit any part of the file. The user must see the complete report in the chat window exactly as it was saved to the file.
   - Do NOT say "here is a summary" or "key highlights". Output the WHOLE file.
   - **Verification**: the text you display in the chat must be identical to the file contents. If you find yourself writing less text than is in the file, STOP and re-read the file — you are summarizing, which is forbidden.

3. **Proceed to Step 6** (export format prompt) only after the full report is displayed on screen.

---

## Step 6 — Export Format Prompt

After displaying the report and saving the Markdown file, ask the user:

> "Would you like to export the report? I can generate a PDF, a Word document (docx), a slide deck (pptx), and/or a spreadsheet (xlsx)."

Wait for the user's response. The user may request any combination or none:
- If the user wants **pdf**: proceed to Step 7.
- If the user wants **docx**: proceed to Step 8.
- If the user wants **pptx**: proceed to Step 9.
- If the user wants **xlsx**: proceed to Step 10.
- **CRITICAL — Generate files ONE AT A TIME, sequentially (7 → 8 → 9 → 10), never in parallel.** Parallel generation overloads memory and crashes the process. Complete each step fully (write script → run → verify output → let the app display the download icon) before starting the next one. Skip steps not requested.
- After each file is successfully generated, **pause and confirm** to the user that the file is ready for download before proceeding to the next format. This ensures the download icon appears on screen immediately.
- If the user says **no** (or any negative response): end the workflow normally.

---

## Step 7 — PDF Generation (only if user confirms)

Generate a professional PDF version of the research report using weasyprint.

### Workflow

1. **Write a Python conversion script** to `/tmp/reports/{session_id}/convert_to_pdf.py` using the Write tool. The script should:
   - Read `/tmp/reports/{session_id}/research_report.md`
   - Convert Markdown to HTML using the `markdown` library (with `tables` and `fenced_code` extensions)
   - Wrap the HTML in a styled template with professional formatting:
     - Font family: Liberation Sans, sans-serif
     - Margins: 2cm
     - Headings styled with color and spacing
     - Tables with borders and alternating row colors
   - Convert the HTML to PDF using `weasyprint.HTML(string=html).write_pdf(output_path)`
   - Output file: `/tmp/reports/{session_id}/research_report.pdf`
   - Print the output path on success

   Example script structure:
   ```python
   import markdown
   from weasyprint import HTML

   input_path = "/tmp/reports/{session_id}/research_report.md"
   output_path = "/tmp/reports/{session_id}/research_report.pdf"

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

## Step 8 — DOCX Word Document Generation (only if user confirms)

Generate a professional Word document version of the research report using the `docx` npm package (docx-js). Follow the docx skill instructions for docx-js usage patterns.

### Workflow

1. **Write a Node.js script** to `/tmp/reports/{session_id}/create_docx.js` using the Write tool. The script should use the globally installed `docx` package. Structure the document as follows:

   **Document structure:**
   - **Title page**: Company name, "Research Report", date
   - **Table of Contents**: Auto-generated from headings
   - **Section 1**: Company Overview
   - **Section 2**: Key Financial Highlights (with tables for revenue, income, margins)
   - **Section 3**: Valuation Ratios (table)
   - **Section 4**: Balance Sheet Highlights (table)
   - **Section 5**: Stock Performance
   - **Section 6**: Recent News
   - **Section 7**: Market Sentiment
   - **Section 8**: Investor Relations
   - **Section 9**: Email Correspondence History (table)
   - **Section 10**: Internal Order/Pack Event History (table)

   **Script template:**
   ```javascript
   const fs = require("fs");
   const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
           HeadingLevel, AlignmentType, BorderStyle, WidthType, ShadingType,
           TableOfContents, PageBreak } = require("docx");

   const doc = new Document({
     styles: {
       default: { document: { run: { font: "Arial", size: 24 } } },
       paragraphStyles: [
         { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
           run: { size: 32, bold: true, font: "Arial", color: "1a1a2e" },
           paragraph: { spacing: { before: 240, after: 240 }, outlineLevel: 0 } },
         { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
           run: { size: 28, bold: true, font: "Arial", color: "16213e" },
           paragraph: { spacing: { before: 180, after: 180 }, outlineLevel: 1 } },
       ]
     },
     features: { updateFields: true },
     sections: [{
       children: [
         // Title
         new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 2000 },
           children: [new TextRun({ text: "[Company Name]", bold: true, size: 52, font: "Arial", color: "1a1a2e" })] }),
         new Paragraph({ alignment: AlignmentType.CENTER,
           children: [new TextRun({ text: "Research Report", size: 36, font: "Arial", color: "16213e" })] }),
         new Paragraph({ alignment: AlignmentType.CENTER,
           children: [new TextRun({ text: "[Date]", size: 24, font: "Arial", color: "666666" })] }),
         new Paragraph({ children: [new PageBreak()] }),
         // Table of Contents
         new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2" }),
         new Paragraph({ children: [new PageBreak()] }),
         // ... Add all report sections with actual data from Sources 1-4
       ]
     }]
   });

   Packer.toBuffer(doc).then(buffer => {
     fs.writeFileSync("/tmp/reports/{session_id}/research_report.docx", buffer);
     console.log("/tmp/reports/{session_id}/research_report.docx");
   }).catch(err => { console.error(err); process.exit(1); });
   ```

   **Important**: Populate every section with actual data from the research you gathered in Sources 1–4. Do NOT use placeholder text. Use:
   - `HeadingLevel.HEADING_1` for main sections
   - `HeadingLevel.HEADING_2` for subsections
   - `Table` with styled headers for financial data, email lists, and order history
   - Consistent styling matching the PDF (colors: #1a1a2e for headings, #16213e for subheadings)

2. **Run the script** via Bash:
   ```
   node /tmp/reports/{session_id}/create_docx.js
   ```

3. **Validate the output** via Bash:
   ```
   python .claude/skills/docx/scripts/office/validate.py /tmp/reports/{session_id}/research_report.docx
   ```
   If validation fails, unpack, fix, and repack following the docx skill instructions.

4. **Verify success**: If the script prints the DOCX path, tell the user: "The Word document is ready for download." The app will automatically detect the DOCX and show a download link.

5. **Handle failure**: If the script fails or the DOCX file does not exist, tell the user: "The Word document could not be generated, but the on-screen report and any previously generated files remain available." Do NOT retry more than once.

---

## Step 9 — PPTX Slide Deck Generation (only if user confirms)

Generate a professional slide deck summarizing the research report using PptxGenJS (Node.js). Follow the pptx skill instructions for PptxGenJS usage patterns.

### Workflow

1. **Write a Node.js script** to `/tmp/reports/{session_id}/create_deck.js` using the Write tool. The script should use the globally installed `pptxgenjs` package. Structure the deck as follows:

   **Slide structure (9–14 slides total):**
   - **Slide 1**: Title slide — Company name, date, "Research Report"
   - **Slides 2–5**: Source 1 (EODHD) — Company overview, key financials & valuation ratios, stock performance summary, news highlights & sentiment
   - **Slides 6–8**: Source 1 continued — Revenue/earnings trends, balance sheet highlights, analyst consensus (if available)
   - **Slides 9–10**: Source 2 (Investor Relations) — Latest annual/quarterly report links, key findings from IR pages
   - **Slides 11–12**: Source 3 (Email Correspondence) — Summary of email communication history, key contacts and topics
   - **Slides 13–14**: Source 4 (Order History) — Order volume and trends, notable patterns from MSSQL data

   **Script template:**
   ```javascript
   const pptxgen = require("pptxgenjs");
   const pres = new pptxgen();

   pres.defineLayout({ name: "CUSTOM", width: 13.33, height: 7.5 });
   pres.layout = "CUSTOM";

   // Title slide
   let slide = pres.addSlide();
   slide.addText("Company Research Report", { x: 0.5, y: 1.5, w: 12, h: 1.5, fontSize: 36, bold: true, color: "1a1a2e" });
   slide.addText("[Company Name]", { x: 0.5, y: 3.5, w: 12, h: 1, fontSize: 24, color: "16213e" });
   slide.addText("[Date]", { x: 0.5, y: 5, w: 12, h: 0.5, fontSize: 14, color: "666666" });

   // Add content slides with data from the research report
   // ... (populate with actual research data)

   pres.writeFile({ fileName: "/tmp/reports/{session_id}/research_deck.pptx" })
     .then(() => console.log("/tmp/reports/{session_id}/research_deck.pptx"))
     .catch(err => { console.error(err); process.exit(1); });
   ```

   **Important**: Populate every slide with actual data from the research you gathered in Sources 1–4. Do NOT use placeholder text. Each slide should have:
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

## Step 10 — XLSX Spreadsheet Generation (only if user confirms)

Generate an Excel spreadsheet containing all tables from the research report using the xlsx agent skill. This gives the user structured, filterable data they can work with in Excel or Google Sheets.

### Workflow

1. **Invoke the xlsx skill** to create `/tmp/reports/{session_id}/research_tables.xlsx`. The spreadsheet should contain the following worksheets, each corresponding to a table from the report:

   **Worksheet structure:**
   - **Sheet 1 — "Financial Highlights"**: Revenue (last 3 years with YoY change), net income, EPS, operating margin, profit margin, EBITDA — one metric per row, years as columns
   - **Sheet 2 — "Valuation Ratios"**: P/E, forward P/E, P/B, P/S, EV/EBITDA, PEG ratio, dividend yield — metric name and value columns
   - **Sheet 3 — "Balance Sheet"**: Total assets, total liabilities, total equity, cash & equivalents, total debt, debt-to-equity ratio — metric name and value columns
   - **Sheet 4 — "Stock Performance"**: Current price, currency, 52-week high/low, market cap, average volume, YTD performance
   - **Sheet 5 — "Recent News"**: Date, headline, summary columns — one row per news item
   - **Sheet 6 — "Email Correspondence"**: Sender, recipient(s), date, subject columns — one row per email (if emails were found)
   - **Sheet 7 — "Order/Pack Events"**: All columns from the MSSQL query results — one row per event (if order data was found). Monetary columns are automatically sanitized to "XXX" by the mssql_data.py script.

   **Important**: Populate every sheet with actual data from the research gathered in Sources 1–4. Do NOT use placeholder data. Omit sheets for sections where no data was found (e.g., skip "Email Correspondence" sheet if no emails were returned).

   **Formatting requirements:**
   - Header row in each sheet should be bold with background color #16213e and white text
   - Column widths auto-fitted to content
   - Number formatting applied where appropriate (currency, percentages, dates)
   - Sheet tabs named clearly as listed above

2. **Verify success**: If the xlsx file is created at the expected path, tell the user: "The spreadsheet is ready for download." The app will automatically detect the XLSX and show a download link.

3. **Handle failure**: If the spreadsheet could not be generated, tell the user: "The spreadsheet could not be generated, but the on-screen report and any previously generated files remain available." Do NOT retry more than once.
