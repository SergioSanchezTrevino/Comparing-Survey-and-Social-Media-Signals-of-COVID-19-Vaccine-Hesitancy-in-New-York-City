"""
Labels every comment in the Reddit pull with Gemini.

Each comment is sent inside its thread:
    [POST]               title and body of the submission
    [PARENT COMMENT]     the comment being replied to (nested replies only)
    [QUOTED IN COMMENT]  text the author quoted with '>' (context only)
    [COMMENT TO LABEL]   the author's own words, the only part that is labeled
The system prompt is prompt.txt. Labels are saved to a checkpoint after every request,
so a run that stops (daily quota, no internet, Ctrl+C) continues where it left off.
When every comment is labeled, the labels are scored against data/human_labels_200.csv.

Reads external/nyc_vh_comments.csv and external/nyc_vh_parent_posts.csv (from
nyc_vh_reddit_collector.py) and writes to external/labels/:
    nyc_vh_comments_labeled.csv   thread text + labels
    reddit_vh_labels.csv          IDs + labels, no text (= data/reddit_vh_labels.csv)
    validation_scores.csv, confusion_matrix_stance.csv, confusion_matrix_policy.csv

Set GEMINI_API_KEY before running.
"""

import collections
import hashlib
import html
import json
import os
import re
import socket
import sys
import time
from pathlib import Path

import ftfy
import pandas as pd
from tqdm import tqdm

# SETTINGS
ROOT = Path(__file__).resolve().parents[2]
COMMENTS_CSV = ROOT / "external" / "nyc_vh_comments.csv"
POSTS_CSV = ROOT / "external" / "nyc_vh_parent_posts.csv"
HAND_LABELS_CSV = ROOT / "data" / "human_labels_200.csv"
PROMPT_FILE = Path(__file__).resolve().parent / "prompt.txt"

TEST_MODE = False            # True labels only the first TEST_COMMENT_COUNT comments
TEST_COMMENT_COUNT = 10
OUT_DIR = ROOT / "external" / ("labels_test" if TEST_MODE else "labels")

API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-3.5-flash-lite"

# Student license limited to 500 requests/day, so comments are batched:
# 24,617 comments / 25 per request = ~985 requests = ~2 days.
COMMENTS_PER_REQUEST = 25
MAX_REQUEST_CHARS = 60_000   # ~15K tokens of thread text per request
MAX_BATCH_SPLITS = 2         # unreadable reply: 25 -> 12/13 -> 6/6/6/7

# Student license per-minute limits are 15 requests and 250K tokens; set slightly under.
MAX_REQUESTS_PER_MINUTE = 12
MAX_TOKENS_PER_MINUTE = 200_000

MAX_TRIES_PER_REQUEST = 5
# 500/502/503/504 = Gemini overloaded: waits 60s, 120s, 240s... (max 10 min each),
# up to SERVER_BUSY_MAX_WAIT_MINUTES per batch, without using up the tries
SERVER_BUSY_CODES = (500, 502, 503, 504)
SERVER_BUSY_MAX_WAIT_MINUTES = 90
OFFLINE_RECHECK_SECONDS = 45
STOP_AFTER_FAILED_REQUESTS = 3

POST_BODY_MAX_CHARS = 1200
LONG_COMMENT_WORDS = 150

# CODEBOOK (enforced on every reply; part of the prompt_version fingerprint)
CODEBOOK = {
    "A_vaccine_stance": ["Willing", "Unsure", "Unwilling", "None"],
    "B_policy": ["Access/rollout frustration", "Supports mandates/NPIs",
                 "Opposes mandates/NPIs", "None"],
    "C_stance_holder": ["Self", "Others", "General"],
    "reason_vaccine_stance": ["never gets vaccines", "safety", "COVID not that bad",
                              "not high risk", "little COVID locally", "development speed",
                              "wait-and-see", "distrust of manufacturers", "other"],
    "reason_policy": ["distrust of government",
                      "Convenience/ Urgency/Desire return to normal", "other"],
}
POLICY_ORDER = ["Supports mandates/NPIs", "Opposes mandates/NPIs",
                "Access/rollout frustration", "None"]

