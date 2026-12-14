# Comparing Survey and Social Media Signals of COVID-19 Vaccine Hesitancy in New York City: BRFSS and LLM-Labeled Reddit Comments

Sergio Sanchez Treviño, Rochester Institute of Technology, Department of Industrial and Systems Engineering

This contains codes, Reddit comment (with label) details and summary BRFSS tables to compare levels of vaccine hesitancy expressed in Reddit comments (r/nyc) with those of the 2021 New York BRFSS survey (for NYC). Gemini (`gemini-3.5-flash-lite`) labelled 24,617 comments from r/nyc (containing a vaccine related word) between 2021-01-10 and 2022-02-08 – giving information on vaccine, policy positions and who expressed these views and why. Labels were validated using 200 manually labelled comments.

Comments (and parent comments) were retrieved from the Arctic Shift website on 2026-09-15 and 2026-09-16 respectively. Gemini labelling completed on 2026-11-12.

## What is in the record

| Included | Not included |
|---|---|
| Comment IDs, post IDs, dates, upvote counts, keyword and bot flags, and all labels | Comment and post text, usernames, links |
| The 200 hand labels (IDs and labels) | BRFSS respondent-level data (raw or cleaned) |
| All code: collection, sampling, labeling (with the exact prompt), BRFSS table, models and charts, analysis | The Gemini API key |
| BRFSS NYC respondents counted by month, Table 1 and model scores | |
| Validation scores, confusion matrices, figures and summary tables | |

Reddit comments are not re-distributed. `code/reddit/nyc_vh_reddit_collector.py` re-retrieves comments (same subreddit, keywords and time period) from Arctic Shift. Arctic Shift provides the facility to retrieve comments using their unique IDs (`/api/comments/ids`). The 2021 New York BRFSS file was supplied by the New York State Department of Health.

Non-shareable information (including retrieved Reddit comments, BRFSS files and derived table of BRFSS respondents) is stored in a top-level `external/` directory. Code accesses and saves information to and from this directory – this information is not included in this record.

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
  brfss_visuals/                         charts from step 4: VH distribution, confusion matrices, feature importance, decision trees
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

For analysis, rows with `is_likely_bot` and/or `low_confidence_match` were removed. For the stance-bearing subset, comments with a vaccine stance of `None` were also removed.

