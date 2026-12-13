"""
Pulls r/nyc comments that mention a vaccine keyword from the Arctic Shift archive, the
posts they were made under, and the text of the comment each nested reply answers.

Writes to external/ at the top of the repository:
    nyc_vh_comments.csv       one row per matched comment, with parent_comment_text
    nyc_vh_parent_posts.csv   one row per post
"""

# %% Settings
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

TEST_MODE = False     # True pulls only TEST_DAYS
TEST_DAYS = 3

SUBREDDIT = "nyc"
KEYWORDS = ["Vaccine", "Vaccines", "Vax", "Pfizer", "Moderna", "Johnson", "Booster", "J&J"]
START_DATE = "2021-01-10"
END_DATE = "2022-02-08"   # inclusive

BASE_URL = "https://arctic-shift.photon-reddit.com"
COMMENTS_SEARCH_URL = f"{BASE_URL}/api/comments/search"
COMMENTS_IDS_URL = f"{BASE_URL}/api/comments/ids"
POSTS_IDS_URL = f"{BASE_URL}/api/posts/ids"
HEADERS = {"User-Agent": "python:nyc-vh-sentiment-research (Arctic Shift collector)"}

PAGE_SIZE = 100          # API max per request
ID_BATCH_SIZE = 500      # API max ids per /api/*/ids request
REQUEST_DELAY = 0.5      # seconds between requests
MAX_RETRIES = 6
BASE_BACKOFF = 5         # seconds, times the attempt number

OUT_DIR = Path(__file__).resolve().parents[2] / "external"
SUFFIX = "_test" if TEST_MODE else ""
COMMENTS_CSV = OUT_DIR / f"nyc_vh_comments{SUFFIX}.csv"
POSTS_CSV = OUT_DIR / f"nyc_vh_parent_posts{SUFFIX}.csv"


# %% Helpers
def get_epoch(date_str, end_of_day=False):
    """YYYY-MM-DD -> UNIX epoch (UTC)."""
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp()) + (86400 if end_of_day else 0)


def iso_from_epoch(ts):
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# Whole-word, case-insensitive; written out instead of \b so "J&J" matches
KEYWORD_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(" + "|".join(re.escape(k) for k in KEYWORDS) + r")(?![A-Za-z0-9])",
    re.IGNORECASE)