# A / B values that allow each reason field (otherwise null)
VACCINE_REASON_NEEDS_STANCE = ("Unsure", "Unwilling")
POLICY_REASON_NEEDS_POLICY = ("Opposes mandates/NPIs",)

# VH_scale codes (8 = don't know/not sure is not used)
VH_SCALE_VALUES = (1, 2, 3, 4, 5, 6, 7, 9)

GEMINI_LABEL_COLUMNS = ["A_vaccine_stance", "B_policy", "C_stance_holder",
                        "reason_vaccine_stance", "reason_policy", "VH_scale", "AI_rationale"]
# No "None" option: not applicable = blank
BLANK_IF_NOT_APPLICABLE = ("C_stance_holder", "reason_vaccine_stance", "reason_policy")
LABEL_SOURCE_COLUMNS = ["labeled_by_model", "prompt_version"]
FLAG_COLUMNS = ["word_count", "own_words", "is_long_outlier", "low_confidence_match",
                "is_likely_bot"]
THREAD_COLUMNS = ["sample_no", "comment_id", "post_id", "subreddit", "date", "reply_type",
                  "post_title", "post_body", "parent_comment", "quoted_text", "comment_to_label",
                  "full_thread_context", "upvotes", "matched_keywords", "reddit_link"]
OUTPUT_COLUMNS = THREAD_COLUMNS + FLAG_COLUMNS + GEMINI_LABEL_COLUMNS + LABEL_SOURCE_COLUMNS
TEXT_COLUMNS = ["post_title", "post_body", "parent_comment", "quoted_text", "comment_to_label",
                "full_thread_context", "reddit_link", "AI_rationale"]

# Quote-only comments are coded without a request
NOT_SENT_NOTE = "(not sent: no own text)"

SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")


def prompt_fingerprint():
    """Short hash of prompt + codebook, stored on every labeled row."""
    blob = SYSTEM_PROMPT + json.dumps(CODEBOOK, sort_keys=True)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:8]


# THREAD TABLE
QUOTE_LINE_RE = re.compile(r"^\s*(?:>|&gt;)")
QUOTE_PREFIX_RE = re.compile(r"^\s*(?:>|&gt;)+\s?")
DELETED_RE = re.compile(r"^\s*\[(deleted|removed)\]\s*$", re.IGNORECASE)

# Keywords that also match non-vaccine content (surnames, "booster seat")
AMBIGUOUS_KEYWORDS = {"johnson", "booster", "pfizer", "moderna", "j&j"}
VACCINE_ANCHOR_TERMS = ("vaccin", "shot", "dose", "immuniz")
BOT_AUTHOR_NAMES = {"automoderator", "autotldr"}
# "bot" as a name segment or "tldr"; does not match names like "bottom_text"
BOT_NAME_RE = re.compile(r"(?:^|[_\-])bot(?:$|[_\-])|bot$|tldr", re.IGNORECASE)

PARENT_NOT_AVAILABLE = "(parent comment not available)"
PARENT_DELETED = "(parent comment deleted/removed)"


def clean_text(value):
    """ftfy, then HTML entities decoded until none are left (some post text is escaped
    several times: &amp;amp;amp;...). Returns '' for missing values."""
    if not isinstance(value, str) or not value:
        return ""
    out = value.replace("\r\n", "\n").replace("\r", "\n")
    out = ftfy.fix_text(out, uncurl_quotes=False)
    for _ in range(50):
        decoded = html.unescape(out)
        if decoded == out:
            break
        out = decoded
    return out.strip()


def split_quoted_and_own_text(text):
    quoted, own = [], []
    for line in (text or "").splitlines():
        if QUOTE_LINE_RE.match(line):
            quoted.append(QUOTE_PREFIX_RE.sub("", line))
        else:
            own.append(line)
    return "\n".join(quoted).strip(), "\n".join(own).strip()


