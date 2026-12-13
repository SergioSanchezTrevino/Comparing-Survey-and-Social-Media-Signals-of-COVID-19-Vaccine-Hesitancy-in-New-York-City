# Comparing Survey and Social Media Signals of COVID-19 Vaccine Hesitancy in New York City: BRFSS and LLM-Labeled Reddit Comments

Sergio Sanchez Treviño and Ruben A. Proaño, Rochester Institute of Technology, Department of Industrial and Systems Engineering

This record holds the code, the Reddit comment IDs with their labels, and aggregate BRFSS tables for a comparison of COVID-19 vaccine hesitancy on Reddit (r/nyc) with the 2021 New York BRFSS survey for New York City. Gemini (`gemini-3.5-flash-lite`) labeled 24,617 r/nyc comments that mention a vaccine keyword (2021-01-10 to 2022-02-08) for vaccine stance, policy stance, stance holder and reasons, and the labels were scored against 200 hand-labeled comments.

The comments were pulled from the Arctic Shift archive on 2026-09-15, with their parent comments added on 2026-09-16. The Gemini labeling run finished on 2026-11-12.

## What is in the record

| Included | Not included |
|---|---|
| Comment IDs, post IDs, dates, upvote counts, keyword and bot flags, and all labels | Comment and post text, usernames, links |
| The 200 hand labels (IDs and labels) | BRFSS respondent-level data (raw or cleaned) |
| All code: collection, sampling, labeling (with the exact prompt), BRFSS table, models and charts, analysis | The Gemini API key |
| BRFSS NYC respondents counted by month, Table 1 and model scores | |
| Validation scores, confusion matrices, figures and summary tables | |

Reddit text is not redistributed. `code/reddit/nyc_vh_reddit_collector.py` repeats the pull from the Arctic Shift archive (same subreddit, keywords and dates), and Arctic Shift's `/api/comments/ids` endpoint returns any comment by its ID. The BRFSS 2021 New York file was provided by the New York State Department of Health.

Files that cannot be shared (the Reddit pull, the BRFSS source files and the respondent table built from them) go in an `external/` folder at the top of the repository. The code reads from and writes to that folder; it is not part of this record.

## Folder contents

```
README.md
LICENSE
requirements.txt
code/
  reddit/
    nyc_vh_reddit_collector.py           1. pulls r/nyc vaccine comments, their posts and parent comments
    select_label_sample.py               2. draws the seeded sample that was hand-labeled
    gemini_reddit_labeling_pipeline.py   3. labels every comment with Gemini, scores against the hand labels
    prompt.txt                           the system prompt sent to Gemini
  brfss/
    brfss_cleaning_and_models.ipynb      4. BRFSS table, COVID-NET and vaccine doses, models, Table 1, BRFSS charts
    README.md                            every BRFSS transformation, inputs and outputs
  trends_and_brfss_comparison.ipynb      5. Reddit trends, Reddit vs BRFSS, label quality
data/
  reddit_vh_labels.csv                   Gemini labels for the 24,617 comments (IDs and labels)
  human_labels_200.csv                   the 200 hand-labeled comments (IDs and labels)
  codebook.md                            categories, reason definitions, stance rules, mapping to the BRFSS scale
results/
  validation/                            validation_scores.csv, confusion_matrix_stance.csv, confusion_matrix_policy.csv
  tables/                                reddit_weekly_metrics.csv, reddit_vs_brfss_monthly.csv, brfss_nyc_monthly.csv,
                                         bucketing_sensitivity.csv, brfss_model_results.csv, brfss_model_results_paper.csv,
                                         table1_vh_nyc.csv, table1_vh_nyc.docx
  brfss_visuals/                         charts from step 4: VH distribution, confusion matrices, feature importance, decision tree
  reddit_brfss_comparison_visuals/       figures from step 5
  summary_numbers.txt                    corpus, levels, trends, label quality and engagement numbers from step 5
```

## Data dictionary

`data/reddit_vh_labels.csv` has one row per comment. Read it with `keep_default_na=False`, because `None` is a category.

| Column | Meaning |
|---|---|
| `sample_no` | chronological index of the comment in the pull (1-24,617) |
| `comment_id`, `post_id` | Reddit IDs (`t1_…` comment; base-36 post ID) |
| `subreddit`, `date` | `nyc`; UTC date of the comment |
| `reply_type` | reply to a post or reply to a comment |
| `upvotes` | comment score at collection time |
| `matched_keywords` | search keywords found in the comment |
| `word_count`, `own_words` | words in the comment; words excluding quoted (`>`) text |
| `is_long_outlier` | more than 150 words |
| `low_confidence_match` | matched only an ambiguous keyword (e.g. "booster", "Johnson") and has no vaccine anchor term |
| `is_likely_bot` | author name looks like a bot (AutoModerator, *bot, tldr) |
| `A_vaccine_stance` | Willing · Unsure · Unwilling · None |
| `B_policy` | Supports mandates/NPIs · Opposes mandates/NPIs · Access/rollout frustration · None |
| `C_stance_holder` | Self · Others · General (blank when the stance is None) |
| `reason_vaccine_stance`, `reason_policy` | reason categories (blank when not applicable) |
| `VH_scale` | 1-7 BRFSS-style intent, only when the author states their own status or intent |
| `labeled_by_model`, `prompt_version` | model, and a fingerprint of the prompt and codebook (`b11a154b`). `(not sent: no own text)` marks a quote-only comment coded None without a request |

The analysis set drops the `is_likely_bot` and `low_confidence_match` rows, and "stance-bearing" also drops `None`.