def request_with_retry(url, params):
    """GET with retry/backoff, using Arctic Shift's rate-limit reset header."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=25)
        except requests.exceptions.RequestException as e:
            print(f"  Connection error ({e}); retrying (attempt {attempt}/{MAX_RETRIES})", flush=True)
            time.sleep(BASE_BACKOFF * attempt)
            continue
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 429:
            reset_s = resp.headers.get("X-RateLimit-Reset")
            wait = min(float(reset_s) if reset_s else BASE_BACKOFF * attempt, 120)
        else:
            wait = BASE_BACKOFF * attempt
        print(f"  API returned {resp.status_code}; retrying in {wait:.0f}s "
              f"(attempt {attempt}/{MAX_RETRIES})", flush=True)
        time.sleep(wait)
    print(f"  Giving up after {MAX_RETRIES} attempts for params={params}", flush=True)
    return None


# %% Comments: one pass through the subreddit and date range, keywords matched here
def fetch_matching_comments(start_epoch, end_epoch):
    collected, seen_ids = [], set()
    current_after, pages = start_epoch, 0

    while current_after < end_epoch:
        params = {"subreddit": SUBREDDIT, "after": current_after, "before": end_epoch,
                  "limit": PAGE_SIZE, "sort": "asc",
                  "fields": "id,author,created_utc,score,body,link_id,parent_id,subreddit"}
        data = request_with_retry(COMMENTS_SEARCH_URL, params)
        if data is None:
            print("  Stopping: repeated failures fetching this window.", flush=True)
            break
        items = data.get("data", [])
        if not items:
            break

        for item in items:
            cid = item.get("id")
            if not cid or cid in seen_ids:
                continue
            seen_ids.add(cid)
            body = item.get("body") or ""
            if body in ("[deleted]", "[removed]", ""):
                continue
            matches = KEYWORD_PATTERN.findall(body)
            if not matches:
                continue
            collected.append({
                "comment_id": f"t1_{cid}",
                "subreddit": item.get("subreddit", SUBREDDIT),
                "created_utc": item.get("created_utc"),
                "created_date": iso_from_epoch(item.get("created_utc")),
                "author": item.get("author"),
                "upvotes": item.get("score", 0),
                "comment": body,
                "link_id": item.get("link_id"),        # post (t3_...)
                "parent_id": item.get("parent_id"),    # post, or another comment (t1_...)
                "matched_keywords": ", ".join(sorted({m.lower() for m in matches})),
            })

        # Cursor always moves forward, even when many comments share a timestamp
        current_after = max(items[-1]["created_utc"] + 1, current_after + 1)
        pages += 1
        if pages % 20 == 0:
            print(f"  page {pages}, cursor at {iso_from_epoch(current_after)}, "
                  f"{len(collected):,} matches so far", flush=True)
        time.sleep(REQUEST_DELAY)

    return collected


# %% Parent posts
def fetch_parent_posts(link_ids):
    # /api/posts/ids takes bare base36 ids (no "t3_"), comma-separated
    base36_ids = sorted({lid[3:] for lid in link_ids if str(lid).startswith("t3_")})
    posts = []
    for i in range(0, len(base36_ids), ID_BATCH_SIZE):
        batch = base36_ids[i:i + ID_BATCH_SIZE]
        data = request_with_retry(POSTS_IDS_URL, {"ids": ",".join(batch)})
        if data is None:
            print(f"  Could not fetch posts {i}-{i + len(batch)}; skipping.", flush=True)
            continue
        for item in data.get("data", []):
            pid = item.get("id")
            sub = item.get("subreddit", SUBREDDIT)
            posts.append({
                "post_id": f"t3_{pid}",
                "subreddit": sub,
                "created_utc": item.get("created_utc"),
                "created_date": iso_from_epoch(item.get("created_utc")),
                "author": item.get("author"),
                "upvotes": item.get("score", 0),
                "upvote_ratio": item.get("upvote_ratio"),
                "title": item.get("title", ""),
                "selftext": item.get("selftext", ""),
                "num_comments": item.get("num_comments"),
                "permalink": f"https://www.reddit.com/r/{sub}/comments/{pid}/",
            })
        time.sleep(REQUEST_DELAY)
    return posts


# %% Parent comments (the comment a nested reply answers)
def fetch_comment_text(bare_ids):
    """{t1_<id>: body} for base36 comment ids."""
    bare_ids = sorted(set(bare_ids))
    fetched = {}
    for i in range(0, len(bare_ids), ID_BATCH_SIZE):
        batch = bare_ids[i:i + ID_BATCH_SIZE]
        data = request_with_retry(COMMENTS_IDS_URL, {"ids": ",".join(batch)})
        if data is None:
            print(f"  Could not fetch comments {i}-{i + len(batch)}; skipping.", flush=True)
            continue
        for item in data.get("data", []):
            if item.get("id"):
                fetched[f"t1_{item['id']}"] = item.get("body", "")
        time.sleep(REQUEST_DELAY)
    return fetched


def add_parent_comment_text(comments_df):
    """Parents already in the pull are joined directly; the rest are fetched by id."""
    df = comments_df.copy()
    parent_ids = set(df.loc[df["parent_id"].astype(str).str.startswith("t1_"), "parent_id"])
    in_pull = dict(zip(df["comment_id"], df["comment"]))
    lookup = {pid: in_pull[pid] for pid in parent_ids if pid in in_pull}
    missing = sorted(parent_ids - set(lookup))
    print(f"  {len(parent_ids):,} parent comments: {len(lookup):,} in the pull, "
          f"{len(missing):,} to fetch", flush=True)
    lookup.update(fetch_comment_text([pid[3:] for pid in missing]))
    df["parent_comment_text"] = df["parent_id"].map(lookup)
    return df


# %% Run
def main():
    start_epoch = get_epoch(START_DATE)
    end_epoch = (start_epoch + TEST_DAYS * 86400 if TEST_MODE
                 else get_epoch(END_DATE, end_of_day=True))
    print(f"Collecting r/{SUBREDDIT} comments from {START_DATE} matching: {', '.join(KEYWORDS)}",
          flush=True)

    comments_df = pd.DataFrame(fetch_matching_comments(start_epoch, end_epoch))
    if comments_df.empty:
        print("No matching comments found.", flush=True)
        return
    comments_df = comments_df.sort_values("created_utc").reset_index(drop=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    comments_df.to_csv(COMMENTS_CSV, index=False, encoding="utf-8")
    print(f"{len(comments_df):,} matching comments saved to {COMMENTS_CSV}", flush=True)

    posts_df = pd.DataFrame(fetch_parent_posts(comments_df["link_id"].dropna().unique()))
    posts_df = posts_df.drop_duplicates(subset="post_id").reset_index(drop=True)
    posts_df.to_csv(POSTS_CSV, index=False, encoding="utf-8")
    print(f"{len(posts_df):,} parent posts saved to {POSTS_CSV}", flush=True)

    comments_df = add_parent_comment_text(comments_df)
    comments_df.to_csv(COMMENTS_CSV, index=False, encoding="utf-8")
    print(f"Parent comment text added to {COMMENTS_CSV}", flush=True)


if __name__ == "__main__":
    main()