def matched_only_ambiguous_keywords(matched_keywords, body):
    """Only ambiguous keywords matched and the body has no vaccine anchor word."""
    if not isinstance(matched_keywords, str):
        return False
    keywords = {p.strip().lower() for p in matched_keywords.split(",") if p.strip()}
    if not keywords or not keywords.issubset(AMBIGUOUS_KEYWORDS):
        return False
    text = (body or "").lower()
    return not any(anchor in text for anchor in VACCINE_ANCHOR_TERMS)


def is_likely_bot(author):
    if not isinstance(author, str) or not author:
        return False
    return author.lower() in BOT_AUTHOR_NAMES or bool(BOT_NAME_RE.search(author))


def shorten_text(text, n):
    text = text or ""
    return text if len(text) <= n else text[:n].rstrip() + " …[trimmed]"


def build_thread_table():
    """One row per comment, chronological, with thread context and flag columns."""
    com = pd.read_csv(COMMENTS_CSV, low_memory=False).drop_duplicates(subset="comment_id")
    com = com.sort_values(["created_utc", "comment_id"]).reset_index(drop=True)
    posts = pd.read_csv(POSTS_CSV, low_memory=False).drop_duplicates(subset="post_id")

    com["comment_text"] = com["comment"].map(clean_text)
    split = com["comment_text"].map(split_quoted_and_own_text)
    com["quoted"] = split.map(lambda p: p[0])
    com["own_text"] = split.map(lambda p: p[1])
    com["own_words"] = com["own_text"].str.split().str.len().fillna(0).astype(int)
    com["word_count"] = com["comment"].fillna("").astype(str).str.split().str.len()
    com["is_long_outlier"] = com["word_count"] > LONG_COMMENT_WORDS
    com["low_confidence_match"] = [matched_only_ambiguous_keywords(kw, body) for kw, body
                                   in zip(com["matched_keywords"], com["comment"].fillna(""))]
    com["is_likely_bot"] = com["author"].map(is_likely_bot)
    com["parent_text"] = com["parent_comment_text"].map(clean_text)

    posts["title_disp"] = posts["title"].map(clean_text)
    posts["body_disp"] = posts["selftext"].map(clean_text)
    post_lookup = posts.set_index("post_id")[["title_disp", "body_disp"]].to_dict("index")

    rows = []
    for i, r in enumerate(com.to_dict("records")):
        p = post_lookup.get(r["link_id"], {"title_disp": "(post not found)", "body_disp": ""})
        body = "" if DELETED_RE.match(p["body_disp"]) else p["body_disp"]
        body = shorten_text(body, POST_BODY_MAX_CHARS)
        top_level = str(r["parent_id"]).startswith("t3_")

        if top_level:
            parent_disp = ""
        elif not r["parent_text"].strip():
            parent_disp = PARENT_NOT_AVAILABLE
        elif DELETED_RE.match(r["parent_text"]):
            parent_disp = PARENT_DELETED
        else:
            parent_disp = r["parent_text"]

        context = [f"[POST] {p['title_disp']}"]
        if body:
            context.append(body)
        context.append("")
        if not top_level:
            context += [f"[PARENT COMMENT]\n{parent_disp}", ""]
        if r["quoted"]:
            context += [f"[QUOTED IN COMMENT]\n{r['quoted']}", ""]
        context.append(f"[COMMENT TO LABEL]\n{r['own_text']}")

        post_id = str(r["link_id"]).replace("t3_", "")
        rows.append({
            "sample_no": i + 1,
            "comment_id": r["comment_id"],
            "post_id": post_id,
            "subreddit": r["subreddit"],
            "date": str(r["created_date"])[:10],
            "reply_type": "reply to post" if top_level else "reply to comment",
            "post_title": p["title_disp"],
            "post_body": body,
            "parent_comment": parent_disp,
            "quoted_text": r["quoted"],
            "comment_to_label": r["own_text"],
            "full_thread_context": "\n".join(context),
            "upvotes": r["upvotes"],
            "matched_keywords": r["matched_keywords"],
            "reddit_link": f"https://www.reddit.com/r/nyc/comments/{post_id}/_/"
                           f"{str(r['comment_id']).replace('t1_', '')}/",
            "word_count": r["word_count"],
            "own_words": r["own_words"],
            "is_long_outlier": bool(r["is_long_outlier"]),
            "low_confidence_match": bool(r["low_confidence_match"]),
            "is_likely_bot": bool(r["is_likely_bot"]),
        })

    table = pd.DataFrame(rows)
    for col in GEMINI_LABEL_COLUMNS + LABEL_SOURCE_COLUMNS:
        table[col] = pd.Series([None] * len(table), dtype="object")
    print(f"{len(table):,} comments, {table['date'].min()} to {table['date'].max()}; "
          f"flagged {int(table['is_likely_bot'].sum())} likely bots, "
          f"{int(table['low_confidence_match'].sum()):,} low-confidence keyword matches, "
          f"{int(table['is_long_outlier'].sum()):,} over {LONG_COMMENT_WORDS} words.")
    return table[OUTPUT_COLUMNS]


