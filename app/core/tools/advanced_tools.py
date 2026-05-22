"""Enhanced tools for competition tasks.

Additional tools beyond the base set, specifically designed for the competition's
research-intensive task types:
- arXiv search and paper analysis
- GitHub API integration
- Advanced web research
- Spreadsheet/CSV analysis
- Calculator with unit conversion
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import urllib.parse
import urllib.request
from typing import Any, Optional

from app.core.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# ArXiv Search Tool
# ---------------------------------------------------------------------------

class ArXivSearchTool(BaseTool):
    """Search and retrieve papers from arXiv.

    Supports:
    - Keyword search across title, abstract, author, categories
    - Date range filtering
    - Full paper text extraction (via arXiv API)
    - PDF URL extraction
    """

    name = "arxiv_search"
    description = "Search and retrieve papers from arXiv. Supports keyword search, date filtering, and full text extraction."
    is_high_risk = False
    is_idempotent = True
    timeout_seconds = 60

    @staticmethod
    def search(query: str, max_results: int = 5,
               date_from: Optional[str] = None,
               date_to: Optional[str] = None,
               search_field: str = "all") -> str:
        """Search arXiv for papers.

        Args:
            query: Search query.
            max_results: Maximum number of results.
            date_from: Start date (YYYY-MM-DD).
            date_to: End date (YYYY-MM-DD).
            search_field: Search field (all, title, author, abstract).

        Returns:
            Formatted search results.
        """
        # Build arXiv API query
        field_map = {
            "all": "all",
            "title": "ti",
            "author": "au",
            "abstract": "abs",
        }
        field_prefix = field_map.get(search_field, "all")

        # URL-encode the query
        encoded_query = urllib.parse.quote(f"{field_prefix}:{query}")

        url = f"http://export.arxiv.org/api/query?search_query={encoded_query}&max_results={max_results}&sortBy=relevance&sortOrder=descending"

        if date_from:
            url += f"&start_date={date_from}"
        if date_to:
            url += f"&end_date={date_to}"

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NexaSight-ArXiv/1.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                xml_data = response.read().decode("utf-8")

            return ArXivSearchTool._parse_arxiv_xml(xml_data, max_results)
        except Exception as e:
            logger.error(f"arXiv search failed: {e}")
            return f"arXiv search error: {e}"

    @staticmethod
    def get_paper_details(arxiv_id: str) -> str:
        """Get details for a specific arXiv paper."""
        url = f"http://export.arxiv.org/api/query?id_list={arxiv_id}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NexaSight-ArXiv/1.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                xml_data = response.read().decode("utf-8")
            return ArXivSearchTool._parse_arxiv_xml(xml_data, 1)
        except Exception as e:
            return f"Error fetching paper details: {e}"

    @staticmethod
    def _parse_arxiv_xml(xml_data: str, max_results: int) -> str:
        """Simple XML parsing for arXiv API results."""
        results = []
        entries = re.findall(r'<entry>(.*?)</entry>', xml_data, re.DOTALL)

        for entry in entries[:max_results]:
            title_match = re.search(r'<title>(.*?)</title>', entry, re.DOTALL)
            summary_match = re.search(r'<summary>(.*?)</summary>', entry, re.DOTALL)
            published_match = re.search(r'<published>(.*?)</published>', entry)
            author_matches = re.findall(r'<name>(.*?)</name>', entry)
            link_matches = re.findall(r'<link[^>]*href="([^"]*)"[^>]*rel="alternate"', entry)
            pdf_matches = re.findall(r'<link[^>]*href="([^"]*)"[^>]*title="pdf"', entry)

            title = title_match.group(1).strip() if title_match else "Unknown"
            summary = summary_match.group(1).strip()[:500] if summary_match else "No summary"
            published = published_match.group(1) if published_match else "Unknown"
            authors = ", ".join(author_matches[:5]) if author_matches else "Unknown"
            url = link_matches[0] if link_matches else ""
            pdf_url = pdf_matches[0] if pdf_matches else ""

            results.append(f"""Title: {title}
