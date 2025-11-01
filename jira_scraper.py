#!/usr/bin/env python3
"""
Fast demo version of Apache JIRA scraper.

- Fetches first N issues per project (default=100)
- Skips per-issue comment calls for speed
- Outputs raw + processed JSONL

Usage:
    python jira_scraper_fast.py --projects AIRFLOW HADOOP
"""

import requests
import time
import json
import os
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# -------- CONFIG --------
JIRA_BASE = "https://issues.apache.org/jira"
SEARCH_ENDPOINT = JIRA_BASE + "/rest/api/2/search"
USER_AGENT = "apache-jira-scraper-fast/0.2 (contact: you@example.com)"
MAX_RESULTS = 100
TIMEOUT = 30
LIMIT_PER_PROJECT = 100  # <-- adjustable (issues per project)

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
CHECKPOINT_FILE = Path("checkpoints/checkpoints.json")
# ------------------------

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})


def ensure_dirs():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)


def save_jsonl(path: Path, lines: List[Dict[str, Any]]):
    with path.open("a", encoding="utf-8") as fh:
        for obj in lines:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def robust_get(url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    for attempt in range(5):
        try:
            resp = session.get(url, params=params, timeout=TIMEOUT)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", "3"))
                print(f"[429] Rate limited, waiting {wait}s...")
                time.sleep(wait)
            elif 500 <= resp.status_code < 600:
                wait = 2 ** attempt
                print(f"[{resp.status_code}] Server error, retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"[Error] HTTP {resp.status_code} {resp.text[:100]}")
                return {}
        except requests.RequestException as e:
            print(f"[warn] network error: {e}, retrying...")
            time.sleep(2 ** attempt)
    return {}


def simple_text_clean(s: Optional[str]) -> str:
    if not s:
        return ""
    s = s.replace("\r", "\n")
    s = "".join(ch for ch in s if ord(ch) >= 32 or ch == "\n")
    s = "\n".join(line.strip() for line in s.splitlines() if line.strip())
    return s.strip()


def fetch_issues(project_key: str):
    """Fetch first LIMIT_PER_PROJECT issues for project."""
    ensure_dirs()
    out_file = RAW_DIR / f"{project_key}_raw.jsonl"
    total_fetched = 0

    while total_fetched < LIMIT_PER_PROJECT:
        params = {
            "jql": f"project={project_key}",
            "startAt": total_fetched,
            "maxResults": min(MAX_RESULTS, LIMIT_PER_PROJECT - total_fetched),
            "fields": "summary,description,created,updated,reporter,assignee,status,priority,labels,issuetype,comment",
        }
        data = robust_get(SEARCH_ENDPOINT, params)
        issues = data.get("issues", [])
        if not issues:
            break
        save_jsonl(out_file, issues)
        total_fetched += len(issues)
        print(f"[{project_key}] fetched {total_fetched} issues so far...")
        if len(issues) < MAX_RESULTS:
            break

    print(f"[done] {project_key}: total {total_fetched} issues saved to {out_file}")


def transform_to_clean_jsonl(project_key: str):
    raw_in = RAW_DIR / f"{project_key}_raw.jsonl"
    out_file = PROCESSED_DIR / f"{project_key}_clean.jsonl"
    if not raw_in.exists():
        print(f"[warn] No raw file for {project_key}")
        return

    out_lines = []
    with raw_in.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                issue = json.loads(line)
            except Exception:
                continue

            fields = issue.get("fields", {})
            key = issue.get("key")
            title = fields.get("summary", "")
            desc = simple_text_clean(fields.get("description"))
            status = fields.get("status", {}).get("name")
            priority = fields.get("priority", {}).get("name")
            labels = fields.get("labels", [])
            created = fields.get("created")
            updated = fields.get("updated")

            # comments (fetched inline)
            comments_block = fields.get("comment", {}).get("comments", [])
            comments = [
                {
                    "author": c.get("author", {}).get("displayName"),
                    "created": c.get("created"),
                    "body": simple_text_clean(c.get("body")),
                }
                for c in comments_block
            ]

            merged_text_parts = []
            if title:
                merged_text_parts.append(f"Title: {title}")
            if desc:
                merged_text_parts.append("Description:\n" + desc)
            if comments:
                merged_text_parts.append("Comments:")
                for c in comments:
                    merged_text_parts.append(f"- {c['author']}: {c['body']}")

            merged_text = "\n\n".join(merged_text_parts)

            derived = {
                "summarization_prompt": f"Summarize this issue:\n\n{merged_text}",
                "classification_candidates": ["bug", "feature", "task", "improvement"],
                "qna_pairs": [],
            }

            out_obj = {
                "key": key,
                "title": title,
                "project": project_key,
                "status": status,
                "priority": priority,
                "labels": labels,
                "created": created,
                "updated": updated,
                "description": desc,
                "comments": comments,
                "merged_text": merged_text,
                "derived": derived,
                "scraped_at": datetime.utcnow().isoformat(),
            }
            out_lines.append(out_obj)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with out_file.open("w", encoding="utf-8") as f:
        for o in out_lines:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    print(f"[cleaned] {len(out_lines)} issues -> {out_file}")


def main(projects: List[str]):
    ensure_dirs()
    for project in projects:
        fetch_issues(project)
        transform_to_clean_jsonl(project)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fast Apache JIRA scraper")
    parser.add_argument("--projects", nargs="+", required=True, help="Project keys, e.g., AIRFLOW HADOOP")
    args = parser.parse_args()
    main(args.projects)