# CHECKPOINT
CHECKPOINT = OUT_DIR / "labels_checkpoint.pkl"


def save_checkpoint(df):
    done = df["A_vaccine_stance"].notna()
    tmp = CHECKPOINT.with_suffix(".tmp")
    df.loc[done, ["comment_id"] + GEMINI_LABEL_COLUMNS + LABEL_SOURCE_COLUMNS].to_pickle(tmp)
    os.replace(tmp, CHECKPOINT)


def restore_checkpoint(df):
    if not CHECKPOINT.exists():
        return 0
    ck = pd.read_pickle(CHECKPOINT).drop_duplicates(subset="comment_id", keep="last")
    ck = ck.set_index("comment_id")
    hit = df["comment_id"].isin(ck.index)
    for col in GEMINI_LABEL_COLUMNS + LABEL_SOURCE_COLUMNS:
        vals = ck[col].reindex(df.loc[hit, "comment_id"]).values
        df.loc[hit, col] = pd.Series([None if pd.isna(v) else v for v in vals],
                                     index=df.index[hit], dtype="object")
    return int(hit.sum())


# GEMINI
class DailyQuotaExhausted(Exception):
    """Daily request quota used up; `partial` keeps labels already returned for the batch."""

    def __init__(self, message, partial=None):
        super().__init__(message)
        self.partial = dict(partial or {})


class UnreadableResponse(ValueError):
    """Model reply is not usable JSON."""


_client = None
_types = None
_last_call_at = [0.0]
_token_log = collections.deque()          # [time, tokens] for the last minute


def get_gemini_client():
    global _client, _types
    if _client is None:
        from google import genai
        from google.genai import types
        _client = genai.Client(api_key=API_KEY)
        _types = types
    return _client


def estimate_tokens(request_text, n_comments):
    """Slightly high estimate; replaced by the real count after the reply."""
    return int((len(SYSTEM_PROMPT) + len(request_text)) / 3.5) + 120 * n_comments


def wait_for_rate_limit(estimated_tokens):
    """Waits until one more request fits under both per-minute limits."""
    wait = _last_call_at[0] + 60.0 / MAX_REQUESTS_PER_MINUTE - time.time()
    if wait > 0:
        time.sleep(wait)
    while True:
        now = time.time()
        while _token_log and now - _token_log[0][0] >= 60:
            _token_log.popleft()
        used = sum(tokens for _, tokens in _token_log)
        if not _token_log or used + estimated_tokens <= MAX_TOKENS_PER_MINUTE:
            break
        time.sleep(max(1.0, 60 - (now - _token_log[0][0])))
    _last_call_at[0] = time.time()
    _token_log.append([_last_call_at[0], estimated_tokens])


def has_internet(timeout=3.0):
    for host, port in (("8.8.8.8", 53), ("1.1.1.1", 53)):
        try:
            socket.create_connection((host, port), timeout=timeout).close()
            return True
        except OSError:
            continue
    return False


def read_api_error(e):
    """(http_status, suggested_retry_seconds, is_daily_quota) from a Gemini error."""
    text = str(e)
    m = re.match(r"^\s*(\d{3})\b", text)
    code = int(m.group(1)) if m else None
    m = re.search(r"'retryDelay':\s*'([\d.]+)s'", text)
    retry_delay = float(m.group(1)) if m else None
    daily = code == 429 and bool(re.search(r"PerDay|per day|daily", text, re.IGNORECASE))
    return code, retry_delay, daily