Authors: {authors}
Published: {published}
URL: {url}
PDF: {pdf_url}
Abstract: {summary}
---""")

        return "\n\n".join(results) if results else "No papers found."


# ---------------------------------------------------------------------------
# GitHub Tool
# ---------------------------------------------------------------------------

class GitHubTool(BaseTool):
    """Search and retrieve information from GitHub.

    Supports:
    - Repository search
    - Issue search with labels and filters
    - Commit history
    - File content retrieval
    """

    name = "github"
    description = "Search GitHub repositories, issues, and commits."
    is_high_risk = False
    is_idempotent = True
    timeout_seconds = 30

    @staticmethod
    def search_repos(query: str, sort: str = "stars", max_results: int = 5) -> str:
        """Search GitHub repositories."""
        encoded = urllib.parse.quote(query)
        url = f"https://api.github.com/search/repositories?q={encoded}&sort={sort}&per_page={max_results}"
        return GitHubTool._github_get(url, "repo search")

    @staticmethod
    def search_issues(query: str, repo: Optional[str] = None,
                      labels: Optional[list[str]] = None,
                      state: str = "all", max_results: int = 10) -> str:
        """Search GitHub issues."""
        q_parts = [query]
        if repo:
            q_parts.append(f"repo:{repo}")
        if labels:
            q_parts.extend(f"label:{l}" for l in labels)
        q_parts.append(f"state:{state}")

        q = " ".join(q_parts)
        encoded = urllib.parse.quote(q)
        url = f"https://api.github.com/search/issues?q={encoded}&per_page={max_results}"
        return GitHubTool._github_get(url, "issue search")

    @staticmethod
    def get_issue_timeline(repo: str, issue_number: int) -> str:
        """Get the timeline of a specific issue (comments, label changes, etc.)."""
        # Get issue details
        issue_url = f"https://api.github.com/repos/{repo}/issues/{issue_number}"
        # Get comments
        comments_url = f"https://api.github.com/repos/{repo}/issues/{issue_number}/comments"

        issue_data = GitHubTool._github_get_json(issue_url)
        comments_data = GitHubTool._github_get_json(comments_url)

        parts = []
        if issue_data:
            parts.append(f"""Issue: {issue_data.get('title', 'Unknown')}
State: {issue_data.get('state', 'Unknown')}
Created: {issue_data.get('created_at', 'Unknown')}
Closed: {issue_data.get('closed_at', 'N/A')}
Labels: {', '.join(l['name'] for l in issue_data.get('labels', []))}
Body: {issue_data.get('body', '')[:500]}
---""")

        if comments_data and isinstance(comments_data, list):
            for i, comment in enumerate(comments_data[:10]):
                parts.append(f"""Comment {i+1} by {comment.get('user', {}).get('login', 'unknown')} at {comment.get('created_at', 'Unknown')}:
{comment.get('body', '')[:500]}
---""")

        return "\n\n".join(parts) if parts else "Issue not found."

    @staticmethod
    def _github_get(url: str, action: str) -> str:
        """Generic GitHub API GET."""
        try:
            headers = {"User-Agent": "NexaSight-GitHub/1.0", "Accept": "application/vnd.github.v3+json"}
            # Optional: use GITHUB_TOKEN if available
            token = __import__("os").environ.get("GITHUB_TOKEN")
            if token:
                headers["Authorization"] = f"token {token}"

            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            return json.dumps(data, indent=2, ensure_ascii=False)[:3000]
        except Exception as e:
            return f"GitHub {action} error: {e}"

    @staticmethod
    def _github_get_json(url: str) -> Optional[Any]:
        """Generic GitHub API GET returning parsed JSON."""
        try:
            headers = {"User-Agent": "NexaSight-GitHub/1.0", "Accept": "application/vnd.github.v3+json"}
            token = __import__("os").environ.get("GITHUB_TOKEN")
            if token:
                headers["Authorization"] = f"token {token}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            return None


# ---------------------------------------------------------------------------
# CSV/Spreadsheet Analysis Tool
# ---------------------------------------------------------------------------

class CSVAnalysisTool(BaseTool):
    """Analyze CSV/spreadsheet data.

    Supports:
    - Summary statistics
    - Column search and filtering
    - Group by aggregation
    - Finding oldest/newest/youngest by date column
    """

    name = "csv_analysis"
    description = "Analyze CSV data: summary stats, filtering, group by, date operations."
    is_high_risk = False
    is_idempotent = True
    timeout_seconds = 30

    @staticmethod
    def analyze(file_path: str) -> str:
        """Get summary statistics for a CSV file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                columns = reader.fieldnames or []

            if not rows:
                return "CSV file is empty."

            summary = [f"Rows: {len(rows)}", f"Columns: {len(columns)}", f"Column names: {', '.join(columns)}", ""]

            # Numeric column stats
            for col in columns:
                values = []
                for row in rows:
                    try:
                        values.append(float(row[col]))
                    except (ValueError, TypeError, KeyError):
                        pass

                if values:
                    summary.append(f"{col} (numeric):")
                    summary.append(f"  Min: {min(values)}, Max: {max(values)}, Mean: {sum(values)/len(values):.2f}, Count: {len(values)}")

            # Sample rows
            summary.append("\nSample rows (first 3):")
            for row in rows[:3]:
                summary.append(str(dict(row)))

            return "\n".join(summary)
        except Exception as e:
            return f"CSV analysis error: {e}"

    @staticmethod
    def find_by_date(file_path: str, date_column: str,
                     find: str = "oldest", filter_value: Optional[str] = None) -> str:
        """Find the oldest or newest entry by a date column, optionally filtered."""
        try:
            import re
            from datetime import datetime

            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            # Optional filter
            if filter_value:
                rows = [r for r in rows if filter_value.lower() in str(r).lower()]

            # Parse dates
            dated_rows = []
            for row in rows:
                date_str = row.get(date_column, "")
                # Try common date formats
                for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%B %d, %Y", "%b %d, %Y"]:
                    try:
                        dt = datetime.strptime(date_str.strip(), fmt)
                        dated_rows.append((dt, row))
                        break
                    except (ValueError, AttributeError):
                        continue

            if not dated_rows:
                return f"No valid dates found in column '{date_column}'."

            # Sort
            dated_rows.sort(key=lambda x: x[0])

            if find == "oldest":
                result = dated_rows[0]
            elif find == "newest":
                result = dated_rows[-1]
            else:
                result = dated_rows[0]

            dt, row = result
            return f"{find.capitalize()} entry: {dt.strftime('%Y-%m-%d')}\n{dict(row)}"
        except Exception as e:
            return f"Date analysis error: {e}"

    @staticmethod
    def count_by_category(file_path: str, category_column: str,
                          filter_value: Optional[str] = None) -> str:
        """Count entries by a category column."""
        try:
            from collections import Counter

            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            if filter_value:
                rows = [r for r in rows if filter_value.lower() in str(r).lower()]

            counts = Counter(row.get(category_column, "Unknown") for row in rows)

            result = []
            for cat, count in counts.most_common():
                result.append(f"  {cat}: {count}")

            return f"Counts by {category_column}:\n" + "\n".join(result)
        except Exception as e:
            return f"Category count error: {e}"


