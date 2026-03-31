FROM python:3.12-slim AS base

# --- Install Node.js (needed by report export: pptxgenjs, docx) ---
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl gnupg && \
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    apt-get purge -y gnupg && \
    apt-get autoremove -y && \
    rm -rf /var/lib/apt/lists/*

# --- Install uv (fast Python package manager) ---
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# --- WeasyPrint system dependencies (PDF generation) ---
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libcairo2 \
    libgdk-pixbuf-2.0-0 libffi-dev fonts-liberation \
    pandoc \
    && rm -rf /var/lib/apt/lists/*

# --- Pre-install PptxGenJS (slide deck generation) and docx (Word document generation) ---
RUN npm install -g pptxgenjs docx
ENV NODE_PATH=/usr/lib/node_modules

WORKDIR /app

# --- Install Python dependencies ---
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# --- Copy application source ---
COPY src/ ./src/
COPY .chainlit/ ./.chainlit/
COPY .claude/skills/ ./.claude/skills/
COPY .mcp.json ./

# --- Copy MCP server files ---
# eodhd MCP server (Python-based, runs via python3)
COPY eodhd-mcp-server/ ./eodhd-mcp-server/

# ms365 MCP server (Node.js-based, pre-built dist + node_modules)
COPY ms365/ ./ms365/

# MCP wrapper scripts (legacy, kept for reference)
COPY ms365-mcp-wrapper.sh ./
RUN chmod +x ms365-mcp-wrapper.sh

# --- Create non-root user ---
RUN groupadd --system --gid 1001 appuser && \
    useradd --system --uid 1001 --gid appuser --create-home appuser && \
    mkdir -p /home/appuser/.cache/uv && \
    chown -R appuser:appuser /app /home/appuser

USER appuser

EXPOSE 8000

# --- Run Chainlit ---
CMD ["uv", "run", "chainlit", "run", "src/app.py", "--host", "0.0.0.0", "--port", "8000"]