def validate_vh_scale(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return None
    return n if n in VH_SCALE_VALUES else None


# The model sometimes cuts a category to 20 characters ("Convenience/ Urgency",
# "distrust of govt"); if it can only mean one listed value, that value is kept.
ABBREVIATIONS = {"govt": "government", "gov't": "government"}
MIN_SHORTENED_CHARS = 10


def _squash(text):
    return re.sub(r"\s+", "", text.lower())


def expand_shortened_value(value, allowed):
    """The one allowed value that `value` is the start of, else None."""
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    for short, full in ABBREVIATIONS.items():
        text = re.sub(rf"(?<![a-z]){re.escape(short)}(?![a-z])", full, text)
    squashed = _squash(text)
    if len(squashed) < MIN_SHORTENED_CHARS:
        return None
    matches = [a for a in allowed if _squash(a).startswith(squashed)]
    return matches[0] if len(matches) == 1 else None


def enforce_codebook(raw, row_label):
    """Keeps only listed values, applies gating. Raises ValueError if A or B is unusable
    so the comment is asked for again."""
    missing = [k for k in GEMINI_LABEL_COLUMNS if k not in raw]
    if missing:
        raise ValueError(f"response missing keys {missing}")
    labels = {k: raw.get(k) for k in GEMINI_LABEL_COLUMNS}

    for field in BLANK_IF_NOT_APPLICABLE:
        v = labels[field]
        if isinstance(v, str) and v.strip().lower() in ("none", "null", "n/a", ""):
            labels[field] = None

    for field, allowed in CODEBOOK.items():
        v = labels[field]
        if v is not None and v not in allowed:
            labels[field] = expand_shortened_value(v, allowed)
            if labels[field] is None:
                print(f"[{row_label}] {field}={v!r} is not a listed value; cleared.",
                      file=sys.stderr)

    a, b = labels["A_vaccine_stance"], labels["B_policy"]
    if a is None or b is None:
        raise ValueError(f"unusable A_vaccine_stance/B_policy in response: {raw!r}"[:300])

    # Gating rules from the prompt
    if a == "None":
        labels["C_stance_holder"] = None
    if a not in VACCINE_REASON_NEEDS_STANCE:
        labels["reason_vaccine_stance"] = None
    if b not in POLICY_REASON_NEEDS_POLICY:
        labels["reason_policy"] = None
    labels["VH_scale"] = validate_vh_scale(labels["VH_scale"])
    if labels["C_stance_holder"] != "Self":
        labels["VH_scale"] = None

    r = labels["AI_rationale"]
    labels["AI_rationale"] = None if r is None else str(r).strip()[:20]
    return labels


def build_request_text(items):
    """Each comment in its own block tagged with its comment_id (answers matched by id)."""
    parts = [f"There are {len(items)} items below. Return a JSON array of exactly "
             f"{len(items)} objects, one per item, in the same order."]
    for it in items:
        parts.append(f"===== ITEM {it['comment_id']} =====\n{it['context']}\n"
                     f"===== END ITEM {it['comment_id']} =====")
    return "\n\n".join(parts)


def read_batch_response(reply_text, items):
    """{comment_id: raw labels} for every item answered. Raises UnreadableResponse if the
    reply is not usable JSON."""
    try:
        data = json.loads(reply_text)
    except (TypeError, ValueError) as e:
        raise UnreadableResponse(
            f"reply is not valid JSON ({e}); it starts {str(reply_text)[:120]!r}") from e
    if isinstance(data, dict):   # {"results": [...]} or a single bare object
        lists = [v for v in data.values() if isinstance(v, list)]
        data = lists[0] if len(lists) == 1 else [data]
    if not isinstance(data, list):
        raise UnreadableResponse(f"reply is not a JSON array: {str(data)[:120]!r}")

    wanted = {it["comment_id"] for it in items}
    found = {}
    for obj in data:
        if not isinstance(obj, dict):
            continue
        cid = str(obj.get("id", "")).strip()
        if cid in wanted and cid not in found:   # first answer for an id wins
            found[cid] = obj
    if not found and len(items) == 1 and len(data) == 1 and isinstance(data[0], dict):
        found[items[0]["comment_id"]] = data[0]
    return found


def send_to_gemini(client, request_text):
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[SYSTEM_PROMPT, request_text],
        config=_types.GenerateContentConfig(
            response_mime_type="application/json", temperature=0.0),
    )
    used = getattr(getattr(response, "usage_metadata", None), "total_token_count", None)
    if isinstance(used, (int, float)) and used > 0 and _token_log:
        _token_log[-1][1] = int(used)   # replace the estimate with the real count
    return response.text


