# BRFSS (New York 2021)

This notebook (`brfss_cleaning_and_models.ipynb`) transforms the New York State BRFSS data into the table used within this paper. Models to analyse vaccine hesitancy are also fitted. Both Table 1 and BRFSS plots are produced. Each section uses the processed data frame produced by the previous section – no intermediate files are saved.

Note that no BRFSS (or other source) data is stored within this submission. Rather, this notebook accesses the data files listed in the 'Inputs' section from `external/` (at the top of this repo) and stores just once the final processed BRFSS data-table (called `external/BRFSS_JH.csv`) for use by `code/trends_and_brfss_comparison.ipynb`. This table contains one row for each BRFSS survey participant – do not include this file when uploading. Results from fitting models and Table 1 are stored in `results/tables/` whilst BRFSS plots are stored in `results/brfss_visuals/`.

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

`BRFSS_JH.csv` holds 39,095 participants, of whom 10,540 responded to the vaccine intention question (`VH_Num` not missing). 6,389 participants reside in the 5 NYC counties (`is_NYC`), and 1,608 of them responded to the question. Surveys were conducted between 2021-01-10 and 2022-02-08.

## 1. Cleaning

### ZIP code

`ZIPCODE1` is converted to a string and padded with leading zeros to make it 5 digits in length.

### Survey data

Most variables are converted to both text and numeric form. Yes/no variables are converted to +1 and -1 respectively.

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

### Political polarity

Data is obtained from `NYVotes2020.csv`. Left leaning voters voted for Biden/Harris (DEM and WOR party lines) and right leaning for Trump/Pence (REP and CON party lines). `Political Polarity Score` is (Right – Left)/(Left + Right). Hence -1 indicates all left leaning and +1 all right leaning (observed scores ranged from -0.752 to +0.465). County codes (last 3 digits of county FIPS code) are merged to participants using `CTYCODE2`. 2,360 participants did not find a matching county.

### Social vulnerability

SoVI data for tracts is merged with the crosswalk on `GEOID10` = `TRACT`. `Average_County_SVI` is calculated as the average of `SOVI0610NY` across all tract-ZIP entries for each county (again merged on `CTYCODE2`). `Average_Zip_SVI` is calculated by averaging `SOVI0610NY` values for each ZIP code and tract pair. Duplicate ZIP codes are removed (keeping the first entry) so each ZIP code takes the value associated with the first tract for that ZIP. This is merged with participants on `ZIPCODE1` – 3,810 participants did not find a matching ZIP code. `is_NYC` is true if `COUNTYFP10` equals 5, 47, 61, 81 or 85 (Bronx, Kings, New York, Queens and Richmond counties).

Columns specified in `new_cols_list` are retained. Four original variables (`VAXHREASON`, `VAXHDECIDE`, `VAXHESITCH` and `VAXHREASONCH`) are not transformed. `Race_Cat` and `Marital Status` are converted to dummy variables (note `Race_Cat_*` includes `Race_Cat_nan`). Missing marital status is converted to `Marital Status_Unknown`.

## 2. COVID-NET and Johns Hopkins vaccination data

Only COVID-NET rows with `State` = 'New York' are retained. Additionally, `Race_Label`, `Sex_Label` and `AgeCategory_Legend` must all be 'All'. `LastMonth_Rate_Sum` is the sum (over the last 28 days inclusive of the current week) of `WeeklyRate`.

From `VH_Num`, three groups (`VH_3Class`) are formed for analysing vaccine hesitancy intention: 1,2 Willing (8,653 participants); 3,4,5 Unsure (784); and 6,7 Unwilling (1,103).

`Weekend_Date` identifies the Saturday on or after the survey date. COVID-NET data is merged using this variable to add columns `_WeekendDate`, `WeeklyRate`, `CumulativeRate` and `LastMonth_Rate_Sum`.

### Johns Hopkins

Rows where `Province_State` = 'New York' are restructured to provide one row per date. Non-numeric data for doses is replaced with zero. Dates range from 2021-01-09 to 2022-02-09. `Doses In Day` is defined as the difference between cumulative `Doses` for consecutive days. As there is one row per date for New York data, these represent state-wide statistics. Respondents are then merged with data showing: `Weekly Doses` (total `Doses In Day` grouped by `Weekend_Date`); `Doses_Last_30_Days` (rolling 30 day total of `Doses In Day`, merged on `Date`); and `Doses` and `Doses In Day` (merged on `Date`).

### Reason for vaccine hesitancy

