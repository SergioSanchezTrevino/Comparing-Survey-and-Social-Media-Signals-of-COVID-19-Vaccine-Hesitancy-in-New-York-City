"""
Draws the seeded random sample of comments that was hand-labeled and writes it as an
Excel workbook for labeling (thread context plus dropdowns for each label).

The pool is the pull minus likely bots, low-confidence keyword matches, comments over
150 words and comments with fewer than 3 words of their own. The pool is sorted by
comment_id before sampling, so the draw depends only on the data and the seed.
data/human_labels_200.csv holds the labels for the first 200 rows of this sample.

Reads external/nyc_vh_comments.csv and external/nyc_vh_parent_posts.csv and writes
external/label_sample_seed28_n400.xlsx.
"""

import pandas as pd
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from gemini_reddit_labeling_pipeline import ROOT, THREAD_COLUMNS, build_thread_table

RANDOM_SEED = 28
SAMPLE_SIZE = 400
MIN_OWN_WORDS = 3
OUT_XLSX = ROOT / "external" / f"label_sample_seed{RANDOM_SEED}_n{SAMPLE_SIZE}.xlsx"

LABEL_OPTIONS = {
    "A_vaccine_stance": ["Willing", "Unsure", "Unwilling", "None"],
    "B_policy": ["Access/rollout frustration", "Supports mandates/NPIs",
                 "Opposes mandates/NPIs", "None"],
    "C_stance_holder": ["Self", "Others", "General"],
    "D_reason": ["never gets vaccines", "safety", "COVID not that bad", "not high risk",
                 "little COVID locally", "development speed", "wait-and-see",
                 "distrust of government", "distrust of manufacturers", "other"],
}

table = build_thread_table()
pool = table[~table["is_likely_bot"] & ~table["low_confidence_match"]
             & ~table["is_long_outlier"] & (table["own_words"] >= MIN_OWN_WORDS)]
print(f"Eligible pool: {len(pool):,} of {len(table):,} comments")

pool = pool.sort_values("comment_id").reset_index(drop=True)
sample = pool.sample(n=SAMPLE_SIZE, random_state=RANDOM_SEED).reset_index(drop=True)
sample["sample_no"] = sample.index + 1

out = sample[THREAD_COLUMNS].copy()
for col in list(LABEL_OPTIONS) + ["other_flags", "notes"]:
    out[col] = ""

with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as xw:
    out.to_excel(xw, sheet_name="to_label", index=False)
    ws = xw.sheets["to_label"]
    wrap = Alignment(wrap_text=True, vertical="top")
    for j, col in enumerate(out.columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = 55 if col == "full_thread_context" else 18
        ws.cell(row=1, column=j).font = Font(bold=True)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap
    for col, values in LABEL_OPTIONS.items():
        letter = get_column_letter(out.columns.get_loc(col) + 1)
        dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{letter}2:{letter}{ws.max_row}")
    ws.freeze_panes = "C2"

print(f"Sampled {len(out)} comments (seed {RANDOM_SEED}): {OUT_XLSX}")