def label_comment_batch(items, depth=0):
    """Several comments -> {comment_id: labels}.

    Missing or unusable answers are asked for again (up to MAX_TRIES_PER_REQUEST requests).
    An unreadable reply splits the batch in half (up to MAX_BATCH_SPLITS times).
    Anything still unlabeled comes back blank with AI_rationale = "ERR:..." and is retried
    on the next run."""
    client = get_gemini_client()
    tag = f"rows {items[0]['row_no']}-{items[-1]['row_no']}"
    results, todo = {}, list(items)
    attempt = unreadable = busy_waits = 0
    busy_waited = 0.0
    note = "ERR:no answer"

    while todo and attempt < MAX_TRIES_PER_REQUEST:
        attempt += 1
        request_text = build_request_text(todo)
        wait_for_rate_limit(estimate_tokens(request_text, len(todo)))
        try:
            raw_by_id = read_batch_response(send_to_gemini(client, request_text), todo)
        except Exception as e:
            code, retry_delay, daily = read_api_error(e)

            # Offline: attempt not counted, wait for the connection and resend
            if not has_internet():
                attempt -= 1
                print(f"[{tag}] no internet connection, paused.", file=sys.stderr)
                while not has_internet():
                    time.sleep(OFFLINE_RECHECK_SECONDS)
                continue

            if daily:
                raise DailyQuotaExhausted(str(e)[:500], partial=results) from e

            if code in SERVER_BUSY_CODES and busy_waited < SERVER_BUSY_MAX_WAIT_MINUTES * 60:
                attempt -= 1
                wait = min(60 * 2 ** busy_waits, 600)
                busy_waits += 1
                busy_waited += wait
                print(f"[{tag}] Gemini busy (code {code}), waiting {wait:.0f}s.", file=sys.stderr)
                time.sleep(wait)
                continue

            note = f"ERR:{code}" if code is not None else f"ERR:{type(e).__name__}"
            print(f"[{tag}] attempt {attempt}/{MAX_TRIES_PER_REQUEST} failed (code={code}): "
                  f"{type(e).__name__}: {str(e)[:400]}", file=sys.stderr)

            if isinstance(e, UnreadableResponse):
                # Temperature 0 gives the same reply again, so the request is split instead
                if len(todo) > 1 and depth < MAX_BATCH_SPLITS:
                    mid = len(todo) // 2
                    for half in (todo[:mid], todo[mid:]):
                        try:
                            results.update(label_comment_batch(half, depth + 1))
                        except DailyQuotaExhausted as q:
                            q.partial = {**results, **q.partial}
                            raise
                    return results
                unreadable += 1
                if unreadable >= 2:
                    break
                continue
            if code == 429:
                time.sleep((retry_delay if retry_delay is not None else 30.0) + 2.0)
            else:
                time.sleep(2 * attempt)
            continue

        still_missing = []
        for it in todo:
            raw = raw_by_id.get(it["comment_id"])
            if raw is None:
                still_missing.append(it)
                note = "ERR:not returned"
                continue
            try:
                results[it["comment_id"]] = enforce_codebook(raw, f"row {it['row_no']}")
            except ValueError as e:
                still_missing.append(it)
                note = "ERR:bad labels"
                print(f"[row {it['row_no']}] unusable labels ({str(e)[:200]})", file=sys.stderr)
        todo = still_missing

    for it in todo:
        results[it["comment_id"]] = {k: None for k in GEMINI_LABEL_COLUMNS} | {"AI_rationale": note}
    return results


