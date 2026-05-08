#!/usr/bin/env python3
"""Check NetSparkAI job-source links and write a Markdown report.

The script intentionally uses Python's standard library only so it can run on a
fresh Windows machine or Ubuntu VPS without installing dependencies.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import socket
import sys
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_TIMEOUT = 20
USER_AGENT = (
    "Mozilla/5.0 (compatible; NetSparkAI-JobSourceChecker/1.0; "
    "+https://github.com/thinhphan109/NetSparkAI)"
)


class CheckResult(dict):
    """Dictionary subclass used only for clearer type intent."""


def load_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def fetch_url(url: str, timeout: int) -> tuple[int | None, str, bytes, str | None]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            content_type = response.headers.get("Content-Type", "")
            body = response.read(1_500_000)
            return status, content_type, body, None
    except urllib.error.HTTPError as error:
        body = error.read(250_000) if hasattr(error, "read") else b""
        return error.code, error.headers.get("Content-Type", ""), body, str(error)
    except (urllib.error.URLError, TimeoutError, socket.timeout) as error:
        return None, "", b"", str(error)


def normalize_text(body: bytes, content_type: str) -> str:
    encoding = "utf-8"
    if "charset=" in content_type.lower():
        encoding = content_type.lower().split("charset=", 1)[1].split(";", 1)[0].strip()
    try:
        return body.decode(encoding, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def keyword_matches(text: str, keywords: list[str]) -> list[str]:
    lowered = text.lower()
    return [keyword for keyword in keywords if keyword.lower() in lowered]


def summarize_smartrecruiters(text: str, keywords: list[str]) -> dict[str, Any]:
    data = json.loads(text)
    content = data.get("content", [])
    titles = [item.get("name", "") for item in content if isinstance(item, dict)]
    locations = []
    for item in content:
        if not isinstance(item, dict):
            continue
        location = item.get("location") or {}
        full_location = location.get("fullLocation") or location.get("city") or ""
        if full_location:
            locations.append(full_location)

    joined_titles = "\n".join(titles)
    return {
        "total_found": data.get("totalFound"),
        "sample_titles": titles[:10],
        "sample_locations": locations[:8],
        "keyword_matches": keyword_matches(joined_titles, keywords),
    }


def classify_status(
    status_code: int | None,
    source: dict[str, Any],
    matches: list[str],
    error: str | None,
) -> str:
    protected_ok = bool(source.get("protected_ok"))

    if status_code is None:
        return "REVIEW"
    if status_code in {401, 403, 429} and protected_ok:
        return "PROTECTED"
    if status_code >= 400:
        return "FAIL"
    if error:
        return "REVIEW"
    if source.get("expected_keywords") and not matches and source.get("type") != "smartrecruiters_api":
        return "REVIEW"
    return "OK"


def check_source(source: dict[str, Any], timeout: int) -> CheckResult:
    status_code, content_type, body, error = fetch_url(source["url"], timeout)
    text = normalize_text(body, content_type)
    keywords = list(source.get("expected_keywords", []))
    matches = keyword_matches(text, keywords)
    smartrecruiters: dict[str, Any] | None = None

    if source.get("type") == "smartrecruiters_api" and text.strip():
        try:
            smartrecruiters = summarize_smartrecruiters(text, keywords)
            matches = smartrecruiters.get("keyword_matches", matches)
        except json.JSONDecodeError as exc:
            error = f"JSON parse failed: {exc}"

    state = classify_status(status_code, source, matches, error)

    return CheckResult(
        id=source.get("id"),
        name=source.get("name"),
        priority=source.get("priority"),
        type=source.get("type"),
        url=source.get("url"),
        public_url=source.get("public_url", source.get("url")),
        status_code=status_code,
        state=state,
        content_type=content_type,
        matches=matches,
        tags=source.get("tags", []),
        notes=source.get("notes", ""),
        error=error,
        smartrecruiters=smartrecruiters,
    )


def md_escape(value: Any) -> str:
    text = html.escape(str(value if value is not None else ""))
    return text.replace("|", "\\|").replace("\n", " ")


def render_report(config: dict[str, Any], results: list[CheckResult]) -> str:
    now = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    ok_count = sum(1 for item in results if item["state"] == "OK")
    protected_count = sum(1 for item in results if item["state"] == "PROTECTED")
    review_count = sum(1 for item in results if item["state"] == "REVIEW")
    fail_count = sum(1 for item in results if item["state"] == "FAIL")

    lines = [
        "# NetSparkAI Job Source Check",
        "",
        f"Generated: `{now}`",
        "",
        f"Project: **{md_escape(config.get('project', 'NetSparkAI'))}**",
        "",
        "## Summary",
        "",
        f"- OK: **{ok_count}**",
        f"- Protected/manual: **{protected_count}**",
        f"- Review: **{review_count}**",
        f"- Fail: **{fail_count}**",
        "",
        "> `PROTECTED` usually means the site blocks automated fetches. Open it manually before treating it as stale.",
        "",
        "## Source table",
        "",
        "| State | HTTP | Priority | Source | Type | Keyword matches | Tags |",
        "|---|---:|---|---|---|---|---|",
    ]

    for item in results:
        source_link = f"[{md_escape(item['name'])}]({item['public_url']})"
        lines.append(
            "| {state} | {http} | {priority} | {source} | {type} | {matches} | {tags} |".format(
                state=md_escape(item["state"]),
                http=md_escape(item["status_code"] or ""),
                priority=md_escape(item["priority"]),
                source=source_link,
                type=md_escape(item["type"]),
                matches=md_escape(", ".join(item.get("matches", [])) or "-"),
                tags=md_escape(", ".join(item.get("tags", [])) or "-"),
            )
        )

    lines.extend(["", "## SmartRecruiters details", ""])
    smart_items = [item for item in results if item.get("smartrecruiters")]
    if not smart_items:
        lines.append("No SmartRecruiters API details parsed.")
    for item in smart_items:
        details = item["smartrecruiters"] or {}
        lines.extend(
            [
                f"### {item['name']}",
                "",
                f"- Total found: **{md_escape(details.get('total_found'))}**",
                f"- Keyword matches: `{md_escape(', '.join(details.get('keyword_matches', [])) or '-')}`",
                "- Sample titles:",
            ]
        )
        for title in details.get("sample_titles", []):
            lines.append(f"  - {md_escape(title)}")
        if details.get("sample_locations"):
            lines.append("- Sample locations:")
            for location in details.get("sample_locations", []):
                lines.append(f"  - {md_escape(location)}")
        lines.append("")

    lines.extend(["## Manual review queue", ""])
    manual_items = [item for item in results if item["state"] in {"PROTECTED", "REVIEW", "FAIL"}]
    if not manual_items:
        lines.append("No manual review needed.")
    for item in manual_items:
        lines.extend(
            [
                f"### {item['name']}",
                "",
                f"- State: `{item['state']}`",
                f"- URL: {item['public_url']}",
                f"- Notes: {md_escape(item.get('notes', ''))}",
            ]
        )
        if item.get("error"):
            lines.append(f"- Error: `{md_escape(item['error'])}`")
        lines.append("")

    lines.extend(
        [
            "## Recommended maintenance action",
            "",
            "1. Open all `PROTECTED`, `REVIEW`, and `FAIL` sources manually in a browser.",
            "2. Prefer official company portals over copied job-board postings.",
            "3. Update `data/job_sources.json` if a company changes portal URL.",
            "4. Update `README.md` only after manual verification for volatile details like job counts or deadlines.",
            "",
        ]
    )

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check NetSparkAI job source links.")
    parser.add_argument("--config", default="data/job_sources.json", help="Path to source config JSON.")
    parser.add_argument("--output", default="reports/job-source-check.md", help="Path to Markdown report output.")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="HTTP timeout in seconds.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config_path = Path(args.config)
    output_path = Path(args.output)

    if not config_path.exists():
        print(f"Config not found: {config_path}", file=sys.stderr)
        return 2

    config = load_config(config_path)
    sources = config.get("sources", [])
    if not isinstance(sources, list):
        print("Invalid config: `sources` must be a list", file=sys.stderr)
        return 2

    results = []
    for source in sources:
        print(f"Checking {source.get('id', source.get('url'))} ...")
        results.append(check_source(source, args.timeout))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_report(config, results), encoding="utf-8")
    print(f"Wrote report: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
