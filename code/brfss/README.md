# BRFSS (New York 2021)

`brfss_cleaning_and_models.ipynb` turns the New York State 2021 BRFSS respondent file into the table used in the paper, fits the vaccine-hesitancy models, builds Table 1 and draws the BRFSS charts. Each section works on the dataframe left by the section before it, so the notebook runs top to bottom with no intermediate files.

No BRFSS data or other source data is included in this record. The notebook reads the files listed under Inputs from `external/` at the top of the repository and saves the finished respondent table once, as `external/BRFSS_JH.csv`, for `code/trends_and_brfss_comparison.ipynb`. That file has one row per survey respondent, so keep it out of any upload. Model results and Table 1 go to `results/tables/` and the charts to `results/brfss_visuals/`.

## Inputs (not included)

```
external/
  BRFSS/ny21finl_countyzip.sas7bdat
  SVI/SoVI0610_NY_268172388918363520.csv
  Census Tracts/TRACT_ZIP_032021.xlsx
  Sheets/NYVotes2020.csv
  Sheets/Weekly_Rates_of_Laboratory-Confirmed_COVID-19_Hospitalizations_from_the_COVID-NET_Surveillance_System_20260212.csv
  Sheets/time_series_covid19_vaccine_doses_admin_US.csv
```

| File | What it is | Where to get it |
|---|---|---|
| `ny21finl_countyzip.sas7bdat` | New York State BRFSS 2021 respondent file with county (`CTYCODE2`) and ZIP (`ZIPCODE1`); 39,095 respondents | New York State Department of Health |
| `SoVI0610_NY_268172388918363520.csv` | Social Vulnerability Index (SoVI, 2006-2010) for New York 2010 census tracts | [New York State Department of State, Geographic Information Gateway: Social Vulnerability Index](https://opdgig.dos.ny.gov/datasets/social-vulnerability-index/about) |
| `TRACT_ZIP_032021.xlsx` | HUD-USPS tract-to-ZIP crosswalk, March 2021 | [HUD USER, USPS ZIP Code Crosswalk Files](https://www.huduser.gov/portal/datasets/usps_crosswalk.html) |
| `NYVotes2020.csv` | New York 2020 presidential results by county and party line, saved as CSV with a county FIPS column added | [New York State Board of Elections, 2020 general election results, President and Vice President (certified December 3, 2020)](https://www.elections.ny.gov/NYSBOE/elections/2020/General/2020President.xlsx) |
| `Weekly_Rates_of_Laboratory-Confirmed_COVID-19_Hospitalizations_...csv` | CDC COVID-NET weekly hospitalization rates, downloaded 2026-02-12 | [CDC, Weekly Rates of Laboratory-Confirmed COVID-19 Hospitalizations from the COVID-NET Surveillance System](https://data.cdc.gov/Public-Health-Surveillance/Weekly-Rates-of-Laboratory-Confirmed-COVID-19-Hosp/6jg4-xsqq) |
| `time_series_covid19_vaccine_doses_admin_US.csv` | Johns Hopkins cumulative vaccine doses administered, by day | [Johns Hopkins Centers for Civic Impact, COVID-19 vaccine data](https://github.com/govex/COVID-19) |

## Outputs

| File | Contents |
|---|---|
| `external/BRFSS_JH.csv` | 39,095 respondents, 84 columns |
| `results/tables/brfss_model_results.csv` | accuracy and macro F1 for every model on the three NYC binary targets |
| `results/tables/brfss_model_results_paper.csv` | the same macro F1 scores as a model × target table |
| `results/tables/table1_vh_nyc.csv` | Table 1, aggregate counts only |
| `results/tables/table1_vh_nyc.docx` | Table 1, formatted |
| `results/brfss_visuals/` | the charts in section 5 |

In `BRFSS_JH.csv`, 10,540 respondents answered the vaccine-intention question (`VH_Num` not missing). 6,389 live in the five NYC counties (`is_NYC`), and 1,608 of them answered the question. Interviews run from 2021-01-10 to 2022-02-08.

## 1. Cleaning

ZIP codes. `ZIPCODE1` becomes a string, left-padded with zeros to 5 digits.

Survey variables. Most get a text version and a numeric version, and yes / no numeric versions use +1 / -1.

| Output column(s) | BRFSS variable | Rule |
|---|---|---|
| `VH_Categorical`, `VH_Num` | `VAXHESIT` | 1-7 from "Certain you will get the vaccine" (1) to "Certain you will not get the vaccine" (7); 8, 9, 77, 99 become missing. `VH_Num` keeps the 1-7 value |
| `Child_VH_Categorical`, `Child_VH_Num` | `VAXHESITCH` | Same scale and rules as `VAXHESIT` |
| `Sex_Categorical`, `Sex_Num` | `SEXVAR` | 1 Male (+1); 2 Female (-1) |
| `Income_Categorical`, `IncomeNum` | `INCOME3` | 11 brackets, from "less than $10,000" (1) to "$200,000+" (11); 77, 99 become missing |
| `Education_Categorical`, `Education_Num` | `EDUCA` | 1 Kindergarten or less; 2 Elementary; 3 Some high school; 4 High school graduate; 5 Some college; 6 College graduate or above. 9 is "Refused" in text and missing in `Education_Num`; any other or missing value is "Unknown" in text |
| `Flu_Shot_Categorical`, `Flu_Shot_Num` | `FLUSHOT7` | 1 Yes (+1); 2 No (-1); 7 Unsure and 9 Refused (missing in `Flu_Shot_Num`) |
| `Smoker_Categorical`, `Smoker_Num` | `SMOKE100` | 1 Yes (+1); 2 No (-1); 7, 9 and missing are "Refused/Idk" in text and missing in the numeric column |
| `Exercise_Categorical`, `Exercise_Num` | `EXERANY2` | Same rules as `SMOKE100` |
| `Alcohol_Categorical`, `Alcohol_Num` | `AVEDRNK3` | 88 "Non-drinker" (-1); 77, 99 "Refused" (missing); any other recorded value "Alcohol: Yes" (+1); not asked stays missing |
| `Marijuana_Method_Categorical`, `Marijuana_Use` | `USEMRJN3` | 1 Smoke; 2 Edibles; 3 Drink; 4 E-cig/Vape/Pen; 5 Dab; 6 Other; 7, 9 "Refused/Don't Know"; blank when not asked. `Marijuana_Use` is +1 for any method and -1 for refused / don't know or blank |
| `Race_Cat` | `MRACE1` | 10 White; 20 Black; 30 Native American/Alaskan Native; 40-47 Asian; 50-54 Pacific Islander; 60 Other; 77, 88, 99 missing |
| `Marital Status` | `MARITAL` | 1 Married; 2 Divorced; 3 Widowed; 4 Separated; 5 Never Married; 6 Relationship; 7 blank |
| `Has_Insurance`, `Has_Insurance_Num` | `PRIMINSR` | Codes 1-10 are "Yes" (1); 99 is "None" (0); 77 and missing stay missing |
| `Health_Complications` | `GENHLTH`, `BPHIGH6`, `MENTHLTH`, `TOLDHI3`, `PREDIAB_SA`, `CVDINFR4`, `ASTHMA3`, `ASTHNOW`, `DIABETE4` | "Yes" if any of: `GENHLTH` = 5 (poor); `BPHIGH6` = 1 or 4; `MENTHLTH` has a reported value other than 77, 88, 99; `TOLDHI3` = 1; `PREDIAB_SA` = 1; `CVDINFR4` = 1; `ASTHMA3` = 1 or `ASTHNOW` = 1; `DIABETE4` = 1. Otherwise "No" (a missing answer counts as not met) |
| `Chronic_Health_Issues`, `Chronic_Health_Issues_Num` | the nine above, plus `HEALTHCL1`, `CHCSCNCR`, `CHCOCNCR`, `CHCCOPD3` | "Yes" (1) under the same conditions but with `MENTHLTH` 14-30 days, or if `HEALTHCL1` = 1, `CHCSCNCR` = 1 (skin cancer), `CHCOCNCR` = 1 (other cancer) or `CHCCOPD3` = 1 (COPD). Otherwise "No" (0) |
| `Date` | `IDAY`, `IMONTH`, `IYEAR` | Joined as day/month/year and converted to a date |
| `DateOrdinal` | `Date` | Days since the earliest interview in the file |

Vaccine-intention groupings, all from `VH_Num`:

| Column | Rule |
|---|---|
| `VH_Bin` | 1-4 become +1; 5-7 become -1 |
| `VH_Bin2` | 1-3 Willing; 4-7 Unwilling |
| `VH_Bin3` | 1-3 Willing; 4 missing; 5-7 Unwilling |
| `VH_BinNum` | From `VH_Bin3`: Willing = 1, Unwilling = -1 |
| `VH_Unsure` | 1, 2, 6, 7 Decided; 3, 4, 5 Unsure |

Political polarity, from `NYVotes2020.csv`. Left votes are Biden/Harris on the DEM and WOR lines, right votes are Trump/Pence on the REP and CON lines, and `Political Polarity Score` = (Right - Left) / (Left + Right), so -1 is all Left and +1 all Right (observed range -0.752 to 0.465). The county code is the last three digits of the county FIPS code, joined to respondents on `CTYCODE2`; 2,360 respondents have no match.

Social vulnerability. The SoVI tract file is joined to the crosswalk on `GEOID10` = `TRACT`. `Average_County_SVI` is the mean `SOVI0610NY` over each county's tract-ZIP rows, joined on `CTYCODE2`. For `Average_Zip_SVI`, `SOVI0610NY` is averaged by ZIP and tract and duplicate ZIPs are dropped keeping the first row, so each ZIP takes the value of the first tract listed for it; it is joined on `ZIPCODE1`, and 3,810 respondents have no ZIP match. `is_NYC` is true when `COUNTYFP10` is 5, 47, 61, 81 or 85 (Bronx, Kings, New York, Queens, Richmond).

The columns in `new_cols_list` are kept, which adds four raw columns passed through unchanged (`VAXHREASON`, `VAXHDECIDE`, `VAXHESITCH`, `VAXHREASONCH`). `Race_Cat` and `Marital Status` are one-hot encoded (`Race_Cat_*` includes `Race_Cat_nan`; a missing marital status becomes `Marital Status_Unknown`).

## 2. COVID-NET hospitalization rates and Johns Hopkins vaccine doses

COVID-NET rows are kept where `State` is "New York" and `Race_Label`, `Sex_Label` and `AgeCategory_Legend` are all "All". `LastMonth_Rate_Sum` is the 28-day rolling sum of `WeeklyRate`, including the current week.

`VH_3Class` from `VH_Num`: 1, 2 Willing (8,653 respondents); 3, 4, 5 Unsure (784); 6, 7 Unwilling (1,103).

`Weekend_Date` is the Saturday on or after the interview date. COVID-NET is merged on it, adding `_WeekendDate`, `WeeklyRate`, `CumulativeRate` and `LastMonth_Rate_Sum`.

Johns Hopkins doses: rows with `Province_State` = "New York" are reshaped to one row per date, non-numeric doses become 0, and dates are kept from 2021-01-09 to 2022-02-09. `Doses In Day` is the day's cumulative `Doses` minus the previous day's. The New York data has one row per date, so these are statewide totals. Merged onto respondents: `Weekly Doses` (sum of `Doses In Day` by `Weekend_Date`), `Doses_Last_30_Days` (30-day rolling sum of `Doses In Day`, on `Date`), and `Doses` and `Doses In Day` (on `Date`).

Reason for hesitancy. `VAXH_Reason` labels `VAXHREASON` codes 1-10 and 99 ("Never get vaccines/don't believe in vaccines", "Worried about safety of the vaccine", ..., "Some other reason", "Refused/Prefer not to answer") and is one-hot encoded into 12 `VAXHREASON_<label>` columns, including `VAXHREASON_nan`. 1,483 respondents have a `VAXHREASON` value; the 46 coded 77 or 0 have no label.

## 3. Models

Respondents with `VH_Num` and `AGE` 18 or over (10,253; 1,561 in NYC), then complete cases on the features: education, sex, flu shot, income, exercise, alcohol, smoking, age, political polarity, ZIP SVI, insurance, chronic health issues, `LastMonth_Rate_Sum`, `Doses_Last_30_Days`, and the race and marital-status dummies. Each scenario (NYC: `VH_Unsure`, `VH_Bin2`, `VH_Bin3`, `VH_3Class`; State: `VH_Unsure`, `VH_Bin2`) is fit with six models, all with seed 28:

| Model | Settings | Scored on |
|---|---|---|
| Decision Tree | max depth 5 | all rows |
| Random Forest | max depth 5 | all rows |
| Balanced Random Forest | 150 trees, `replacement=True`, `sampling_strategy="all"` | 20% test split |
| SMOTE + Random Forest | SMOTE on the training split, 100 trees, balanced class weights | 20% test split |
| Lasso logistic regression | L1, liblinear, balanced class weights, C = 0.5; binary targets only | 20% test split |
| Linear SVC | linear kernel | 20% test split |

The split is stratified 80/20. Logistic regression and SVC use features scaled on the training rows.

Decision Tree and Random Forest are scored on all rows, as in the paper. A 20% NYC test split would hold only 8 Unsure respondents (`VH_Unsure`) and 9 Unwilling (`VH_Bin2`), too few to score the minority class, so read those two models' scores as in-sample upper bounds.

SMOTE + Random Forest depends on the math library under NumPy as well as on package versions. The deposited scores come from the versions in `requirements.txt` on Windows (Anaconda, MKL). The same versions on Linux (OpenBLAS) give NYC macro F1 0.53 instead of 0.57 for `VH_Bin2` and 0.58 instead of 0.47 for `VH_Bin3`; every other score matches.

## 4. Table 1

NYC respondents who answered the vaccine-intention item (N = 1,608): Willing 1,340, Unsure 163, Unwilling 105. Counts are unweighted, with column percentages within each class and `pct_unwilling` as the row percentage. `AGE` holds 7 or 9 (refused / don't know) for 47 respondents, who are missing in the age rows. Education collapses to four levels and income to four; marital status `Relationship` is "Unmarried couple". NYS DOH does not allow BRFSS estimates from fewer than 6 respondents or out of fewer than 50, so race groups other than White and Black are combined, as are divorced and separated, and household incomes of $100,000 and above. "Has child" means the respondent answered the child vaccine-intention question, and "Chronic health complications" is `Chronic_Health_Issues`. Race is `Race_Cat`, with no separate Hispanic category. Refused, don't know and not asked are left out of each row's percentages (the `missing` column). p-values are Pearson chi-square across the three classes; the code switches to a 10,000-permutation p-value (seed 28) when more than 20% of expected counts are below 5, which no row needs after the groupings above. There is no correction for multiple comparisons. `results/tables/table1_vh_nyc.docx` is the formatted version.

## 5. BRFSS charts

Saved to `results/brfss_visuals/`:

| File | Chart |
|---|---|
| `01_vh_distribution_nyc.png`, `02_vh_distribution_state.png` | answers to `VAXHESIT` (1-7), NYC and New York State |
| `03`-`10` | Decision Tree confusion matrix and feature importance for NYC `VH_Bin2`, State `VH_Bin2`, State `VH_Unsure` and NYC `VH_Unsure` |
| `11_nyc_unsure_decision_tree.png` | the NYC `VH_Unsure` tree, with each node's split and predicted class |

The trees are the section 3 Decision Trees, fit on all rows. Feature names are relabeled for the charts (for example `LastMonth_Rate_Sum` is "Hospitalization Rate (4-Wk Sum)"). The tree leaves out respondent counts because many leaves hold fewer than 6 respondents.

## Things to know when using `BRFSS_JH.csv`

`Has_Insurance` contains the text "None", which pandas reads as missing by default; use `Has_Insurance_Num` or `keep_default_na=False`.

The neutral answer (`VAXHESIT` = 4) sits on the willing side in `VH_Bin`, with Unwilling in `VH_Bin2`, is dropped in `VH_Bin3`, and is Unsure in `VH_3Class`.

`Health_Complications` and `Chronic_Health_Issues` are two different definitions (see section 1).