def write_labels_to_row(df, idx, labels):
    for col in GEMINI_LABEL_COLUMNS:
        df.at[idx, col] = labels.get(col)
    if labels.get("A_vaccine_stance") is not None:
        df.at[idx, "labeled_by_model"] = MODEL_NAME
        df.at[idx, "prompt_version"] = prompt_fingerprint()


def make_batches(df, pending):
    """Pending rows grouped into requests of at most COMMENTS_PER_REQUEST comments and
    MAX_REQUEST_CHARS characters."""
    batches, current, chars = [], [], 0
    for i in pending:
        n = len(str(df.at[i, "full_thread_context"]))
        if current and (len(current) >= COMMENTS_PER_REQUEST or chars + n > MAX_REQUEST_CHARS):
            batches.append(current)
            current, chars = [], 0
        current.append(i)
        chars += n
    if current:
        batches.append(current)
    return batches


def label_all_comments(df):
    """Fills df's label columns in place."""
    def pending_rows():
        return [i for i in df.index if df.at[i, "A_vaccine_stance"] is None]

    # Quote-only comments have no own words to code
    for i in pending_rows():
        if not str(df.at[i, "comment_to_label"] or "").strip():
            write_labels_to_row(df, i, {"A_vaccine_stance": "None", "B_policy": "None",
                                        "AI_rationale": "no own text"})
            df.at[i, "labeled_by_model"] = NOT_SENT_NOTE

    pending = pending_rows()
    if not pending:
        return
    if not API_KEY:
        print("Set GEMINI_API_KEY to label the comments.", file=sys.stderr)
        return
    batches = make_batches(df, pending)
    print(f"{len(pending):,} comments to label with {MODEL_NAME} in {len(batches):,} requests "
          f"(prompt version {prompt_fingerprint()}).")

    failed_in_a_row = 0
    bar = tqdm(total=len(pending), unit="comment")
    try:
        for rows in batches:
            items = [{"comment_id": df.at[i, "comment_id"], "row_no": df.at[i, "sample_no"],
                      "context": str(df.at[i, "full_thread_context"])} for i in rows]
            try:
                results = label_comment_batch(items)
            except DailyQuotaExhausted as q:
                for i, it in zip(rows, items):
                    if it["comment_id"] in q.partial:
                        write_labels_to_row(df, i, q.partial[it["comment_id"]])
                print(f"\nDaily quota used up ({q}). Run again after it resets to continue.",
                      file=sys.stderr)
                break

            n_ok = 0
            for i, it in zip(rows, items):
                write_labels_to_row(df, i, results[it["comment_id"]])
                n_ok += results[it["comment_id"]]["A_vaccine_stance"] is not None
            bar.update(len(rows))
            save_checkpoint(df)

            failed_in_a_row = 0 if n_ok else failed_in_a_row + 1
            if failed_in_a_row >= STOP_AFTER_FAILED_REQUESTS:
                print(f"\n{failed_in_a_row} requests in a row returned no usable labels. "
                      f"Check the API key, model name and quota, then run again.", file=sys.stderr)
                break
    except KeyboardInterrupt:
        print("\nInterrupted. Run again to continue.", file=sys.stderr)
    finally:
        bar.close()
        save_checkpoint(df)


# SCORING AGAINST THE HAND LABELS
def cohen_kappa(human, model):
    observed = (human.values == model.values).mean()
    labels = set(human) | set(model)
    chance = sum((human == c).mean() * (model == c).mean() for c in labels)
    return (observed - chance) / (1 - chance) if chance < 1 else float("nan")


def per_class_scores(human, model, classes):
    rows = []
    for c in classes:
        hit = int(((model == c) & (human == c)).sum())
        predicted, actual = int((model == c).sum()), int((human == c).sum())
        precision = hit / predicted if predicted else float("nan")
        recall = hit / actual if actual else float("nan")
        f1 = (2 * precision * recall / (precision + recall)
              if predicted and actual and (precision + recall) else float("nan"))
        rows.append((c, precision, recall, f1, actual))
    return rows


