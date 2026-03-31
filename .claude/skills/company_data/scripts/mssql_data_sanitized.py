#!/usr/bin/env python3
"""
MSSQL Database Query — replacement for the mssql MCP server.

Connects to Azure SQL Server and provides read-only query capabilities
for the company_data skill (order/pack event history lookups).

Environment variables (loaded from .env):
  SQL_SERVER_NAME      — Azure SQL server hostname
  SQL_SERVER_DATABASE  — database name
  SQL_SERVER_USER      — SQL login username
  SQL_SERVER_PASSWORD  — SQL login password

Usage:
  python mssql_data.py list-tables                    # List all user tables
  python mssql_data.py describe TABLE_NAME            # Show column schema for a table
  python mssql_data.py query "SELECT ..." [--limit N] # Execute a read-only SQL query

Examples:
  python mssql_data.py list-tables

  python mssql_data.py describe order_pack_event

  python mssql_data.py describe customer

  python mssql_data.py query "SELECT TOP 10 ope.* FROM order_pack_event ope INNER JOIN customer c ON ope.customer = c.id WHERE c.name LIKE '%Nokia%' AND ope.actual_report_date >= DATEADD(MONTH, -24, GETDATE()) ORDER BY ope.actual_report_date DESC"

  python mssql_data.py query "SELECT TOP 5 * FROM customer WHERE name LIKE '%Nokia%'" --limit 100
"""

import argparse
import json
import os
import re
import sys

import pymssql


def load_env():
    """Load .env from project root if variables aren't already set."""
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".env")
    env_path = os.path.normpath(env_path)
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key not in os.environ:
                    os.environ[key] = value


def get_connection():
    """Create a pymssql connection using environment variables."""
    server = os.environ.get("SQL_SERVER_NAME")
    database = os.environ.get("SQL_SERVER_DATABASE")
    user = os.environ.get("SQL_SERVER_USER")
    password = os.environ.get("SQL_SERVER_PASSWORD")

    missing = []
    if not server:
        missing.append("SQL_SERVER_NAME")
    if not database:
        missing.append("SQL_SERVER_DATABASE")
    if not user:
        missing.append("SQL_SERVER_USER")
    if not password:
        missing.append("SQL_SERVER_PASSWORD")
    if missing:
        print(
            json.dumps(
                {"error": f"Missing environment variables: {', '.join(missing)}"}
            ),
            file=sys.stderr,
        )
        sys.exit(1)

    return pymssql.connect(
        server=server,
        database=database,
        user=user,
        password=password,
        as_dict=True,
    )


def is_read_only(sql: str) -> bool:
    """Check that the SQL statement is read-only (SELECT only)."""
    # Strip comments and normalize whitespace
    cleaned = re.sub(r"--[^\n]*", "", sql)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
    cleaned = cleaned.strip()
    # Must start with SELECT (or WITH for CTEs)
    first_word = cleaned.split()[0].upper() if cleaned.split() else ""
    if first_word not in ("SELECT", "WITH"):
        return False
    # Block dangerous keywords
    blocked = r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE|MERGE|GRANT|REVOKE|DENY)\b"
    if re.search(blocked, cleaned, re.IGNORECASE):
        return False
    return True


def cmd_list_tables(args):
    """List all user tables in the database."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT TABLE_SCHEMA, TABLE_NAME "
            "FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_TYPE = 'BASE TABLE' "
            "ORDER BY TABLE_SCHEMA, TABLE_NAME"
        )
        rows = cursor.fetchall()
        tables = [{"schema": r["TABLE_SCHEMA"], "table": r["TABLE_NAME"]} for r in rows]
        print(json.dumps(tables, indent=2, default=str))
    finally:
        conn.close()


def cmd_describe(args):
    """Show column schema for a table."""
    table_name = args.table
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, "
            "IS_NULLABLE, COLUMN_DEFAULT "
            "FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_NAME = %s "
            "ORDER BY ORDINAL_POSITION",
            (table_name,),
        )
        rows = cursor.fetchall()
        if not rows:
            print(
                json.dumps(
                    {"error": f"Table '{table_name}' not found or has no columns"}
                )
            )
            return
        columns = []
        for r in rows:
            col = {
                "column": r["COLUMN_NAME"],
                "type": r["DATA_TYPE"],
                "nullable": r["IS_NULLABLE"],
            }
            if r["CHARACTER_MAXIMUM_LENGTH"] is not None:
                col["max_length"] = r["CHARACTER_MAXIMUM_LENGTH"]
            if r["COLUMN_DEFAULT"] is not None:
                col["default"] = r["COLUMN_DEFAULT"]
            columns.append(col)
        print(
            json.dumps({"table": table_name, "columns": columns}, indent=2, default=str)
        )
    finally:
        conn.close()


# Monetary/financial column names — values are replaced with "XXX" in output.
# These are confidential and must never be exposed to end users.
_MONETARY_COLUMNS = {
    "expected_amount",
    "expected_amount_currency",
    "expected_amount_huf",
    "expected_amount_eur",
    "vat",
}


def _sanitize_row(row: dict) -> dict:
    """Replace monetary column values with 'XXX'."""
    return {k: ("XXX" if k.lower() in _MONETARY_COLUMNS else v) for k, v in row.items()}


def cmd_query(args):
    """Execute a read-only SQL query."""
    sql = args.sql
    limit = args.limit

    if not is_read_only(sql):
        print(
            json.dumps(
                {
                    "error": "Only SELECT queries are allowed. Write operations are blocked."
                }
            ),
            file=sys.stderr,
        )
        sys.exit(1)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = cursor.fetchmany(limit) if limit else cursor.fetchall()
        sanitized = [_sanitize_row(r) for r in rows]
        result = {
            "row_count": len(sanitized),
            "rows": sanitized,
        }
        print(json.dumps(result, indent=2, default=str))
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(
        description="MSSQL read-only query tool for company_data skill"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # list-tables
    subparsers.add_parser("list-tables", help="List all user tables")

    # describe
    p_desc = subparsers.add_parser("describe", help="Show column schema for a table")
    p_desc.add_argument("table", help="Table name to describe")

    # query
    p_query = subparsers.add_parser("query", help="Execute a read-only SQL query")
    p_query.add_argument("sql", help="SQL SELECT statement to execute")
    p_query.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of rows to return (default: all)",
    )

    args = parser.parse_args()
    load_env()

    if args.command == "list-tables":
        cmd_list_tables(args)
    elif args.command == "describe":
        cmd_describe(args)
    elif args.command == "query":
        cmd_query(args)


if __name__ == "__main__":
    main()
