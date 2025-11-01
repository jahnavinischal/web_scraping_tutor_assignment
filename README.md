# Web Scraping and Data Transformation Pipeline – Apache Jira

## Overview
This project builds a **robust, fault-tolerant and scalable data scraping and transformation system** that extracts public issue data from **Apache’s Jira instance**, handles edge cases gracefully and converts the data into a **clean JSONL corpus** suitable for **Large Language Model (LLM)** training.

The pipeline is optimized for efficiency, resilience and clarity. It is capable of resuming progress after interruptions and designed for future scalability.

---

## Objectives
- Scrape issue data (metadata, comments, descriptions etc.) from **3 Apache Jira projects** (`HADOOP`, `SPARK`, `KAFKA`).
- Handle network failures, timeouts, malformed data and rate limits robustly.
- Transform unstructured issue data into **structured, normalized JSONL** files ready for LLM fine-tuning.
- Maintain checkpoints for recovery and ensure minimal redundant requests.

---

## Setup Instructions

### 1. Clone the Repository
```bash
git clone https://github.com/jahnavinischal/web_scraping_tutor_assignment.git
cd web_scraping_tutor_assignment
```

### 2. Create a Virtual Environment (optional)
```bash
python -m venv venv
venv\Scripts\activate  # On Windows
# or
source venv/bin/activate  # On Mac/Linux
```

### 3. Install Dependencies
```bash
pip install requirements.txt
```

### 4. Run the Scraper
```bash
python jira_scraper.py --projects HADOOP SPARK KAFKA
```
> The script automatically scrapes 3 Apache projects, handles pagination and stores output under the `/data` directory.

---

## Architecture Overview

### 1. Modules
| Component | Purpose |
|------------|----------|
| `jira_scraper.py` | Core script — orchestrates data fetching, cleaning, and checkpoint management. |
| `/data/raw/` | Stores raw API responses from Jira. |
| `/data/processed/` | Contains cleaned, structured JSONL data for LLM training. |
| `/checkpoints/` | Stores checkpoint files for interrupted runs. |

### 2. Data Flow
```
Apache Jira REST API
      ↓
[ robust_get() ]
      ↓ (handles retries, rate limits, timeouts)
[ fetch_project_issues() ]
      ↓ (pagination + checkpoint resume)
[ save_raw_data() ]
      ↓
[ clean_and_transform() ]
      ↓ (normalize text + enrich derived tasks)
Structured JSONL Output → data/processed/
```

---

## Design Reasoning

1. **API-based scraping (not HTML)**  
   Uses official JIRA REST endpoints for reliable structured access, ensuring faster and cleaner extraction.

2. **Batch fetching with pagination**  
   Fetches 100 issues per request to minimize network calls while respecting rate limits.

3. **Retry + Backoff Strategy**  
   Handles `HTTP 429` and `5xx` gracefully with exponential delay.

4. **Checkpoint Recovery System**  
   Saves `project` and `startAt` index in `/checkpoints`.  
   On restart, resumes exactly where it left off.  
   Deletes checkpoints automatically once project finishes successfully.

5. **Cleaned JSONL Transformation**  
   Each issue is converted into a single structured JSON object.  
   Contains `metadata`, `description`, `comments` and `derived_tasks`.  
   Designed to be **plug-and-play for LLM fine-tuning**.

---

## Edge Cases Handled

| Edge Case | Handling Mechanism |
|------------|--------------------|
| Network timeouts / 5xx errors | Automatic retries with exponential backoff |
| HTTP 429 (rate limit) | Waits dynamically before retrying |
| Malformed or empty data | Safely skipped with warning |
| Partial project completion | Checkpoint stores progress for resume |
| Missing fields | Replaced with "Unknown" safely |
| Script interruption | Resume automatically from last checkpoint |

---

## Optimizations and Reliability Strategies

| Optimization | Description |
|---------------|-------------|
| **Batch pagination** | Reduces API calls from hundreds to a few requests per project |
| **Concurrent-safe checkpointing** | Ensures minimal disk I/O overhead |
| **Streamed JSONL writes** | Avoids memory overflow on large projects |
| **Clean transformation pipeline** | Plain-text cleaning, newline normalization, whitespace trimming |
| **Low redundancy** | Skips already-scraped pages using checkpoint validation |

---

## Potential Future Improvements

| Area | Improvement Idea |
|-------|-------------------|
| **Scalability** | Add multiprocessing or async requests for larger projects |
| **Data Enrichment** | Extract linked issues or commit references |
| **Checkpoint robustness** | Store last successful timestamp instead of just `startAt` |
| **Quality control** | Integrate language filtering or sentiment tagging |
| **Metadata analytics** | Compute stats for reporters, labels or status transitions |

---

## Output Structure
```
data/
 ├── raw/
 │    ├── HADOOP_raw.jsonl
 │    ├── SPARK_raw.jsonl
 │    └── KAFKA_raw.jsonl
 ├── processed/
 │    ├── HADOOP_clean.jsonl
 │    ├── SPARK_clean.jsonl
 │    └── KAFKA_clean.jsonl
 └── checkpoints/
      └── (only if interrupted)
```
Example:
```json
{
  "project": "HADOOP",
  "issue_key": "HADOOP-18234",
  "title": "Fix NullPointerException in YarnScheduler",
  "status": "Resolved",
  "priority": "Major",
  "reporter": "user123",
  "assignee": "dev456",
  "labels": ["scheduler", "bug"],
  "created": "2023-09-15T10:42:11Z",
  "updated": "2023-09-20T08:03:55Z",
  "description": "The YarnScheduler throws NPE when...",
  "comments": ["Looks like a config issue...", "Fixed in latest commit."],
  "derived_tasks": {
    "summarization": "Summarize issue and resolution",
    "classification": "Classify issue type (bug/feature/docs)",
    "qna": "Generate QnA pair from description"
  }
}
```

---

**Author:** Jahnavi Nischal  