`data/human_labels_200.csv` has `hand_sample_no`, `comment_id`, `A_vaccine_stance`, `B_policy`, `C_stance_holder`, `D_reason` (one reason, compared with either Gemini reason field) and `other_flags` (sarcasm). The comments are the first 200 of a seeded (seed 28) random sample of the pull.

`results/tables/brfss_nyc_monthly.csv` counts the NYC respondents to the BRFSS vaccination-intent item by interview month: `n_respondents`, `n_willing`, `n_not_willing` (Unsure + Unwilling) and `not_willing_share`. It covers February 2021 to January 2022; January 2021, with 15 NYC respondents, is left out (see Ethics and data use).

## Labeling

Gemini `gemini-3.5-flash-lite` labeled 25 comments per request at temperature 0. Each comment was sent with its post, its parent comment and any quoted text, and only the author's own words were labeled. All 24,617 comments have labels. The prompt is `code/reddit/prompt.txt`; its fingerprint, together with the codebook, is the `prompt_version` value `b11a154b`. Class names (Willing / Unsure / Unwilling) match the BRFSS intent scale at 1-2 / 3-5 / 6-7.

The prompt's categories and rules come from Sergio Sanchez Treviño's knowledge of how vaccine hesitancy shows up on r/nyc, built over hours of reading the subreddit's vaccine threads.

## Validation

The 200 validation comments (`data/human_labels_200.csv`) come from a fully random sample of the pull, and one annotator, Sergio Sanchez Treviño, labeled all of them. With a single annotator, inter-annotator agreement could not be assessed, so the kappa below is Gemini's agreement with him.

| | Precision | Recall | F1 | n (human) |
|---|---|---|---|---|
| Willing | 0.93 | 0.88 | 0.90 | 150 |
| Unsure | 1.00 | 0.19 | 0.32 | 16 |
| Unwilling | 0.47 | 1.00 | 0.64 | 8 |
| None | 0.47 | 0.69 | 0.56 | 26 |
| Unsure + Unwilling | 0.85 | 0.71 | 0.77 | 24 |

Stance accuracy is 0.81 (Cohen's kappa 0.55), policy accuracy 0.77 (macro F1 0.76, kappa 0.67), and reason match F1 0.82. With 8 to 16 hand-labeled comments in each minority class, one comment moves a per-class F1 by about 0.1.

## Reproducing

1. `pip install -r requirements.txt` (Python 3.13). These are the package versions the deposited results were made with.
2. Pull the comments (optional; needed only to re-label or for the author-level view in step 5): `python code/reddit/nyc_vh_reddit_collector.py`. It writes `external/nyc_vh_comments.csv` and `external/nyc_vh_parent_posts.csv`.
3. Draw the hand-labeling sample (optional): `python code/reddit/select_label_sample.py` writes `external/label_sample_seed28_n400.xlsx`, a labeling workbook of the 400 sampled comments; `data/human_labels_200.csv` labels the first 200.
4. Label (optional): set `GEMINI_API_KEY`, then run `python code/reddit/gemini_reddit_labeling_pipeline.py`. It writes to `external/labels/`; `reddit_vh_labels.csv` and the three validation files there have the same layout as `data/reddit_vh_labels.csv` and `results/validation/`. API access came through Google Workspace for Education Plus, which allowed 500 requests a day, so a full run (about 985 requests) needs two days of quota; running the script again continues from its checkpoint. Gemini does not return exactly the same labels on every run, even at temperature 0.
5. BRFSS: put the source files listed in `code/brfss/README.md` in `external/` and run `code/brfss/brfss_cleaning_and_models.ipynb`. It writes `external/BRFSS_JH.csv`, the model tables, Table 1 and `results/brfss_visuals/`.
6. Analysis: run `code/trends_and_brfss_comparison.ipynb`. It needs `external/BRFSS_JH.csv` from step 5; `external/nyc_vh_comments.csv` from step 2 is optional and adds comment authors. It writes the figures, the Reddit and BRFSS monthly tables and `results/summary_numbers.txt`. Without the BRFSS file, `results/tables/brfss_nyc_monthly.csv` holds the monthly NYC series the comparison uses.

## Notes on use

Reddit counts describe comments, not people, and the comments are not a representative sample of New York City residents. Upvote counts were collected once and reflect that moment.

In `brfss_model_results.csv`, Decision Tree and Random Forest are scored on the rows they were fit on, as in the paper. A 20% NYC test split would hold only 8 Unsure and 9 Unwilling respondents, so read those two models' scores as in-sample upper bounds. The other four models are scored on a held-out 20%.

SMOTE + Random Forest also depends on the math library under NumPy. The deposited scores come from Anaconda on Windows (MKL); the same package versions on Linux (OpenBLAS) give NYC macro F1 0.53 instead of 0.57 for Unwilling (4-7) and 0.58 instead of 0.47 for Unwilling (5-7). Every other number in `results/` reproduces exactly.

## Ethics and data use

The Reddit comments are public posts read from an archive. Nobody was contacted and no private information was used, so this part of the study falls outside the federal definition of human-subjects research (45 CFR 46.102(e)) and was not submitted for IRB review. The record shares each comment's ID with its labels, so anyone can check a label against the comment it was given to, while the text and usernames stay on Reddit and Arctic Shift.

No BRFSS respondent-level data is included. NYS DOH does not allow BRFSS estimates from fewer than 6 respondents or out of fewer than 50, so every BRFSS share and percentage in this record meets both limits. Some Table 1 groups are combined for that reason, and January 2021 is left out of the monthly BRFSS series.

## License and citation

Code is under the MIT License (`LICENSE`). Data, tables and figures are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please cite this record with the DOI shown on its Zenodo page.