# ---------------------------------------------------------------------------
# Advanced Calculator Tool
# ---------------------------------------------------------------------------

class AdvancedCalculatorTool(BaseTool):
    """Advanced calculator with unit conversion and formula evaluation."""

    name = "advanced_calculator"
    description = "Advanced calculator with unit conversion, formula evaluation, and math operations."
    is_high_risk = False
    is_idempotent = True
    timeout_seconds = 10

    @staticmethod
    def calculate(expression: str) -> str:
        """Evaluate a mathematical expression safely."""
        try:
            # Only allow safe math operations
            import ast
            import math
            import operator

            allowed_ops = {
                ast.Add: operator.add, ast.Sub: operator.sub,
                ast.Mult: operator.mul, ast.Div: operator.truediv,
                ast.Pow: operator.pow, ast.USub: operator.neg,
                ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
            }

            def _eval_node(node):
                if isinstance(node, ast.Constant):
                    return node.value
                elif isinstance(node, ast.BinOp):
                    left = _eval_node(node.left)
                    right = _eval_node(node.right)
                    op_type = type(node.op)
                    if op_type in allowed_ops:
                        return allowed_ops[op_type](left, right)
                    raise ValueError(f"Unsupported operator: {op_type}")
                elif isinstance(node, ast.UnaryOp):
                    operand = _eval_node(node.operand)
                    op_type = type(node.op)
                    if op_type in allowed_ops:
                        return allowed_ops[op_type](0 if isinstance(node.op, ast.USub) else operand, operand if not isinstance(node.op, ast.USub) else 0)
                    raise ValueError(f"Unsupported unary operator: {op_type}")
                elif isinstance(node, ast.Expression):
                    return _eval_node(node.body)
                else:
                    raise ValueError(f"Unsupported node: {type(node)}")

            tree = ast.parse(expression, mode="eval")
            result = _eval_node(tree)
            return f"Result: {result}"
        except Exception as e:
            return f"Calculation error: {e}"

    @staticmethod
    def convert_units(value: float, from_unit: str, to_unit: str) -> str:
        """Convert between units."""
        conversions = {
            # Distance
            ("mile", "km"): 1.60934,
            ("km", "mile"): 0.621371,
            ("mile", "meter"): 1609.34,
            ("meter", "mile"): 0.000621371,
            # Time
            ("minute", "hour"): 1/60,
            ("hour", "minute"): 60,
            ("second", "minute"): 1/60,
            ("minute", "second"): 60,
            ("hour", "second"): 3600,
            ("second", "hour"): 1/3600,
            ("day", "hour"): 24,
            ("hour", "day"): 1/24,
        }

        key = (from_unit.lower(), to_unit.lower())
        if key in conversions:
            result = value * conversions[key]
            return f"{value} {from_unit} = {result} {to_unit}"

        return f"No conversion available for {from_unit} -> {to_unit}"