`data/human_labels_200.csv` contains `hand_sample_no`, `comment_id`, `A_vaccine_stance`, `B_policy`, `C_stance_holder`, `D_reason` (single reason – compared with either of Gemini's reason fields) and `other_flags` (sarcasm). Comments are the first 200 comments from a randomly selected (seed = 28) subset of those retrieved.

`results/tables/brfss_nyc_monthly.csv` provides statistics for the number of NYC BRFSS respondents who answered the BRFSS vaccination intention question – split into willing (`n_willing`), not willing (`n_not_willing`, unsure + unwilling) and proportion not willing (`not_willing_share`), out of `n_respondents`. Data is provided for months from Feb 2021 to Jan 2022. Jan 2021 (with 15 NYC respondents) was excluded (see Ethics and data use).

## Labelling

Gemini (`gemini-3.5-flash-lite`) labelled 25 comments at a time (temperature 0). For each comment, both the post and parent comment were provided to Gemini along with any text quoted from comments. Only text written by the comment author was labelled. All 24,617 comments were labelled. The labelling prompt is given in `code/reddit/prompt.txt`. Along with the codebook, this defines `prompt_version` (`b11a154b`). Vaccine stance classes (Willing, Unsure, Unwilling) correspond to BRFSS intention categories (1-2, 3-5, 6-7).

The prompt and labelling guidelines were developed by Sergio Sanchez Treviño based on his understanding of patterns of vaccine hesitancy comments on r/nyc (developed through extensive reading of relevant threads).

## Validation

The 200 comments used for validation (`data/human_labels_200.csv`) were randomly selected from the retrieved comments. All were labelled by one person (Sergio Sanchez Treviño). As only one person labelled these comments, inter-rater reliability could not be analysed. Instead, below we show agreement between Gemini and this person.

| | Precision | Recall | F1 | n (human) |
|---|---|---|---|---|
| Willing | 0.93 | 0.88 | 0.90 | 150 |
| Unsure | 1.00 | 0.19 | 0.32 | 16 |
| Unwilling | 0.47 | 1.00 | 0.64 | 8 |
| None | 0.47 | 0.69 | 0.56 | 26 |
| Unsure + Unwilling | 0.85 | 0.71 | 0.77 | 24 |

Accuracy of stance labelling was 0.81 (Cohen's Kappa 0.55). Policy labelling accuracy was 0.77 (macro F1 0.76; Kappa 0.67). Reason matching achieved F1 = 0.82. Each minority class has only 8 to 16 manually labelled comments, so a single comment changes the per-class F1 score by around 0.1.

## To reproduce

1. Install packages (Python 3.13) using `pip install -r requirements.txt` – these are the versions used to produce the submitted results.
2. [Optional] To re-label comments (and/or obtain author details – see step 6 below), run `python code/reddit/nyc_vh_reddit_collector.py`. This saves retrieved comments to `external/nyc_vh_comments.csv` and parent posts to `external/nyc_vh_parent_posts.csv`.
3. [Optional] To select comments for manual labelling, run `python code/reddit/select_label_sample.py` which saves a spreadsheet (`external/label_sample_seed28_n400.xlsx`) containing the randomly selected 400 comments for labelling. The first 200 comments are labelled and saved in `data/human_labels_200.csv`.
4. [Optional] To label comments, set the `GEMINI_API_KEY` and run `python code/reddit/gemini_reddit_labeling_pipeline.py`. Output files are saved in `external/labels/`. Files `reddit_vh_labels.csv` and the three validation files have the same structure as `data/reddit_vh_labels.csv` and `results/validation/`. Note that Gemini does not always produce identical labels across different runs (even when using temperature 0). API access was via Google Workspace for Education Plus (allowing 500 calls/day). Therefore, to perform a complete run (around 985 calls), you would need two days' allowance. Subsequent runs of the labelling script pick up from where a previous run left off. See above for more details on Gemini labelling.
5. BRFSS: Place BRFSS source files (see `code/brfss/README.md`) in `external/`. Then run `code/brfss/brfss_cleaning_and_models.ipynb` to process them. Output files saved include `external/BRFSS_JH.csv` (along with model output tables and Table 1) and `results/brfss_visuals/`.

   Note that scores for Decision Tree and Random Forest models are generated using the data on which the models were trained (as described in the paper). Only 8 Unsure and 9 Unwilling NYC respondents would be available for testing if a 20% test split was used – therefore treat these models' scores as in-sample maximums. Other models are tested on a separate 20% of data.

   SMOTE+Random Forest scores also depend on the maths library used by NumPy, not only on package versions. Using Anaconda (Windows, MKL) produced the scores submitted. Using the same packages (on Linux, OpenBLAS) produced different scores – NYC macro F1 for Unwilling (4-7) was 0.53 (rather than 0.57) and for Unwilling (5-7) was 0.58 (rather than 0.47). All other numbers in `results/` were reproduced identically.
6. Analysis: run `code/trends_and_brfss_comparison.ipynb`. It needs `external/BRFSS_JH.csv` from step 5; `external/nyc_vh_comments.csv` from step 2 is optional and adds comment authors. It writes the figures, the Reddit and BRFSS monthly tables and `results/summary_numbers.txt`. Without the BRFSS file, `results/tables/brfss_nyc_monthly.csv` holds the monthly NYC series the comparison uses.

## Notes on use

Reddit counts describe comments, not people, and the comments are not a representative sample of New York City residents. Upvote counts were collected once and reflect that moment.

## Use of AI tools

Gemini was used only to label comments, as described above; the 200 validation labels were assigned by hand. AI assistants (Claude, Anthropic) were used to help write and clean the code and documentation, which the author thoroughly reviewed.

## Ethics and data use

Publicly available Reddit comments were accessed (from an archived source). No individuals were contacted and no private information was used – therefore this aspect of our work does not meet the criteria for federally defined human subject research (45 CFR 46.102(e)) and was not submitted for ethics (IRB) review. Here, comment IDs are provided alongside labelled outputs – enabling anyone to verify a labelled comment against the original Reddit comment. Comment text and user names remain on Reddit and at Arctic Shift.

No individual level BRFSS data is provided. The NYS DOH does not allow BRFSS estimates based on fewer than 6 respondents – and further requires that estimates be calculated out of 50 or more respondents. All BRFSS shares and percentages presented here comply with both restrictions. Consequently some groupings were merged for Table 1. As noted above, data for Jan 2021 (with 15 NYC respondents) was excluded from the monthly BRFSS time series.

## License and citation

Code is under the MIT License (`LICENSE`). Data, tables and figures are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please cite this record with the DOI shown on its Zenodo page.
