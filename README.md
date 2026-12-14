# Hidden Medication-Carrier Fluids Across All Critically Ill Adults

Reproducible analysis, figure-generation, and audit code for the dual-database study:

> **Hidden medication-carrier fluids across all critically ill adults: a dual-database retrospective cohort study of multi-outcome associations, therapeutic-indication decomposition, and multicentre external replication**  
> *Prepared for submission to Critical Care (BMC / Springer Nature).*

![Graphical Abstract](results/figures/Graphical_abstract.png)

## Study Overview

- **Primary Cohort (MIMIC-IV v3.1, 10 Adult ICUs)**: 58,510 adult first-ICU stays surviving ≥24 h with recorded IV intake (47,077 unique patients; 18.0% sepsis, 82.0% non-sepsis), including 39,676 stays in the strict post-24 h incident KDIGO-AKI risk set, 55,689 non-ESRD stays for 7-day RRT and MAKE-7d, and 23,077 stays with paired 0–24 h → 24–72 h carrier trajectories.
- **Multicentre External Cohort (eICU-CRD v2.0, 205 US Hospitals)**: 62,973 adult ≥48-h stays audited for EHR intake-output charting coverage, with quantified 48-h replication across 10,948 stays in 67 US hospitals (100% matched baseline laboratories and 24-h vital signs).

### Key Findings

| Domain / Endpoint | Cohort (n) | Primary Estimate (per 500 mL) | Key Finding |
| --- | --- | --- | --- |
| Hidden fluid burden (0–24 h) | MIMIC-IV (58,510) | Median 524 mL (IQR 197–999) | **42.3%** of visible IV fluid (75.8% in Cardiac/CVICU; 56.8% on Days 2–3) |
| Post-24 h hospital mortality | MIMIC-IV (58,510) | aOR **1.20** (1.17–1.23) | Driven by vasopressor carriers (aOR 1.41); antibiotics null (0.98) |
| Incident KDIGO-AKI (24 h–Day 7) | MIMIC-IV (39,676) | aOR **1.16** (1.13–1.18) | Driven by other drips (1.25) & antibiotics (1.15); vasopressors null (0.94) |
| Incident 7-day RRT / MAKE-7d | MIMIC-IV (55,689) | aOR **1.29** / **1.20** | Monotonic across dose bands; confirmed in overlap weighting |
| Prolonged ICU stay ≥7 days | MIMIC-IV (54,371) | aOR **1.35** (1.31–1.38) | De-escalating 72-h trajectories match low risk (mortality aOR 0.95) |
| Multicentre external replication | eICU-CRD (10,948) | aOR **1.06** (1.02–1.09) | Strict pre-landmark clock 1.05; ≥1,000 vs. <250 mL aOR 1.68 |

## Repository Structure

```text
.
├── scripts/
│   ├── 01_run_all_icu_analyses.py   # Full cluster-robust logistic, spline, 15-spec sensitivity, OW & eICU pipeline
│   ├── 02_generate_figures.py       # Publication-grade Times New Roman figures (TIFF, PDF, SVG, PNG)
│   └── 03_build_submission_docs.py  # Reproducible manuscript/supplement tables & XML parity audit
├── results/
│   ├── tables/                      # Publicly shareable aggregate summary CSVs & audit JSON (zero patient-level data)
│   └── figures/                     # High-resolution PNG previews of Figures 1–4, Fig. S1 & Graphical Abstract
├── run_all.sh                       # End-to-end execution script
├── requirements.txt                 # Python 3.11+ dependencies
├── CITATION.cff                     # Machine-readable citation metadata
└── LICENSE                          # MIT License
```

## Data Access & PhysioNet Compliance

In strict accordance with the PhysioNet Data Use Agreement, **no patient-level data are included in this repository**. Credentialed researchers may obtain the underlying databases directly from PhysioNet:

- **MIMIC-IV v3.1**: https://doi.org/10.13026/kpb9-mt58
- **eICU-CRD v2.0**: https://doi.org/10.13026/C2WM1R

## Quick Start

```bash
pip install -r requirements.txt

# Option A: Regenerate all publication figures directly from included aggregate tables
python3 scripts/02_generate_figures.py

# Option B: Re-run the full statistical pipeline from your derived PhysioNet cohort files
bash run_all.sh /path/to/your/derived_data_dir
```

Expected files inside `DATA_DIR` when running `01_run_all_icu_analyses.py`:
`mimic_lm24.csv.gz`, `eicu_24h_cohort.pkl.gz`, `eicu_label_flags.pkl.gz`, `eicu_generic48.csv.gz`, and `eicu_generic48_features.csv.gz`.