def reason_match_scores(h_reason, g_stance, g_rv, g_rp):
    """A row matches when the human reason equals either Gemini reason field. Rows where
    Gemini coded Willing/None with no reason in either field are left out."""
    scope = ~(g_stance.isin(["Willing", "None"]) & (g_rv == "") & (g_rp == ""))
    match = (g_rv == h_reason) | (g_rp == h_reason)
    given = h_reason != ""
    tp = int((scope & given & match).sum()); fn = int((scope & given & ~match).sum())
    fp = int((scope & ~given & ~match).sum())
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * p * r / (p + r) if tp and (p + r) else float("nan")
    return p, r, f1, int(scope.sum())


def score_against_hand_labels(table):
    """Scores every hand-labeled comment; writes the scores and both confusion matrices."""
    human = pd.read_csv(HAND_LABELS_CSV, keep_default_na=False, dtype=str).set_index("comment_id")
    model = table.set_index("comment_id")[GEMINI_LABEL_COLUMNS].fillna("").astype(str)
    ids = [i for i in human.index if i in model.index and model.at[i, "A_vaccine_stance"] != ""]
    human, model = human.loc[ids], model.loc[ids]

    rows = []
    for field, order in (("A_vaccine_stance", CODEBOOK["A_vaccine_stance"]), ("B_policy", POLICY_ORDER)):
        h, g = human[field], model[field]
        per_class = per_class_scores(h, g, order)
        rows += [(field, *r) for r in per_class]
        rows.append((field, "accuracy", (h == g).mean(), None, None, len(ids)))
        macro = pd.DataFrame(per_class).iloc[:, 1:4].mean()
        rows.append((field, "macro average", *macro, len(ids)))
        rows.append((field, "Cohen's kappa", cohen_kappa(h, g), None, None, len(ids)))
        if field == "A_vaccine_stance":
            hn, gn = h.isin(["Unsure", "Unwilling"]), g.isin(["Unsure", "Unwilling"])
            tp = int((hn & gn).sum())
            p, r = tp / gn.sum(), tp / hn.sum()
            rows.append((field, "Unsure + Unwilling", p, r, 2 * p * r / (p + r), int(hn.sum())))
        conf = pd.crosstab(g, h).reindex(index=order, columns=order).fillna(0).astype(int)
        conf.index.name, conf.columns.name = "Gemini (rows)", None
        name = "stance" if field == "A_vaccine_stance" else "policy"
        conf.to_csv(OUT_DIR / f"confusion_matrix_{name}.csv")
        print(f"\n{field} (rows Gemini, columns human)\n{conf.to_string()}")

    rows.append(("reason (D_reason vs either Gemini reason)", "match",
                 *reason_match_scores(human["D_reason"], model["A_vaccine_stance"],
                                      model["reason_vaccine_stance"], model["reason_policy"])))
    scores = pd.DataFrame(rows, columns=["field", "class", "precision", "recall", "F1", "n"])
    scores[["precision", "recall", "F1"]] = scores[["precision", "recall", "F1"]].round(4)
    scores.to_csv(OUT_DIR / "validation_scores.csv", index=False)
    print(f"\nScores against {len(ids)} hand labels\n{scores.to_string(index=False)}")


# RUN
def run_pipeline():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table = build_thread_table()
    if TEST_MODE:
        table = table.head(TEST_COMMENT_COUNT).copy()
    restored = restore_checkpoint(table)
    if restored:
        print(f"{restored:,} labeled comments restored from the checkpoint.")

    label_all_comments(table)
    table.to_csv(OUT_DIR / "nyc_vh_comments_labeled.csv", index=False, encoding="utf-8-sig")
    table.drop(columns=TEXT_COLUMNS).to_csv(OUT_DIR / "reddit_vh_labels.csv", index=False)

    done = int(table["A_vaccine_stance"].notna().sum())
    print(f"\n{done:,} of {len(table):,} comments labeled. Files are in {OUT_DIR}")
    if done == len(table):
        score_against_hand_labels(table)
    return table


if __name__ == "__main__":
    run_pipeline()