`VAXH_Reason` labels the codes for `VAXHREASON` (1-10 and 99 – Never get vaccines/don't believe in vaccines; Worried about safety of vaccine; …; Some other reason; Refused/Prefer not to answer) and is converted into 12 `VAXHREASON_` dummy variables (including `VAXHREASON_nan`). Of the 1,483 participants with a `VAXHREASON` value, the 46 with code 77 or 0 did not receive a category.

## 3. Models

Participants aged 18+ with both `VH_Num` and `AGE` (10,253 total; 1,561 in NYC) are selected. Participants missing any of the model inputs (education level, sex, flu vaccination, income, exercise habits, alcohol consumption, smoking status, age, political polarity, ZIP code social vulnerability index, insurance, presence of long-term health problems, `LastMonth_Rate_Sum` and `Doses_Last_30_Days` along with dummy variables for race and marital status) are then removed. Six models are fitted for each of the following scenarios (NYC: `VH_Unsure`, `VH_Bin2`, `VH_Bin3` and `VH_3Class`; State: `VH_Unsure` and `VH_Bin2`). All models use random seed 28.

| Model | Settings | Scored on |
|---|---|---|
| Decision Tree | max depth 5 | all rows |
| Random Forest | max depth 5 | all rows |
| Balanced Random Forest | 150 trees, `replacement=True`, `sampling_strategy="all"` | 20% test split |
| SMOTE + Random Forest | SMOTE on the training split, 100 trees, balanced class weights | 20% test split |
| Lasso logistic regression | L1, liblinear, balanced class weights, C = 0.5; binary targets only | 20% test split |
| Linear SVC | linear kernel | 20% test split |

Stratified (80/20) train/test splits are used. Logistic regression and SVC models standardise variables using only training data.

Decision Tree and Random Forest models are trained and scored on all data (as in the paper). However, a 20% NYC test set only contains 8 Unsure participants (`VH_Unsure`) and 9 Unwilling participants (`VH_Bin2`) – too few to effectively assess the minority group. Therefore, consider these two models' in-sample scores as an upper limit of their performance.

SMOTE + Random Forest scores depend on both the maths library used by NumPy and specific package versions. The scores submitted relate to the package versions detailed in `requirements.txt` (Windows – Anaconda and MKL). Using the same package versions (Linux – OpenBLAS) yields different results for NYC – macro F1 scores of 0.53 rather than 0.57 for `VH_Bin2` and 0.58 rather than 0.47 for `VH_Bin3`. All other scores are identical.

## 4. Table 1

Of the NYC participants who responded to the vaccine intention question (1,608), 1,340 were Willing, 163 Unsure and 105 Unwilling. Data is unweighted. Percentages shown for each category are within-group (column) percentages. `pct_unwilling` shows the row-wise percentage of unwilling participants. For 47 participants, `AGE` was recorded as 7 or 9 (refused / don't know) – these were excluded from age group analysis. Education and income are summarised into 4 categories each. Marital status `Relationship` was coded as 'Unmarried couple'. Note that NYS DOH does not permit BRFSS estimates based on fewer than 6 participants, or out of fewer than 50 participants. Hence, race categories other than White and Black were merged together. Separately, divorced and separated participants were also merged. Finally, those with household incomes of $100k+ were grouped. Has child refers to whether participants responded to the child vaccine intention question. Chronic health complications refers to `Chronic_Health_Issues`. Race is `Race_Cat`, with no separate Hispanic category. Refused, don't know and not asked are left out of each row's percentages (the `missing` column). p-values are Pearson chi-square across the three classes; the code switches to a 10,000-permutation p-value (seed 28) when more than 20% of expected counts are below 5, which no row needs after the groupings above. There is no correction for multiple comparisons. `results/tables/table1_vh_nyc.docx` is the formatted version.

## 5. BRFSS charts

Saved to `results/brfss_visuals/`:

| File | Chart |
|---|---|
| `01_vh_distribution_nyc.png`, `02_vh_distribution_state.png` | answers to `VAXHESIT` (1-7), NYC and New York State |
| `03`-`10` | Decision Tree confusion matrix and feature importance for NYC `VH_Bin2`, State `VH_Bin2`, State `VH_Unsure` and NYC `VH_Unsure` |
| `11_nyc_unsure_decision_tree.png` | the NYC `VH_Unsure` tree, with each node's split and predicted class |
| `12_nyc_unwilling_decision_tree.png` | the NYC `VH_Bin2` tree (Willing vs Unwilling), with each node's split and predicted class |

The trees are the section 3 Decision Trees, fit on all rows. Feature names are relabeled for the charts (for example `LastMonth_Rate_Sum` is "Hospitalization Rate (4-Wk Sum)"). The trees leave out respondent counts because many leaves hold fewer than 6 respondents.

## Things to know when using `BRFSS_JH.csv`

`Has_Insurance` contains the text "None", which pandas reads as missing by default; use `Has_Insurance_Num` or `keep_default_na=False`.

The neutral answer (`VAXHESIT` = 4) sits on the willing side in `VH_Bin`, with Unwilling in `VH_Bin2`, is dropped in `VH_Bin3`, and is Unsure in `VH_3Class`.

`Health_Complications` and `Chronic_Health_Issues` are two different definitions (see section 1).
