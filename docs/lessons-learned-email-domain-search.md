# Lessons Learned: Listing Emails by Domain (MS365 MCP)

## Goal

List all emails sent to or received from a specific email domain (e.g. `componentsoft.io`) using the MS365 MCP server running in `--org-mode`.

## What Works

### `list-mail-messages` with `$search` (KQL)

Use **two separate calls** — one for received, one for sent — then combine results:

```
search: "from:componentsoft.io"   # emails received FROM the domain
search: "to:componentsoft.io"     # emails sent TO the domain
```

Key parameters:
- `search`: KQL string, **must be wrapped in double quotes** in the value string
- `select`: Always specify to limit response size. Recommended: `id, subject, from, toRecipients, receivedDateTime, bodyPreview, isRead`
- `top`: Up to 50 per call (API default cap for search)
- `fetchAllPages`: Set to `true` if you expect many results

This endpoint (`/me/messages`) works with **application permissions** (org-mode).

## What Does NOT Work

### `search-query` for messages

The `/search/query` Graph API endpoint does **not** support the `message` entity type with application permissions (org-mode / client credentials auth). It only supports: `site`, `list`, `listItem`, `drive`, `driveItem`.

Calling it returns:
```
403 Forbidden: Application permission is only supported for the following entity types:
site, list, listItem, drive and driveItem.
```

This is a **Microsoft Graph API constraint**, not a server bug. It cannot be worked around by configuration.

Note: the `search-query` tool also requires a `"region"` parameter (e.g. `"EUR"`, `"NAM"`) when using application permissions, otherwise a 400 error is returned first.

## Configuration Note

`search-query` was previously in the `disabledTools` list in `.mcp.json`. Even when re-enabled, it cannot be used for message search in org-mode due to the Graph API constraint above. It remains useful for SharePoint/OneDrive searches.

## Result Parsing Note

The MCP tool returns a large JSON payload saved to a persisted output file in `cat -n` format (line numbers with `→` separator). When parsing programmatically:

```python
import json

with open(output_file) as f:
    lines = f.readlines()

# Strip cat -n line numbers
stripped = ''.join(line.split('→', 1)[1] if '→' in line else line for line in lines)

# Use raw_decode to handle any trailing content after the JSON
decoder = json.JSONDecoder()
outer, _ = decoder.raw_decode(stripped.strip())
messages = json.loads(outer[0]['text'])['value']
```
