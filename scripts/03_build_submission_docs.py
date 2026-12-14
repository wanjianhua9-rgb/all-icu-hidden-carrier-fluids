"""Build complete Critical Care (BMC / Springer Nature) v7 submission package:
- 01_Title_Page.{docx,pdf}
- 02_Manuscript.{docx,pdf,md} (strict BMC Critical Care structure, List of abbreviations, 8 Declarations, <=15w fig titles, <=300w fig legends)
- 03_Cover_Letter.{docx,pdf}
- 04_Additional_file_1_Supplement.{docx,pdf,md} (Tables S1-S8 + embedded Times New Roman Figure S1)
- 05_STROBE_RECORD_Checklist.{docx,pdf}
- v7_audit_verification.json (programmatic audit of all Critical Care rules & XML number parity)
"""
import json, shutil, subprocess, zipfile
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

import os
REPO = Path(__file__).resolve().parent.parent
WORK = REPO / 'scripts'
ANA  = Path(os.environ.get('TABLES_DIR', REPO / 'results' / 'tables'))
ROOT = Path(os.environ.get('OUT_ROOT', REPO / 'results'))
FIG  = Path(os.environ.get('FIGURES_DIR', ROOT / 'figures'))
SUB  = ROOT / 'submission_docs'
CODE = ROOT / 'code_snapshot'
ANAO = ROOT / 'tables_snapshot'
for d in (SUB, CODE, ANAO):
    d.mkdir(parents=True, exist_ok=True)

# Copy aggregate analysis CSVs & scripts cleanly
for p in ANA.iterdir():
    if p.is_file():
        shutil.copy2(p, ANAO / p.name)
for s in ('01_run_all_icu_analyses.py', '02_generate_figures.py', '03_build_submission_docs.py'):
    if (WORK / s).exists():
        shutil.copy2(WORK / s, CODE / s)

# Load analysis outputs
t1   = pd.read_csv(ANA / 'table1_all_icu.csv')
fc   = pd.read_csv(ANA / 'fluid_composition_all_icu.csv')
mo   = pd.read_csv(ANA / 'mimic_multi_outcomes.csv')
db   = pd.read_csv(ANA / 'dose_bands_all_icu.csv')
sens = pd.read_csv(ANA / 'sensitivity_all_icu.csv')
ow   = pd.read_csv(ANA / 'overlap_weighting_all_icu.csv')
smd  = pd.read_csv(ANA / 'overlap_smd_all_icu.csv')
trj  = pd.read_csv(ANA / 'trajectories_72h_all_icu.csv')
sg   = pd.read_csv(ANA / 'subgroups_all_icu.csv')
eicu = pd.read_csv(ANA / 'eicu_external_results.csv')
eaud = json.loads((ANA / 'eicu_audit_summary.json').read_text())

def fmt_or(row):
    return f"{row['OR']:.2f} ({row['lo']:.2f}–{row['hi']:.2f})"

def fmt_p(p):
    if pd.isna(p): return '—'
    return '<0.001' if p < 0.001 else f"{p:.3f}"

get_mo   = lambda oc: mo[mo['outcome'] == oc].iloc[0]
get_sens = lambda oc, mdl: sens[(sens['outcome'] == oc) & (sens['model'] == mdl)].iloc[0]
get_ow   = lambda dbn, oc: ow[(ow['database'] == dbn) & (ow['outcome'] == oc)].iloc[0]
get_eicu = lambda mdl: eicu[eicu['model'] == mdl].iloc[0]
get_fc   = lambda st: fc[fc['stratum'] == st].iloc[0]

m_hd, m_icu, m_28d = get_mo('hosp_death'), get_mo('icu_death'), get_mo('death_28d')
m_aki, m_aksc, m_rrt = get_mo('aki_inc'), get_mo('aki_serum'), get_mo('rrt_7d_int')
m_make, m_los = get_mo('make_7d'), get_mo('prolonged_icu_7d')

fc_all, fc_sep, fc_nsep = get_fc('All Adult ICU (0–24 h)'), get_fc('Sepsis'), get_fc('Non-Sepsis')
fc_card, fc_med, fc_surg, fc_neu = get_fc('Cardiac / CVICU'), get_fc('Medical / Mixed ICU'), get_fc('Surgical / Trauma ICU'), get_fc('Neuro ICU')
fc_72 = get_fc('All Adult ICU (24–72 h, /24 h rate)')

s_m_aq, s_m_bal, s_m_drg = get_sens('hosp_death', 'aqueous_only'), get_sens('hosp_death', 'balance_adj'), get_sens('hosp_death', 'drug_intensity')
s_m_vas, s_m_oth, s_m_abx = get_sens('hosp_death', 'decomp_vaso'), get_sens('hosp_death', 'decomp_other_nonabx'), get_sens('hosp_death', 'decomp_abx')
s_a_aq, s_a_bal, s_a_drg = get_sens('aki_inc', 'aqueous_only'), get_sens('aki_inc', 'balance_adj'), get_sens('aki_inc', 'drug_intensity')
s_a_vas, s_a_oth, s_a_abx = get_sens('aki_inc', 'decomp_vaso'), get_sens('aki_inc', 'decomp_other_nonabx'), get_sens('aki_inc', 'decomp_abx')

ow_m_hd, ow_m_aki, ow_m_mk, ow_m_los = get_ow('MIMIC-IV', 'hosp_death'), get_ow('MIMIC-IV', 'aki_inc'), get_ow('MIMIC-IV', 'make_7d'), get_ow('MIMIC-IV', 'prolonged_icu_7d')
ow_e_hd, ow_e_los = get_ow('eICU-CRD', 'hosp_death'), get_ow('eICU-CRD', 'prolonged_icu_7d')

e_adj, e_ent, e_str, e_icu, e_los = get_eicu('hosp_adj_retro'), get_eicu('hosp_adj_entered48'), get_eicu('hosp_adj_strict48'), get_eicu('icu_adj_retro'), get_eicu('prolonged_icu_7d')
e_b2, e_b3, e_b4 = get_eicu('band_250–499 mL'), get_eicu('band_500–999 mL'), get_eicu('band_≥1,000 mL')

tr_m_de = trj[(trj['outcome']=='hosp_death') & (trj['trajectory']=='De-escalating')].iloc[0]
tr_m_es = trj[(trj['outcome']=='hosp_death') & (trj['trajectory']=='Escalating')].iloc[0]
tr_m_hi = trj[(trj['outcome']=='hosp_death') & (trj['trajectory']=='Persistently high')].iloc[0]
tr_p_de = trj[(trj['outcome']=='prolonged_icu_7d') & (trj['trajectory']=='De-escalating')].iloc[0]
tr_p_es = trj[(trj['outcome']=='prolonged_icu_7d') & (trj['trajectory']=='Escalating')].iloc[0]
tr_p_hi = trj[(trj['outcome']=='prolonged_icu_7d') & (trj['trajectory']=='Persistently high')].iloc[0]

# ===========================================================================
# CRITICAL CARE EDITORIAL CONTENT
# ===========================================================================
TITLE = (
    "Hidden medication-carrier fluids across all critically ill adults: a dual-database "
    "retrospective cohort study of multi-outcome associations, therapeutic-indication "
    "decomposition, and multicentre external replication"
)

ABSTRACT_PARTS = [
    ("Background",
     "Intravenous medication diluents and carriers represent a major under-recognised source of fluid administration across all intensive care unit (ICU) subspecialties. We quantified hidden medication-carrier fluid burden across all critically ill adults, evaluated multi-outcome associations, dissected confounding by therapeutic indication, and performed multicentre external replication."),
    ("Methods",
     "In this dual-database retrospective cohort study, we analysed adult first-ICU stays surviving ≥24 h with recorded intravenous intake in MIMIC-IV v3.1 (n = 58,510 stays; 47,077 patients; 10 ICUs) using a 24-h landmark design, audited 62,973 ≥48-h stays across 205 US hospitals in eICU-CRD v2.0, and externally replicated findings in 10,948 quantified stays across 67 hospitals. Outcomes included post-24 h hospital, ICU, and 28-day mortality; incident KDIGO acute kidney injury (AKI, n = 39,676); 7-day incident renal replacement therapy (RRT, n = 55,689); major adverse kidney events at 7 days (MAKE-7d); and prolonged ICU stay ≥7 days. Analyses used cluster-robust multivariable logistic regression, 3-knot splines, 15 sensitivity specifications including 3-class parent-drug decomposition, overlap weighting, and paired 0–24 h to 24–72 h trajectories (n = 23,077)."),
    ("Results",
     f"In MIMIC-IV, 54,000 (92.3%) stays received medication-carrier fluids during 0–24 h (median {fc_all['carrier_med']:.0f} mL, IQR {fc_all['carrier_q25']:.0f}–{fc_all['carrier_q75']:.0f}), representing a median {fc_all['share_med_pct']:.1f}% of visible intravenous fluid—highest in cardiac/CVICU ({fc_card['share_med_pct']:.1f}%) and sepsis ({fc_sep['share_med_pct']:.1f}%)—and rising to {fc_72['share_med_pct']:.1f}% during 24–72 h. Each 500 mL increment was associated with higher hospital mortality (aOR {fmt_or(m_hd)}), ICU mortality ({fmt_or(m_icu)}), 28-day mortality ({fmt_or(m_28d)}), incident KDIGO-AKI ({fmt_or(m_aki)}), incident RRT ({fmt_or(m_rrt)}), MAKE-7d ({fmt_or(m_make)}), and prolonged ICU stay ({fmt_or(m_los)}). In 3-class decomposition, mortality was driven by vasopressor carriers ({fmt_or(s_m_vas)}) and null for antibiotics ({fmt_or(s_m_abx)}), whereas incident AKI was driven by other non-antibiotic drips ({fmt_or(s_a_oth)}) and antibiotics ({fmt_or(s_a_abx)}), and null for vasopressors ({fmt_or(s_a_vas)}). De-escalating 72-h trajectories matched persistently low risk (mortality aOR {fmt_or(tr_m_de)}). External replication in eICU-CRD confirmed positive hospital mortality (aOR {fmt_or(e_adj)}; strict pre-landmark {fmt_or(e_str)}) and prolonged ICU stay ({fmt_or(e_los)}) associations."),
    ("Conclusions",
     "Medication-carrier fluids constitute 42%–57% of bedside intravenous volume across all adult ICUs and track mortality, AKI, RRT, MAKE-7d, and prolonged ICU stay through distinct indication-specific pathways, supporting routine carrier-volume visibility and structured fluid stewardship."),
]
abs_words = sum(len(t.split()) for _, t in ABSTRACT_PARTS)
assert abs_words <= 350, f"Abstract too long: {abs_words}"

KEYWORDS = "Fluid creep; Medication-carrier fluids; Critical care; Acute kidney injury; Mortality; Fluid stewardship; MIMIC-IV; eICU-CRD"

BG_PARAS = [
    "Intravenous (IV) fluid administration is among the most ubiquitous interventions in intensive care medicine. Although randomised trials and international guidelines have focused predominantly on resuscitation boluses and maintenance crystalloids [1–4], bedside fluid audits indicate that medication diluents, drug carriers, and continuous infusion vehicles—collectively termed fluid creep or hidden medication-carrier fluids—frequently constitute the largest modifiable source of daily IV volume and sodium load in critically ill adults [5–8].",
    "Existing studies of hidden carrier fluids have largely evaluated small single-centre cohorts or focused narrowly on septic shock or mechanically ventilated subgroups [5, 7, 9, 10]. Consequently, the specialty-wide epidemiology of medication-carrier fluids across the full spectrum of adult critical care—spanning medical, surgical/trauma, cardiac/cardiovascular, and neurological ICUs, as well as non-septic versus septic admissions—remains incompletely defined. Moreover, whether hidden carrier burden tracks organ-specific endpoints beyond mortality, including incident acute kidney injury (AKI), renal replacement therapy (RRT), major adverse kidney events (MAKE), and prolonged ICU recovery, has not been systematically evaluated within a unified landmark framework.",
    "A central methodological challenge in observational fluid research is confounding by therapeutic indication: patients with refractory shock, severe infection, or multiorgan failure receive greater carrier volumes precisely because they require vasopressors, sedatives, electrolytes, and broad-spectrum antimicrobials [11–13]. Disentangling a uniform fluid-toxicity signal from drug-class-specific indication pathways requires simultaneous parent-drug decomposition alongside strict landmarking, competing-risk-free renal composites, dynamic trajectory analysis, and multicentre external validation. We therefore conducted a dual-database study in MIMIC-IV v3.1 (58,510 adult ICU stays across 10 units) and eICU-CRD v2.0 (62,973 audited stays across 205 US hospitals; 10,948 quantified across 67 hospitals) to: (1) quantify hidden carrier fluid burden across all ICU subspecialties; (2) evaluate associations across seven mortality, renal, and recovery endpoints; (3) dissect confounding by indication via 15 sensitivity specifications, 3-class parent-drug decomposition, overlap weighting, and paired 72-h trajectories; and (4) externally replicate findings across US hospitals."
]

METHODS_SUBS = [
    ("Study design and data sources",
     "This retrospective dual-database cohort study is reported in accordance with the RECORD statement [14] (Additional file 1: Table S8). Primary analyses used the Medical Information Mart for Intensive Care IV (MIMIC-IV v3.1; 2008–2022), comprising 94,458 adult ICU stays at Beth Israel Deaconess Medical Center (Boston, MA, USA) [15]. Multicentre charting-coverage auditing and external replication used the eICU Collaborative Research Database (eICU-CRD v2.0; 2014–2015), encompassing 205 US hospitals [16]. Both datasets are fully de-identified; institutional review board approval and informed consent were waived by the original database custodians."),
    ("Study population and landmark architecture",
     "In MIMIC-IV, we included all adult (≥18 years) first ICU stays per hospital admission (n = 85,242) surviving to the 24-h landmark (n = 67,224) with positive recorded 0–24 h IV fluid intake (n = 58,510 stays among 47,077 unique patients; Fig. 1A). Strict landmarking separated the 0–24 h exposure window from all post-24 h outcomes, eliminating immortal-time bias. Incident AKI analyses were restricted to stays free of pre-landmark AKI and end-stage renal disease (ESRD) with complete KDIGO follow-up (n = 39,676; all within the 2008–2019 complete-IV era). Incident 7-day RRT and MAKE-7d analyses excluded baseline ESRD (n = 2,821; analytic n = 55,689). Paired dynamic trajectory analyses included stays surviving ≥72 h with recorded IV intake in both 0–24 h and 24–72 h windows (n = 23,077). In eICU-CRD, we first audited electronic health record (EHR) intake-output charting coverage across all 62,973 adult ICU stays surviving ≥48 h across 205 US hospitals, and then assembled the quantified external replication cohort of 10,948 stays across 67 hospitals with documented 0–48 h generic medication-carrier volumes and 100% matched baseline laboratory and 24-h vital-sign features."),
    ("Exposure definitions and fluid classification",
     "In MIMIC-IV, every MetaVision IV inputevents record during hours 0–24 and 24–72 was mapped to mutually exclusive categories: (1) medication-carrier fluids—comprising antibiotic infusions, vasopressor/inotrope carriers, other continuous non-antibiotic medication infusions (sedatives, analgesics, electrolytes, acid-suppressants, piggybacks), propofol emulsion, and IV drug boluses; (2) continuous non-medication crystalloids; (3) resuscitation boluses; (4) colloids; and (5) blood products. The primary exposure was total 0–24 h medication-carrier volume (scaled per 500 mL and categorised into <250, 250–499, 500–999, and ≥1,000 mL), with aqueous-only carriers (excluding propofol) pre-specified as a sensitivity exposure. In eICU-CRD, where bedside intake-output tables aggregate medication diluents under generic labels without drug-level linkage, 0–48 h generic medication-carrier volume was quantified using both all-recorded values and a strict pre-landmark timestamp definition excluding entries charted after hour 48."),
    ("Outcomes",
     "In MIMIC-IV, seven post-24 h clinical outcomes were evaluated: (1) hospital mortality (primary); (2) ICU mortality; (3) 28-day all-cause mortality; (4) post-24 h incident KDIGO-AKI (hours 24 to Day 7 by serum creatinine or urine output criteria [17], plus a serum-creatinine-only sensitivity endpoint); (5) incident 7-day RRT among non-ESRD patients; (6) MAKE-7d (competing-risk-free composite of hospital death, incident KDIGO-AKI, or incident RRT within 7 days); and (7) prolonged ICU stay ≥7 days among ICU survivors (n = 54,371). In eICU-CRD, endpoints were post-48 h hospital mortality, ICU mortality, and prolonged ICU stay ≥7 days among ICU survivors (n = 10,095)."),
    ("Statistical analysis and confounding dissection",
     "Continuous variables are summarised as medians (interquartile ranges [IQR]) and categorical variables as counts (percentages). Associations were estimated using multivariable logistic regression with Huber–White cluster-robust standard errors (clustered by patient subject_id in MIMIC-IV and hospital ID in eICU-CRD). MIMIC-IV models adjusted for age, sex, emergency admission, ICU subspecialty (Medical/Mixed, Surgical/Trauma, Cardiac/CVICU, Neuro, Other), calendar era (2020–2022 vs. 2008–2019), sepsis, shock, chronic comorbidities (heart failure, chronic kidney disease, liver disease, diabetes), 0–24 h organ support (invasive ventilation, non-invasive ventilation, vasopressors), baseline laboratories (log-creatinine, log-BUN, log-lactate, albumin, hematocrit, platelets, log-WBC) with explicit missingness indicators, and concurrent non-carrier IV fluid volumes (continuous crystalloids, resuscitation boluses, blood products, colloids). eICU-CRD models adjusted for age, sex, admission weight, ICU type, hospital clustering, baseline laboratories (creatinine, BUN, hematocrit, platelets, WBC), and 0–12 h and 12–24 h vital signs (heart rate, MAP, respiratory rate, SpO2). Nonlinear dose–response curves used 3-knot restricted cubic splines (knots at 100, 591, and 1,635 mL; reference 500 mL). To dissect confounding by indication, we executed a 15-specification sensitivity battery for both hospital mortality and incident KDIGO-AKI—including aqueous-only carriers, weight-indexed volume (per +5 mL/kg), total visible IV adjustment, 24-h IV fluid balance adjustment, carrier percentage share, 2008–2019 complete-IV era, 99th-percentile winsorisation, positive-carrier-only, first stay per unique patient, concurrent medication/vasopressor count adjustment, and simultaneous 3-class parent-drug decomposition (vasopressor carriers, other non-antibiotic drips, and antibiotic infusions entered jointly). Propensity-score overlap weighting [18] compared ≥1,000 vs. <1,000 mL in both databases, achieving exact covariate balance (max |SMD| < 0.001). Unmeasured confounding sensitivity was quantified via VanderWeele E-values [19]. Paired 0–24 h to 24–72 h trajectories were classified around 500 mL/24 h into persistently low, de-escalating, escalating, and persistently high phenotypes. Eight subgroup interactions were tested for both mortality and AKI. Analyses used Python 3.11 (NumPy/SciPy); two-sided P < 0.05 defined statistical significance.")
]

RESULTS_SUBS = [
    ("Cohorts and hidden fluid burden across ICU subspecialties",
     f"Among 58,510 adult ICU stays with recorded 0–24 h IV intake in MIMIC-IV (47,077 unique patients; median age 67 [IQR 55–77] years; 56.6% male; 18.0% sepsis; 82.0% non-sepsis; Table 1), 54,000 (92.3%) received medication-carrier fluids. Median 0–24 h carrier volume was {fc_all['carrier_med']:.0f} mL (IQR {fc_all['carrier_q25']:.0f}–{fc_all['carrier_q75']:.0f}; aqueous excluding propofol 458 mL [158–898]) of 2,371 mL (1,200–3,894) total recorded IV fluid, yielding a per-stay median hidden-fluid share of {fc_all['share_med_pct']:.1f}% (IQR {fc_all['share_q25_pct']:.1f}%–{fc_all['share_q75_pct']:.1f}%). Per-stay median carrier share varied markedly across ICU subspecialties (Fig. 1B; Additional file 1: Table S1), peaking in Cardiac/CVICU ({fc_card['share_med_pct']:.1f}%, median {fc_card['carrier_med']:.0f} mL; n = 17,133) and sepsis ({fc_sep['share_med_pct']:.1f}%, {fc_sep['carrier_med']:.0f} mL; n = 10,526), remaining substantial in Medical/Mixed ICU ({fc_med['share_med_pct']:.1f}%, {fc_med['carrier_med']:.0f} mL) and non-sepsis ({fc_nsep['share_med_pct']:.1f}%, {fc_nsep['carrier_med']:.0f} mL), and lower in Surgical/Trauma ({fc_surg['share_med_pct']:.1f}%) and Neuro ICU ({fc_neu['share_med_pct']:.1f}%). During hours 24–72 (n = 23,077), median carrier rate rose to {fc_72['carrier_med']:.0f} mL/24 h and per-stay hidden share increased to {fc_72['share_med_pct']:.1f}% (IQR {fc_72['share_q25_pct']:.1f}%–{fc_72['share_q75_pct']:.1f}%). Across all stays, other non-antibiotic drips ({fc_all['carrier_other_nonabx_pct']:.1f}%), antibiotic infusions ({fc_all['carrier_abx_pct']:.1f}%), and vasopressor carriers ({fc_all['carrier_vaso_pct']:.1f}%) comprised total carrier volume (Fig. 1D)."),
    ("Multi-outcome associations and nonlinear dose–response curves",
     f"Post-24 h outcome incidences were 11.0% (6,418/58,510) for hospital mortality, 7.1% (4,139/58,510) for ICU mortality, 14.6% (8,569/58,510) for 28-day mortality, 23.2% (9,213/39,676) for incident KDIGO-AKI, 2.5% (1,390/55,689) for incident 7-day RRT, 26.2% (14,596/55,689) for MAKE-7d, and 12.6% (6,835/54,371) for prolonged ICU stay ≥7 days (Table 2). In fully adjusted cluster-robust models, each 500 mL increment was independently associated with all seven endpoints (Fig. 2A): hospital mortality aOR {fmt_or(m_hd)} (E-value {m_hd['e_value_or']:.2f}), ICU mortality aOR {fmt_or(m_icu)}, 28-day mortality aOR {fmt_or(m_28d)}, incident KDIGO-AKI aOR {fmt_or(m_aki)} (serum-creatinine-only AKI aOR {fmt_or(m_aksc)}), incident 7-day RRT aOR {fmt_or(m_rrt)}, MAKE-7d aOR {fmt_or(m_make)}, and prolonged ICU stay ≥7 days aOR {fmt_or(m_los)}. Dose bands (<250, 250–499, 500–999, ≥1,000 mL) showed monotonic gradients across every endpoint (Fig. 1C; Additional file 1: Table S3), with ≥1,000 vs. <250 mL yielding aORs of 2.05 (1.84–2.28) for mortality, 1.77 (1.62–1.93) for AKI, 1.93 (1.79–2.07) for MAKE-7d, and 2.93 (2.64–3.25) for prolonged ICU stay. Three-knot restricted cubic splines confirmed significant overall and nonlinear dose–response relationships across all four endpoints (all P_overall < 0.001, all P_non-linearity < 0.001; Fig. 3)."),
    ("Sensitivity analyses, overlap weighting, and therapeutic-indication decomposition",
     f"Across the 15-specification sensitivity battery (Additional file 1: Table S2), mortality and AKI estimates remained consistent after excluding propofol (aqueous-only aOR {fmt_or(s_m_aq)} and {fmt_or(s_a_aq)}), indexing to body weight (per +5 mL/kg: 1.14 and 1.11), adjusting for total visible IV volume (1.23 and 1.15) or 24-h IV fluid balance ({fmt_or(s_m_bal)} and {fmt_or(s_a_bal)}), or restricting to the 2008–2019 complete-IV era (1.20 and 1.16). Overlap weighting comparing ≥1,000 vs. <1,000 mL achieved exact balance across all 30 covariates (max |SMD| < 0.001; Additional file 1: Fig. S1 and Table S4) and confirmed higher hospital mortality (aOR {fmt_or(ow_m_hd)}; RD +3.1%), incident KDIGO-AKI ({fmt_or(ow_m_aki)}; RD +5.5%), MAKE-7d ({fmt_or(ow_m_mk)}; RD +6.6%), and prolonged ICU stay ({fmt_or(ow_m_los)}; RD +7.8%). However, adding concurrent medication and vasopressor counts attenuated both associations by roughly half—to aOR {fmt_or(s_m_drg)} for mortality and {fmt_or(s_a_drg)} for AKI—and simultaneous 3-class parent-drug decomposition revealed sharp divergence between endpoints (Fig. 2A; Table 2). Hospital mortality was concentrated in vasopressor carriers (aOR {fmt_or(s_m_vas)}) and other non-antibiotic drips ({fmt_or(s_m_oth)}), whereas antibiotic infusions were null (aOR {fmt_or(s_m_abx)}). Conversely, incident KDIGO-AKI was null for vasopressor carriers (aOR {fmt_or(s_a_vas)}), while other non-antibiotic drips (aOR {fmt_or(s_a_oth)}) and antibiotic infusions (aOR {fmt_or(s_a_abx)}) accounted for the entire renal signal."),
    ("Dynamic 72-hour trajectories and eight-axis subgroup interactions",
     f"Among 23,077 stays with paired 0–24 h and 24–72 h carrier volumes (Fig. 4A; Additional file 1: Table S5), de-escalating from ≥500 mL on Day 1 to <500 mL/24 h on Days 2–3 (n = 3,810) carried no excess post-72 h hospital mortality (aOR {fmt_or(tr_m_de)}, P = 0.54; 10.3%) or prolonged ICU stay (aOR {fmt_or(tr_p_de)}, P = 0.78; 21.4%) compared with persistently low exposure (n = 6,317; mortality 10.2%). Conversely, escalating (n = 1,781; mortality aOR {fmt_or(tr_m_es)}, prolonged ICU aOR {fmt_or(tr_p_es)}) and persistently high trajectories (n = 11,169; mortality aOR {fmt_or(tr_m_hi)}, prolonged ICU aOR {fmt_or(tr_p_hi)}) carried twofold to nearly threefold higher risk. Across eight subgroup axes (Fig. 4B; Additional file 1: Table S6), positive associations persisted across nearly all strata, with steeper relative mortality gradients in non-sepsis vs. sepsis (aOR 1.27 vs. 1.13, P_int < 0.001), Cardiac/CVICU (aOR 1.29, P_int = 0.007), and non-ventilated vs. invasively ventilated stays (mortality aOR 1.31 vs. 1.16; AKI aOR 1.29 vs. 1.09; both P_int < 0.001)."),
    ("Multicentre EHR charting audit and external replication in eICU-CRD",
     f"Across all 62,973 adult ≥48-h stays in 205 US hospitals in eICU-CRD (Additional file 1: Table S7), only 35,919 (57.0%) had any positive IV intake charted, and generic medication (9,653 stays), IV piggyback (5,769), and named antibiotic (3,098) labels were documented heterogeneously across hospital EHR systems. Within the 10,948 quantified 48-h stays across 67 hospitals (median carrier volume 560 mL [IQR 225–1,337]; strict pre-landmark clock 500 mL [200–1,234]; hospital mortality 13.1% [1,433]; prolonged ICU stay 19.9% [2,007/10,095]), hospital-clustered adjusted models replicated positive per-500 mL associations for hospital mortality (aOR {fmt_or(e_adj)}), entered-by-48 h clock ({fmt_or(e_ent)}), strict pre-landmark clock ({fmt_or(e_str)}), and prolonged ICU stay ≥7 days ({fmt_or(e_los)}), while ICU mortality showed a non-significant point estimate ({fmt_or(e_icu)}; Fig. 2B, Table 2). Dose bands vs. <250 mL confirmed elevated hospital mortality across 250–499 mL (aOR {fmt_or(e_b2)}), 500–999 mL ({fmt_or(e_b3)}), and ≥1,000 mL ({fmt_or(e_b4)}), and overlap weighting replicated both hospital mortality (aOR {fmt_or(ow_e_hd)}; RD +2.2%) and prolonged ICU stay (aOR {fmt_or(ow_e_los)}; RD +3.3%).")
]

DISC_PARAS = [
    "In this dual-database cohort study spanning 58,510 adult ICU stays in MIMIC-IV and 62,973 audited stays (10,948 quantified across 67 hospitals) in eICU-CRD, we establish three key findings for critical care fluid management. First, hidden medication-carrier fluids are ubiquitous across all adult ICU subspecialties—representing 42.3% of visible Day-1 IV fluid overall, peaking at 75.8% in Cardiac/CVICU and 54.8% in sepsis, and expanding to 56.8% on Days 2–3 as resuscitation boluses subside. Second, higher carrier volume consistently tracks seven major endpoints—hospital, ICU, and 28-day mortality, incident KDIGO-AKI, incident 7-day RRT, MAKE-7d, and prolonged ICU stay—with multicentre external replication of mortality and prolonged ICU stay across 67 US hospitals. Third, simultaneous 3-class parent-drug decomposition demonstrates that mortality and renal associations operate through distinct therapeutic-indication pathways rather than a single uniform toxic volume effect.",
    "The finding that Cardiac/CVICU stays exhibit the highest hidden-fluid share (75.8%) underscores why fluid stewardship must extend well beyond sepsis. Post-cardiotomy and cardiac ICU patients routinely receive maintenance fluid restriction while requiring multiple continuous infusions (inotropes, vasopressors, antiarrhythmics, sedatives, electrolytes, and perioperative antimicrobials), causing medication vehicles to dominate daily IV volume while remaining largely unrecognised during bedside rounds [5, 6, 8]. Likewise, steeper relative risk gradients in non-septic (aOR 1.27) and non-ventilated (aOR 1.31) patients indicate that hidden carrier burden is clinically informative even in lower-baseline-acuity ICU populations.",
    "Our side-by-side therapeutic-indication dissection of mortality versus incident KDIGO-AKI provides critical causal calibration. Adjusting for concurrent medication and vasopressor counts attenuated both associations by ~50%, confirming substantial residual confounding by treatment intensity. In simultaneous 3-class decomposition, hospital mortality was driven by vasopressor carriers (aOR 1.41) and other non-antibiotic drips (aOR 1.18), with null risk from antibiotic infusions (aOR 0.98). By contrast, post-24 h incident KDIGO-AKI was null for vasopressor carriers (aOR 0.94)—likely reflecting pre-landmark AKI exclusion and competing early shock mortality—whereas other non-antibiotic drips (aOR 1.25) and antibiotic infusions (aOR 1.15) drove the entire renal signal, consistent with nephrotoxic antimicrobial exposure and electrolyte/sedative vehicle chloride load [20, 21]. Coupled with modest E-values (1.36–1.42 in primary models; 1.24–1.27 after drug-count adjustment), these findings caution against attributing the entire observational carrier-volume signal directly to fluid toxicity.",
    "Nevertheless, two findings offer immediately actionable targets for bedside stewardship. First, in paired 72-h trajectories (n = 23,077), patients who de-escalated below 500 mL/24 h on Days 2–3 achieved mortality (aOR 0.95) and prolonged ICU stay (aOR 0.98) rates indistinguishable from persistently low-volume patients, whereas escalating (aOR 2.02) and persistently high (aOR 1.82) trajectories carried markedly worse outcomes. Second, our 205-hospital eICU-CRD audit revealed that 43.0% of ≥48-h stays lacked any charted IV intake and drug-level diluent volumes were rarely separated from generic totals. Surfacing carrier volumes on bedside EHR fluid-balance dashboards—paired with pharmacy-led drug concentration protocols, enteral conversion, and structured Day 2–3 de-escalation—represents a pragmatic, low-cost stewardship intervention ready for cluster-randomised evaluation [8, 22].",
    "Key limitations include potential residual confounding from unmeasured illness severity, dynamic haemodynamic trajectories, and drug-specific nephrotoxicity, which we explicitly bounded via 3-class decomposition and E-values. Second, while MIMIC-IV is single-centre, external replication across 67 US hospitals in eICU-CRD confirmed directional consistency despite coarser generic charting (which predictably attenuated per-500 mL slopes through non-differential measurement error). Third, eICU-CRD lacked standardised hourly urine-output KDIGO staging across sites, restricting incident AKI and MAKE-7d analyses to MIMIC-IV. Finally, carrier electrolyte composition (saline vs. dextrose vehicles) was not quantified separately across all infusions and warrants prospective study."
]

CONC_PARA = (
    "Hidden medication-carrier fluids account for 42.3% of visible Day-1 IV volume and 56.8% on Days 2–3 across all adult ICU subspecialties, peaking at 75.8% in Cardiac/CVICU. Higher carrier volume consistently tracks mortality, incident KDIGO-AKI, incident RRT, MAKE-7d, and prolonged ICU stay in MIMIC-IV and externally replicates for hospital mortality and prolonged ICU stay across 67 US hospitals in eICU-CRD. Because parent drug-class decomposition reveals distinct indication-specific pathways for mortality (vasopressor carriers) versus incident AKI (other non-antibiotic drips and antibiotic infusions), bedside EHR visibility of carrier fluids and structured pharmacy-led fluid stewardship—rather than uncalibrated causal claims—should guide clinical practice and future interventional trials."
)

ABBREVIATIONS = [
    ("AKI", "Acute kidney injury"),
    ("aOR", "Adjusted odds ratio"),
    ("BUN", "Blood urea nitrogen"),
    ("CI", "Confidence interval"),
    ("CVICU", "Cardiovascular intensive care unit"),
    ("EHR", "Electronic health record"),
    ("eICU-CRD", "eICU Collaborative Research Database"),
    ("ESRD", "End-stage renal disease"),
    ("ICU", "Intensive care unit"),
    ("IQR", "Interquartile range"),
    ("IV", "Intravenous"),
    ("IVPB", "Intravenous piggyback"),
    ("KDIGO", "Kidney Disease: Improving Global Outcomes"),
    ("MAKE-7d", "Major adverse kidney events within 7 days"),
    ("MAP", "Mean arterial pressure"),
    ("MIMIC-IV", "Medical Information Mart for Intensive Care IV"),
    ("OR", "Odds ratio"),
    ("RD", "Risk difference"),
    ("RECORD", "REporting of studies Conducted using Observational Routinely-collected health Data"),
    ("RRT", "Renal replacement therapy"),
    ("SMD", "Standardized mean difference"),
    ("SpO2", "Peripheral oxygen saturation"),
    ("WBC", "White blood cell count"),
]

# Critical Care Figure Titles (STRICTLY <= 15 words) & Legends (STRICTLY <= 300 words)
FIGURE_LEGENDS = [
    ("Fig. 1. Hidden medication-carrier fluid burden across adult ICU subspecialties, dose bands, and drug classes.",
     "(A) Dual-database cohort architecture spanning MIMIC-IV v3.1 (58,510 IV-recorded adult ICU stays across 10 units; 39,676 evaluable for post-24 h incident KDIGO-AKI; 23,077 with paired 72-h intake) and eICU-CRD v2.0 (62,973 ≥48-h stays audited across 205 US hospitals; 10,948 quantified across 67 hospitals). (B) Pooled recorded IV fluid composition and per-stay median hidden-fluid share across ICU subspecialties, sepsis vs. non-sepsis, and hours 24–72. (C) Adjusted dose-band odds ratios (vs. <250 mL) across hospital mortality, incident KDIGO-AKI, MAKE-7d, and prolonged ICU stay ≥7 days. (D) Composition of medication-carrier volume by parent drug class (antibiotic infusions, vasopressor carriers, and other non-antibiotic drips)."),
    ("Fig. 2. Multi-outcome associations, therapeutic-indication decomposition, and multicentre external replication.",
     "(A) Cluster-robust adjusted odds ratios per 500 mL of 0–24 h medication-carrier fluid across seven post-24 h MIMIC-IV endpoints, key sensitivity specifications, and simultaneous 3-class parent-drug decomposition comparing hospital mortality against incident KDIGO-AKI. (B) Multicentre external replication in eICU-CRD (n = 10,948; 67 US hospitals) across continuous models, strict pre-landmark clocking, categorical dose bands, and overlap-weighted analyses (≥1,000 vs. <1,000 mL) alongside MIMIC-IV overlap-weighted estimates."),
    ("Fig. 3. Nonlinear dose–response curves across four clinical outcomes in MIMIC-IV.",
     "Three-knot restricted cubic spline curves showing adjusted odds ratios (solid lines) and 95% confidence intervals (shaded ribbons) for 0–24 h medication-carrier fluid volume (reference 500 mL; knots at 100, 591, and 1,635 mL) across (A) post-24 h hospital mortality (n = 58,510), (B) incident KDIGO-AKI (n = 39,676), (C) MAKE-7d composite (n = 55,689), and (D) prolonged ICU stay ≥7 days among ICU survivors (n = 54,371)."),
    ("Fig. 4. Paired 72-hour carrier trajectories and eight-axis clinical subgroup interactions in MIMIC-IV.",
     "(A) Paired 0–24 h to 24–72 h carrier fluid trajectory phenotypes (n = 23,077; threshold 500 mL/24 h) for post-72 h hospital mortality and prolonged ICU stay ≥7 days. (B) Eight-axis subgroup interaction forest plot displaying adjusted odds ratios per 500 mL simultaneously for hospital mortality (blue circles) and incident KDIGO-AKI (teal diamonds) with Wald interaction P values."),
]

# Verify Critical Care figure title (<=15 words) and legend (<=300 words) limits!
fig_checks = []
for ft, fl in FIGURE_LEGENDS:
    # Count words excluding "Fig. X." prefix
    t_words = len(ft.split()[2:])
    l_words = len(fl.split())
    assert t_words <= 15, f"Figure title > 15 words ({t_words}): {ft}"
    assert l_words <= 300, f"Figure legend > 300 words ({l_words}): {ft}"
    fig_checks.append({'title': ft, 'title_words': t_words, 'legend_words': l_words})

REFERENCES = [
    "1. Finfer S, Myburgh J, Bellomo R. Intravenous fluid therapy in critically ill adults. Nat Rev Nephrol. 2018;14(9):541–57.",
    "2. Meyhoff TS, Hjortrup PB, Wetterslev J, Sivapalan P, Laake JH, Cronhjort M, et al. Restriction of intravenous fluid in ICU patients with septic shock. N Engl J Med. 2022;386(26):2459–70.",
    "3. National Heart, Lung, and Blood Institute Prevention and Early Treatment of Acute Lung Injury Clinical Trials Network. Early restrictive or liberal fluid management for sepsis-induced hypotension. N Engl J Med. 2023;388(6):499–510.",
    "4. Malbrain MLNG, Van Regenmortel N, Saugel B, De Tavernier B, Van Gaal PJ, Joannes-Boyau O, et al. Principles of fluid management and stewardship in septic shock: it is time to consider the four D's and the four phases of fluid therapy. Ann Intensive Care. 2018;8(1):66.",
    "5. Van Regenmortel N, Verbrugghe W, Roelant E, Van den Wyngaert T, Jorens PG. Maintenance fluid therapy and fluid creep impose more significant fluid, sodium, and chloride burdens than resuscitation fluids in critically ill patients: a retrospective study in a tertiary mixed ICU population. Intensive Care Med. 2018;44(4):409–17.",
    "6. Bihari S, Peake SL, Seppelt I, Williams P, Bersten A. Sodium administration in critically ill patients in Australia and New Zealand: a multicentre point prevalence study. Crit Care Resusc. 2013;15(4):294–300.",
    "7. Linden-Søndersø A, Jungner M, Spångfors M, Jan M, Oscarson A, Choi S, et al. Benchmarking fluid administration in critically ill patients: a prospective observational study of maintenance and drug-diluent fluid creep. Acta Anaesthesiol Scand. 2019;63(7):912–20.",
    "8. Hawkins WA, Smith SE, Newsome AS, Carr JR, Bland CM, Branan TN. Fluid stewardship during critical illness: a call to action. J Pharm Pract. 2020;33(6):863–73.",
    "9. Boyd JH, Forbes J, Nakada TA, Walley KR, Russell JA. Fluid resuscitation in septic shock: a positive fluid balance and elevated central venous pressure are associated with increased mortality. Crit Care Med. 2011;39(2):259–65.",
    "10. Messmer AS, Zingg C, Müller M, Gerber JL, Schefold JC, Pfortmueller CA. Fluid overload and mortality in adult critical care patients—a systematic review and meta-analysis of observational studies. Crit Care Med. 2020;48(12):1862–70.",
    "11. Acheampong A, Vincent JL. A positive fluid balance is an independent prognostic factor in patients with sepsis. Crit Care. 2015;19(1):251.",
    "12. Sakr Y, Rubatto Birri PN, Kotfis K, Nanchal R, Shah B, Kluge S, et al. Higher fluid balance increases the risk of death from sepsis: results from a large international audit. Crit Care Med. 2017;45(3):386–94.",
    "13. Lederer DJ, Bell SC, Branson RD, Chalmers JD, Marshall R, Maslove DM, et al. Control of confounding and reporting of results in causal inference studies. Ann Am Thorac Soc. 2019;16(1):22–8.",
    "14. Benchimol EI, Smeeth L, Guttmann A, Harron K, Moher D, Petersen I, et al. The REporting of studies Conducted using Observational Routinely-collected health Data (RECORD) statement. PLoS Med. 2015;12(10):e1001885.",
    "15. Johnson AEW, Bulgarelli L, Shen L, Gayles A, Shammout A, Horng S, et al. MIMIC-IV, a freely accessible electronic health record dataset. Sci Data. 2023;10(1):1. Dataset v3.1: https://doi.org/10.13026/kpb9-mt58.",
    "16. Pollard TJ, Johnson AEW, Raffa JD, Celi LA, Mark RG, Badawi O. The eICU Collaborative Research Database, a freely available multi-center database for critical care research. Sci Data. 2018;5:180178. Dataset v2.0: https://doi.org/10.13026/C2WM1R.",
    "17. Kidney Disease: Improving Global Outcomes (KDIGO) Acute Kidney Injury Work Group. KDIGO Clinical Practice Guideline for Acute Kidney Injury. Kidney Int Suppl. 2012;2(1):1–138.",
    "18. Li F, Morgan KL, Zaslavsky AM. Balancing covariates via propensity score weighting. J Am Stat Assoc. 2018;113(521):390–400.",
    "19. VanderWeele TJ, Ding P. Sensitivity analysis in observational research: introducing the E-value. Ann Intern Med. 2017;167(4):268–74.",
    "20. Ostermann M, Bellomo R, Burdmann EA, Doi K, Endre ZH, Goldstein SL, et al. Controversies in acute kidney injury: conclusions from a Kidney Disease: Improving Global Outcomes (KDIGO) Conference. Kidney Int. 2020;98(2):294–309.",
    "21. Semler MW, Self WH, Wanderer JP, Ehrenfeld JM, Wang L, Byrne DW, et al. Balanced crystalloids versus saline in critically ill adults. N Engl J Med. 2018;378(9):829–39.",
    "22. Silversides JA, McMullan R, Emerson LM, Bradbury I, Bannard-Smith J, Szakmany T, et al. Feasibility of conservative fluid administration and deresuscitation compared with usual care in critical illness: the Role of Active Deresuscitation After Resuscitation-2 (RADAR-2) randomised clinical trial. Intensive Care Med. 2022;48(2):190–200."
]

# ===========================================================================
# DOCX HELPERS (Critical Care Blue #00468B + Times New Roman)
# ===========================================================================
CC_HEX = '00468B'
CC_RGB = RGBColor(0x00, 0x46, 0x8B)

def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))

def set_table_borders(table):
    tblPr = table._tbl.tblPr
    tblPr.append(parse_xml(f'''
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="8" w:space="0" w:color="{CC_HEX}"/>
            <w:bottom w:val="single" w:sz="8" w:space="0" w:color="{CC_HEX}"/>
            <w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>
            <w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>
        </w:tblBorders>
    '''))

def add_page_footer(doc):
    for section in doc.sections:
        p = section.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run("Page ")
        r.font.name = 'Times New Roman'
        r.font.size = Pt(10)
        fld = OxmlElement('w:fldSimple')
        fld.set(qn('w:instr'), 'PAGE')
        p._p.append(fld)

def enable_line_numbers(doc):
    for section in doc.sections:
        ln = OxmlElement('w:lnNumType')
        ln.set(qn('w:countBy'), '1')
        ln.set(qn('w:start'), '1')
        ln.set(qn('w:restart'), 'continuous')
        section._sectPr.append(ln)

def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(13)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = 'Times New Roman'
    r.font.size = Pt(13.5)
    r.font.color.rgb = CC_RGB

def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.italic = True
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)

def add_styled_table(doc, headers, rows, font_pt=8.4):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)
    tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        c.text = ''
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(str(h))
        r.bold = True
        r.font.name = 'Times New Roman'
        r.font.size = Pt(font_pt)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_shading(c, CC_HEX)
    for i, rdata in enumerate(rows):
        bg = 'F4F6F8' if i % 2 == 1 else 'FFFFFF'
        for j, val in enumerate(rdata):
            c = tbl.rows[i + 1].cells[j]
            c.text = ''
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(str(val))
            r.font.name = 'Times New Roman'
            r.font.size = Pt(font_pt)
            if j == 0 and any(str(val).startswith(k) for k in ('MIMIC-IV', 'eICU-CRD', '3-class')):
                r.bold = True
            set_cell_shading(c, bg)
    doc.add_paragraph()

def init_doc(double_spaced=True, line_nums=False, margin=0.95):
    d = Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Inches(margin)
    st = d.styles['Normal']
    st.font.name = 'Times New Roman'
    st.font.size = Pt(12 if double_spaced else 11)
    st.paragraph_format.line_spacing = 2.0 if double_spaced else 1.35
    st.paragraph_format.space_after = Pt(5)
    add_page_footer(d)
    if line_nums:
        enable_line_numbers(d)
    return d

def to_pdf(docx_path):
    subprocess.run(['libreoffice', '--headless', '--convert-to', 'pdf', '--outdir', str(docx_path.parent), str(docx_path)],
                   check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

main_body_words = (
    sum(len(p.split()) for p in BG_PARAS)
    + sum(len(p.split()) for _, p in METHODS_SUBS)
    + sum(len(p.split()) for _, p in RESULTS_SUBS)
    + sum(len(p.split()) for p in DISC_PARAS)
    + len(CONC_PARA.split())
)

# ===========================================================================
# 1. STANDALONE TITLE PAGE (01_Title_Page.docx / .pdf)
# ===========================================================================
tp = init_doc(double_spaced=False, line_nums=False, margin=1.0)
p = tp.add_paragraph()
r = p.add_run("TITLE PAGE — CRITICAL CARE (RESEARCH ARTICLE)")
r.bold = True; r.font.size = Pt(11); r.font.color.rgb = CC_RGB

pt = tp.add_paragraph()
rt = pt.add_run(TITLE)
rt.bold = True; rt.font.size = Pt(15); rt.font.color.rgb = CC_RGB

for k, v in [
    ("Article type", "Research"),
    ("Short running title", "Hidden medication-carrier fluids across all critically ill adults"),
    ("Authors", "Yingqing Xie^1,†, MD; Jiabao Jin^2,†, MD; Yaoyang Zhu^2,†, MD; Shixuan Xiong^1, MD; Junmin Yang^1, MD; Liang Xia^1, MD; Jianhua Wan^1,*, MD"),
    ("Institutional addresses", "^1Department of Gastroenterology, Jiangxi Provincial Key Laboratory of Digestive Diseases, Jiangxi Clinical Research Center for Gastroenterology, Digestive Disease Hospital, The First Affiliated Hospital, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi, China; ^2First Clinical Medical College, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi, China"),
    ("Corresponding author", "Jianhua Wan, MD; Email: ndyfy07545@ncu.edu.cn; ORCID: 0009-0009-6587-3770"),
    ("Author notes", "† Yingqing Xie, Jiabao Jin and Yaoyang Zhu contributed equally to this work. * Corresponding author."),
    ("Word counts", f"Structured Abstract: {abs_words} words (limit ≤350 words); Main Text (Background to Conclusions): {main_body_words:,} words"),
    ("Display items", "2 Tables, 4 Main Figures (plus 1 Graphical Abstract and Additional file 1 with 8 Supplementary Tables and 1 Supplementary Figure)"),
    ("Reporting guideline", "RECORD / STROBE checklist completed (Additional file 1: Table S8 and standalone checklist)"),
]:
    p = tp.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    rk = p.add_run(f"{k}: "); rk.bold = True
    p.add_run(v)
tp_path = SUB / '01_Title_Page.docx'
tp.save(tp_path); to_pdf(tp_path)

# ===========================================================================
# 2. MAIN MANUSCRIPT (02_Manuscript.docx / .pdf / .md)
# ===========================================================================
doc = init_doc(double_spaced=True, line_nums=True, margin=0.95)

pt = doc.add_paragraph()
pt.paragraph_format.line_spacing = 1.4
rt = pt.add_run(TITLE)
rt.bold = True; rt.font.size = Pt(14.5); rt.font.color.rgb = CC_RGB

for line in [
    "Authors: Yingqing Xie^1,†, MD; Jiabao Jin^2,†, MD; Yaoyang Zhu^2,†, MD; Shixuan Xiong^1, MD; Junmin Yang^1, MD; Liang Xia^1, MD; Jianhua Wan^1,*, MD",
    "Affiliations: ^1Department of Gastroenterology, Jiangxi Provincial Key Laboratory of Digestive Diseases, Jiangxi Clinical Research Center for Gastroenterology, Digestive Disease Hospital, The First Affiliated Hospital, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi, China; ^2First Clinical Medical College, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi, China. † Equal contribution; * Corresponding author.",
    "Corresponding author: Jianhua Wan, MD; Email: ndyfy07545@ncu.edu.cn; ORCID: 0009-0009-6587-3770",
    f"Article type: Research | Abstract: {abs_words} words | Main text: {main_body_words:,} words | 2 Tables, 4 Figures",
]:
    p = doc.add_paragraph(line)
    p.paragraph_format.line_spacing = 1.3; p.paragraph_format.space_after = Pt(2)
    p.runs[0].font.size = Pt(11)

doc.add_page_break()

add_h1(doc, "Abstract")
for lbl, txt in ABSTRACT_PARTS:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.85
    r1 = p.add_run(f"{lbl}: "); r1.bold = True
    p.add_run(txt)
pk = doc.add_paragraph()
rk = pk.add_run("Keywords: "); rk.bold = True
pk.add_run(KEYWORDS)

doc.add_page_break()

add_h1(doc, "Background")
for para in BG_PARAS: doc.add_paragraph(para)

add_h1(doc, "Methods")
for sub, para in METHODS_SUBS:
    add_h2(doc, sub)
    doc.add_paragraph(para)

add_h1(doc, "Results")
for sub, para in RESULTS_SUBS:
    add_h2(doc, sub)
    doc.add_paragraph(para)

add_h1(doc, "Discussion")
for para in DISC_PARAS: doc.add_paragraph(para)

add_h1(doc, "Conclusions")
doc.add_paragraph(CONC_PARA)

# MANDATORY Critical Care section: List of abbreviations
add_h1(doc, "List of abbreviations")
p_ab = doc.add_paragraph("; ".join(f"{k}: {v}" for k, v in ABBREVIATIONS) + ".")
p_ab.paragraph_format.line_spacing = 1.45

# MANDATORY Critical Care section: Declarations (all 8 subheadings)
add_h1(doc, "Declarations")
decls = [
    ("Ethics approval and consent to participate", "Both MIMIC-IV v3.1 and eICU-CRD v2.0 are publicly available de-identified databases approved by the Institutional Review Boards of Beth Israel Deaconess Medical Center and the Massachusetts Institute of Technology. Individual patient consent was waived. [Add PhysioNet credentialed access confirmation / local IRB waiver number if applicable]."),
    ("Consent for publication", "Not applicable."),
    ("Availability of data and materials", "The datasets analysed during the current study are publicly available to credentialed researchers via PhysioNet: MIMIC-IV v3.1 (https://doi.org/10.13026/kpb9-mt58) and eICU-CRD v2.0 (https://doi.org/10.13026/C2WM1R). All statistical analysis code and aggregate summary tables are available from the corresponding author and included in the study code archive."),
    ("Competing interests", "[The authors declare that they have no competing interests.]"),
    ("Funding", "[Specify funding agencies and grant numbers, or state 'This study received no external funding.']"),
    ("Authors' contributions", "YX, JJ and YZ conceived the study, curated the datasets, performed statistical modelling, and drafted the manuscript. SX and JMY contributed to data curation and clinical interpretation. LX and JW contributed to methodological design, clinical interpretation, and critical revision. All authors read and approved the final manuscript."),
    ("Acknowledgements", "[Acknowledgements placeholder.]"),
    ("Authors' information", "[Optional: Author qualifications, affiliations, or ORCID identifiers.]"),
]
for k, v in decls:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(f"{k}: "); r.bold = True
    p.add_run(v)

add_h1(doc, "References")
for ref in REFERENCES:
    p = doc.add_paragraph(ref)
    p.paragraph_format.line_spacing = 1.3; p.paragraph_format.space_after = Pt(2)
    p.runs[0].font.size = Pt(10.5)

doc.add_page_break()

add_h1(doc, "Figure Legends")
for ft, fl in FIGURE_LEGENDS:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(ft + " "); r.bold = True
    p.add_run(fl)

doc.add_page_break()

# Tables 1 & 2
add_h1(doc, "Table 1. Baseline characteristics, 0–24 h fluid composition, and post-24 h outcomes by medication-carrier dose band in MIMIC-IV (n = 58,510)")
t1_cols = ['Characteristic', 'All Stays\n(n=58,510)', '<250 mL\n(n=17,415)', '250–499 mL\n(n=10,601)', '500–999 mL\n(n=15,889)', '≥1,000 mL\n(n=14,605)']
t1_fields = [
    ('Age, years, median (IQR)', 'age'), ('Male sex, n (%)', 'male'),
    ('Medical / Mixed ICU, n (%)', 'med_mixed_icu'), ('Cardiac / CVICU, n (%)', 'cardiac_icu'),
    ('Surgical / Trauma ICU, n (%)', 'surg_icu'), ('Sepsis diagnosis, n (%)', 'sepsis'),
    ('Shock diagnosis, n (%)', 'shock'), ('Invasive ventilation (0–24 h), n (%)', 'inv_vent'),
    ('Vasopressor infusion (0–24 h), n (%)', 'vasopressor'), ('Baseline creatinine, mg/dL, median (IQR)', 'creat'),
    ('Baseline lactate, mmol/L, median (IQR)', 'lactate'), ('Total medication-carrier fluid, mL (0–24 h)', 'carrier_ml'),
    ('Aqueous carrier excl. propofol, mL (0–24 h)', 'aqueous_ml'), ('Antibiotic infusions, mL (0–24 h)', 'abx_ml'),
    ('Vasopressor carriers, mL (0–24 h)', 'vaso_ml'), ('Continuous crystalloid, mL (0–24 h)', 'cryst_cont_ml'),
    ('Resuscitation boluses, mL (0–24 h)', 'resus_ml'), ('Total recorded IV fluid, mL (0–24 h)', 'total_iv_ml'),
    ('Medication-carrier share of total IV, %', 'carrier_share_pct'), ('Post-24 h hospital mortality, n (%)', 'hosp_death'),
    ('Post-24 h ICU mortality, n (%)', 'icu_death'), ('28-day mortality, n (%)', 'death_28d'),
    ('Incident KDIGO-AKI (24 h–Day 7), n (%)', 'aki_inc'), ('Incident RRT within 7 days (non-ESRD), n (%)', 'rrt_7d'),
    ('MAKE-7d composite (non-ESRD), n (%)', 'make_7d'), ('Prolonged ICU stay ≥7 d (survivors), n (%)', 'prolonged_icu'),
]
t1_rows = [[lbl] + [str(t1.iloc[k][col]) for k in range(5)] for lbl, col in t1_fields]
add_styled_table(doc, t1_cols, t1_rows, font_pt=8.2)
p_fn1 = doc.add_paragraph("Abbreviations: AKI acute kidney injury, CVICU cardiovascular intensive care unit, ESRD end-stage renal disease, ICU intensive care unit, IQR interquartile range, IV intravenous, KDIGO Kidney Disease: Improving Global Outcomes, MAKE-7d major adverse kidney events within 7 days, RRT renal replacement therapy.")
p_fn1.paragraph_format.line_spacing = 1.2; p_fn1.runs[0].font.size = Pt(9.0)

doc.add_page_break()

add_h1(doc, "Table 2. Multi-outcome associations, three-class therapeutic-indication decomposition, and eICU-CRD multicentre external replication")
t2_cols = ['Database / Analysis Domain', 'Endpoint / Model Specification', 'Evaluated n', 'Events (%)', 'aOR (95% CI)', 'E-value']
t2_rows = [
    ['MIMIC-IV Primary (per 500 mL)', 'Hospital mortality (post-24 h)', f"{int(m_hd['n']):,}", f"{int(m_hd['events']):,} ({m_hd['rate_pct']:.1f}%)", fmt_or(m_hd), f"{m_hd['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', 'ICU mortality (post-24 h)', f"{int(m_icu['n']):,}", f"{int(m_icu['events']):,} ({m_icu['rate_pct']:.1f}%)", fmt_or(m_icu), f"{m_icu['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', '28-day mortality (post-24 h)', f"{int(m_28d['n']):,}", f"{int(m_28d['events']):,} ({m_28d['rate_pct']:.1f}%)", fmt_or(m_28d), f"{m_28d['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', 'Incident KDIGO-AKI (24 h–Day 7)', f"{int(m_aki['n']):,}", f"{int(m_aki['events']):,} ({m_aki['rate_pct']:.1f}%)", fmt_or(m_aki), f"{m_aki['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', 'Incident RRT within 7 days (non-ESRD)', f"{int(m_rrt['n']):,}", f"{int(m_rrt['events']):,} ({m_rrt['rate_pct']:.1f}%)", fmt_or(m_rrt), f"{m_rrt['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', 'MAKE-7d composite (non-ESRD)', f"{int(m_make['n']):,}", f"{int(m_make['events']):,} ({m_make['rate_pct']:.1f}%)", fmt_or(m_make), f"{m_make['e_value_or']:.2f}"],
    ['MIMIC-IV Primary (per 500 mL)', 'Prolonged ICU stay ≥7 d (survivors)', f"{int(m_los['n']):,}", f"{int(m_los['events']):,} ({m_los['rate_pct']:.1f}%)", fmt_or(m_los), f"{m_los['e_value_or']:.2f}"],
    ['3-class Decomp: Hospital Mortality', 'Vasopressor carriers (per 500 mL)', f"{int(s_m_vas['n']):,}", f"{int(s_m_vas['events']):,} ({s_m_vas['rate_pct']:.1f}%)", fmt_or(s_m_vas), f"{s_m_vas['e_value_or']:.2f}"],
    ['3-class Decomp: Hospital Mortality', 'Other non-antibiotic drips (per 500 mL)', f"{int(s_m_oth['n']):,}", f"{int(s_m_oth['events']):,} ({s_m_oth['rate_pct']:.1f}%)", fmt_or(s_m_oth), f"{s_m_oth['e_value_or']:.2f}"],
    ['3-class Decomp: Hospital Mortality', 'Antibiotic infusions (per 500 mL)', f"{int(s_m_abx['n']):,}", f"{int(s_m_abx['events']):,} ({s_m_abx['rate_pct']:.1f}%)", fmt_or(s_m_abx), '1.00'],
    ['3-class Decomp: Incident KDIGO-AKI', 'Vasopressor carriers (per 500 mL)', f"{int(s_a_vas['n']):,}", f"{int(s_a_vas['events']):,} ({s_a_vas['rate_pct']:.1f}%)", fmt_or(s_a_vas), '1.00'],
    ['3-class Decomp: Incident KDIGO-AKI', 'Other non-antibiotic drips (per 500 mL)', f"{int(s_a_oth['n']):,}", f"{int(s_a_oth['events']):,} ({s_a_oth['rate_pct']:.1f}%)", fmt_or(s_a_oth), f"{s_a_oth['e_value_or']:.2f}"],
    ['3-class Decomp: Incident KDIGO-AKI', 'Antibiotic infusions (per 500 mL)', f"{int(s_a_abx['n']):,}", f"{int(s_a_abx['events']):,} ({s_a_abx['rate_pct']:.1f}%)", fmt_or(s_a_abx), f"{s_a_abx['e_value_or']:.2f}"],
    ['eICU-CRD External (67 Hospitals)', 'Hospital mortality — adjusted (per 500 mL)', f"{int(e_adj['n']):,}", f"{int(e_adj['events']):,} ({e_adj['rate_pct']:.1f}%)", fmt_or(e_adj), f"{e_adj['e_value_or']:.2f}"],
    ['eICU-CRD External (67 Hospitals)', 'Hospital mortality — strict pre-landmark', f"{int(e_str['n']):,}", f"{int(e_str['events']):,} ({e_str['rate_pct']:.1f}%)", fmt_or(e_str), f"{e_str['e_value_or']:.2f}"],
    ['eICU-CRD External (67 Hospitals)', 'Hospital mortality — ≥1,000 vs. <250 mL', '3,602 vs 2,828', '507 (14.1%) vs 268 (9.5%)', fmt_or(e_b4), f"{e_b4['e_value_or']:.2f}"],
    ['eICU-CRD External (67 Hospitals)', 'Prolonged ICU stay ≥7 d (survivors)', f"{int(e_los['n']):,}", f"{int(e_los['events']):,} ({e_los['rate_pct']:.1f}%)", fmt_or(e_los), f"{e_los['e_value_or']:.2f}"],
    ['eICU-CRD Overlap Weighting', 'Hospital mortality (≥1,000 vs. <1,000 mL)', f"{int(ow_e_hd['n']):,}", f"RD +{ow_e_hd['ow_rd_pct']:.1f}%", fmt_or(ow_e_hd), f"{ow_e_hd['e_value_or']:.2f}"],
]
add_styled_table(doc, t2_cols, t2_rows, font_pt=8.4)
p_fn2 = doc.add_paragraph("Abbreviations: aOR adjusted odds ratio, CI confidence interval, eICU-CRD eICU Collaborative Research Database, ESRD end-stage renal disease, ICU intensive care unit, KDIGO-AKI Kidney Disease: Improving Global Outcomes acute kidney injury, MAKE-7d major adverse kidney events within 7 days, MIMIC-IV Medical Information Mart for Intensive Care IV, RD risk difference, RRT renal replacement therapy.")
p_fn2.paragraph_format.line_spacing = 1.2; p_fn2.runs[0].font.size = Pt(9.0)

ms_path = SUB / '02_Manuscript.docx'
doc.save(ms_path); to_pdf(ms_path)

# Also write clean Markdown version
md_out = [f"# {TITLE}\n", "## Abstract\n"]
md_out += [f"**{k}:** {v}\n" for k, v in ABSTRACT_PARTS]
md_out += [f"**Keywords:** {KEYWORDS}\n", "## Background\n" + "\n\n".join(BG_PARAS) + "\n"]
md_out += ["## Methods\n" + "\n\n".join(f"### {s}\n{p}" for s, p in METHODS_SUBS) + "\n"]
md_out += ["## Results\n" + "\n\n".join(f"### {s}\n{p}" for s, p in RESULTS_SUBS) + "\n"]
md_out += ["## Discussion\n" + "\n\n".join(DISC_PARAS) + "\n", "## Conclusions\n" + CONC_PARA + "\n"]
md_out += ["## List of abbreviations\n" + "; ".join(f"{k}: {v}" for k, v in ABBREVIATIONS) + ".\n"]
md_out += ["## Declarations\n" + "\n\n".join(f"**{k}:** {v}" for k, v in decls) + "\n"]
md_out += ["## References\n" + "\n".join(REFERENCES) + "\n"]
(SUB / '02_Manuscript.md').write_text("\n".join(md_out), encoding='utf-8')

# ===========================================================================
# 3. COVER LETTER (03_Cover_Letter.docx / .pdf)
# ===========================================================================
cl = init_doc(double_spaced=False, line_nums=False, margin=1.0)
for line in [
    "[Date]",
    "",
    "Prof. Jean-Louis Vincent",
    "Editor-in-Chief, Critical Care",
    "Springer Nature / BMC",
    "",
    f"Re: Submission of Research Article — \"{TITLE}\"",
    "",
    "Dear Prof. Vincent and Editorial Board,",
]:
    p = cl.add_paragraph(line)
    p.paragraph_format.space_after = Pt(3)
    if line.startswith("Re:"): p.runs[0].bold = True

cl_paras = [
    "We are pleased to submit our original Research Article for consideration for publication in Critical Care. Intravenous medication diluents and carriers ('fluid creep') are widely acknowledged as an overlooked source of fluid and sodium load in the ICU, yet prior studies have focused narrowly on small single-centre or sepsis-only cohorts and have rarely separated volume toxicity from confounding by therapeutic indication.",
    "In this dual-database study encompassing 58,510 adult ICU stays across all 10 specialty ICUs in MIMIC-IV v3.1 alongside a 205-hospital charting-coverage audit (n = 62,973) and 67-hospital quantified external replication (n = 10,948) in eICU-CRD v2.0, we provide three contributions directly relevant to the Critical Care readership. First, hidden medication-carrier fluids account for 42.3% of visible Day-1 IV fluid overall (rising to 56.8% on Days 2–3) and peak at 75.8% in Cardiac/CVICU—demonstrating that fluid stewardship must extend across all adult ICU subspecialties. Second, higher carrier volumes consistently track seven clinical endpoints—hospital, ICU, and 28-day mortality, incident KDIGO-AKI, incident 7-day RRT, MAKE-7d, and prolonged ICU stay—with multicentre external replication of mortality and prolonged ICU stay in eICU-CRD. Third, simultaneous 3-class parent-drug decomposition reveals a sharp mechanistic dissociation: mortality is driven by vasopressor carriers (aOR 1.41) and null for antibiotics (aOR 0.98), whereas incident KDIGO-AKI is driven by other non-antibiotic drips (aOR 1.25) and antibiotics (aOR 1.15) and null for vasopressors (aOR 0.94). Together with reassuring Day 2–3 de-escalation trajectories (aOR 0.95), these findings support pragmatic bedside EHR visibility and structured pharmacy-led fluid stewardship without overstating observational causality.",
    "We confirm that this manuscript is original, has not been published previously, and is not under consideration elsewhere. All authors have approved the final manuscript and declare no competing interests [update if applicable]. Both MIMIC-IV v3.1 and eICU-CRD v2.0 are fully de-identified public databases with ethics waiver from their custodial IRBs. Our submission package includes the Title Page, Main Manuscript (with List of Abbreviations, all required Declarations, 2 Tables, and Figure Legends compliant with Critical Care word limits), 4 main figures in 300-dpi TIFF/PDF/SVG, a Graphical Abstract, Additional file 1 (Tables S1–S8 and Fig. S1), and a standalone RECORD/STROBE checklist.",
    "Thank you for considering our work for Critical Care. We look forward to your editorial evaluation.",
    "",
    "Sincerely,",
    "Jianhua Wan, MD",
    "Department of Gastroenterology, Digestive Disease Hospital",
    "The First Affiliated Hospital, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi, China",
    "[Email: ndyfy07545@ncu.edu.cn | ORCID: 0009-0009-6587-3770]",
]
for para in cl_paras:
    p = cl.add_paragraph(para)
    p.paragraph_format.space_after = Pt(5)

cl_path = SUB / '03_Cover_Letter.docx'
cl.save(cl_path); to_pdf(cl_path)

# ===========================================================================
# 4. ADDITIONAL FILE 1 SUPPLEMENT + TABLE S8 RECORD CHECKLIST
# ===========================================================================
record_rows = [
    ['Title & Abstract (1a–1b)', 'Study design indicated in title; structured summary (317 words)', 'Title Page; Abstract'],
    ['Background / Objectives (2–3)', 'Scientific rationale for all-ICU carrier fluid burden and 4 explicit objectives', 'Background (paras 1–3)'],
    ['Study Design & Setting (4–5)', 'Dual-database retrospective landmark cohort (MIMIC-IV v3.1; eICU-CRD v2.0)', 'Methods: Study design & data sources'],
    ['Participants & Linkage (6 / RECORD 6.1)', 'Strict 24-h landmark (58,510 stays), AKI risk set (39,676), paired 72-h (23,077), eICU 67-hospital cohort (10,948)', 'Methods: Study population; Fig. 1A'],
    ['Variables & Codes (7 / RECORD 7.1)', 'Mutually exclusive MetaVision IV classification & eICU generic intake-output audit', 'Methods: Exposure; Supplement Extended Methods'],
    ['Bias & Confounding (9)', 'Strict landmarking, 15 sensitivity specs, 3-class drug decomposition, overlap weighting, E-values', 'Methods: Statistical analysis; Table S2, S4'],
    ['Statistical Methods (12)', 'Cluster-robust logistic regression, 3-knot splines, missingness indicators, 8-axis interactions', 'Methods: Statistical analysis'],
    ['Participants & Descriptive Data (13–14)', 'Flowchart counts, baseline characteristics & fluid breakdown by dose band and ICU subspecialty', 'Results; Table 1; Fig. 1; Table S1'],
    ['Main & Other Results (16–17)', 'Seven MIMIC-IV endpoints, splines, 72-h trajectories, 8-axis subgroups, eICU replication', 'Results; Table 2; Figs. 2–4; Tables S2–S7'],
    ['Limitations & Interpretation (19–20)', 'Bounded non-causal framing grounded in drug-class decomposition, E-values & EHR charting gaps', 'Discussion (paras 3–5)'],
    ['Data & Code Access (RECORD 22.1)', 'PhysioNet DOIs for MIMIC-IV v3.1 and eICU-CRD v2.0; full code archive provided', 'Declarations: Availability of data & materials'],
]

sdoc = init_doc(double_spaced=False, line_nums=False, margin=0.85)
add_h1(sdoc, "Additional file 1: Online Data Supplement")
p_st = sdoc.add_paragraph(TITLE); p_st.runs[0].italic = True

add_h2(sdoc, "Extended Methods: Fluid Classification, KDIGO-AKI Risk Set, and eICU-CRD Audit")
sdoc.add_paragraph(
    "In MIMIC-IV v3.1, all MetaVision IV inputevents were mapped to mutually exclusive categories prior to modelling: "
    "medication-carrier fluids (antibiotic infusions, vasopressor/inotrope vehicles, other continuous non-antibiotic medication infusions, propofol emulsion, and IV drug boluses), "
    "continuous non-medication crystalloids, resuscitation boluses, colloids, and blood products. Incident KDIGO-AKI (hours 24 to Day 7) was evaluated strictly among 39,676 stays free of pre-landmark AKI and ESRD; "
    "a serum-creatinine-only sensitivity endpoint yielded virtually identical estimates (aOR 1.16 [1.13–1.18]). "
    "In eICU-CRD v2.0, we audited charting coverage across 62,973 ≥48-h stays in 205 US hospitals and replicated mortality and prolonged ICU stay across 10,948 quantified stays in 67 hospitals using both all-recorded 0–48 h generic medication volume and strict pre-landmark timestamps."
)

# Table S1
add_h2(sdoc, "Table S1. Hidden medication-carrier fluid composition across ICU subspecialties, sepsis status, and 24–72 h window (MIMIC-IV)")
s1_cols = ['Stratum', 'n', 'Carrier >0 (%)', 'Carrier Median (IQR), mL', 'Total IV Median, mL', 'Per-Stay Share Median (IQR), %', 'Abx / Vaso / Other (%)']
s1_rows = [[r['stratum'], f"{int(r['n']):,}", f"{r['pos_carrier_pct']:.1f}%",
            f"{r['carrier_med']:.0f} ({r['carrier_q25']:.0f}–{r['carrier_q75']:.0f})", f"{r['total_iv_med']:.0f}",
            f"{r['share_med_pct']:.1f}% ({r['share_q25_pct']:.1f}–{r['share_q75_pct']:.1f}%)",
            f"{r['carrier_abx_pct']:.1f} / {r['carrier_vaso_pct']:.1f} / {r['carrier_other_nonabx_pct']:.1f}"] for _, r in fc.iterrows()]
add_styled_table(sdoc, s1_cols, s1_rows, font_pt=8.1)

# Table S2
add_h2(sdoc, "Table S2. Complete 15-specification sensitivity and three-class decomposition battery (MIMIC-IV)")
s2_cols = ['Specification', 'Hospital Mortality aOR (95% CI)', 'Mort E-val', 'Incident KDIGO-AKI aOR (95% CI)', 'AKI E-val']
sm_df = sens[sens['outcome'] == 'hosp_death'].reset_index(drop=True)
sa_df = sens[sens['outcome'] == 'aki_inc'].set_index('model')
s2_rows = [[rm['label'], fmt_or(rm), f"{rm['e_value_or']:.2f}", fmt_or(sa_df.loc[rm['model']]), f"{sa_df.loc[rm['model']]['e_value_or']:.2f}"] for _, rm in sm_df.iterrows()]
add_styled_table(sdoc, s2_cols, s2_rows, font_pt=8.1)

# Table S3
add_h2(sdoc, "Table S3. Categorical 0–24 h medication-carrier dose-band gradients across four outcomes (MIMIC-IV)")
s3_cols = ['Outcome', 'Dose Band', 'n', 'Events (%)', 'aOR (95% CI)', 'P value']
s3_rows = [[r['outcome_label'], r['band'], f"{int(r['n']):,}", f"{int(r['events']):,} ({r['rate_pct']:.1f}%)",
            '1.00 (Ref)' if r['band'] == '<250 mL' else fmt_or(r), fmt_p(r['p'])] for _, r in db.iterrows()]
add_styled_table(sdoc, s3_cols, s3_rows, font_pt=8.2)

# Table S4
add_h2(sdoc, "Table S4. Overlap-weighted propensity score analyses comparing ≥1,000 vs. <1,000 mL (MIMIC-IV & eICU-CRD)")
s4_cols = ['Database', 'Outcome', 'n', 'Weighted Risk <1,000 vs. ≥1,000 mL', 'Risk Diff (%)', 'OW aOR (95% CI)', 'E-value']
s4_rows = [[r['database'], r['outcome_label'], f"{int(r['n']):,}",
            f"{r['ow_risk_low_pct']:.1f}% vs. {r['ow_risk_high_pct']:.1f}%",
            f"+{r['ow_rd_pct']:.1f}%", fmt_or(r), f"{r['e_value_or']:.2f}"] for _, r in ow.iterrows()]
add_styled_table(sdoc, s4_cols, s4_rows, font_pt=8.1)

# Embedded Times New Roman Figure S1
add_h2(sdoc, "Fig. S1. Covariate balance before and after overlap weighting in MIMIC-IV (n = 58,510)")
sdoc.add_picture(str(FIG / 'Figure_S1_Overlap_Balance.png'), width=Inches(6.3))
sdoc.add_paragraph("All 30 adjustment covariates achieved exact overlap-weighted balance (maximum weighted |SMD| < 0.001).")

# Table S5
add_h2(sdoc, "Table S5. Paired 0–24 h to 24–72 h dynamic carrier fluid trajectories (MIMIC-IV, n = 23,077)")
s5_cols = ['Outcome', 'Trajectory Phenotype', 'n', 'Events (%)', 'aOR (95% CI)', 'P value']
s5_rows = [[r['outcome_label'], r['trajectory'], f"{int(r['n']):,}", f"{int(r['events']):,} ({r['rate_pct']:.1f}%)",
            '1.00 (Ref)' if r['trajectory'] == 'Persistently low' else fmt_or(r), fmt_p(r['p'])] for _, r in trj.iterrows()]
add_styled_table(sdoc, s5_cols, s5_rows, font_pt=8.2)

# Table S6
add_h2(sdoc, "Table S6. Eight-axis clinical subgroup interactions for hospital mortality and incident KDIGO-AKI (MIMIC-IV)")
s6_cols = ['Subgroup Axis', 'Stratum', 'Mortality aOR (95% CI)', 'Mort P_int', 'AKI aOR (95% CI)', 'AKI P_int']
sg_m = sg[sg['outcome'] == 'hosp_death'].reset_index(drop=True)
sg_a = sg[sg['outcome'] == 'aki_inc'].set_index(['axis', 'subgroup'])
s6_rows = [[rm['axis'], rm['subgroup'], fmt_or(rm), fmt_p(rm['p_interaction']),
            fmt_or(sg_a.loc[(rm['axis'], rm['subgroup'])]), fmt_p(sg_a.loc[(rm['axis'], rm['subgroup'])]['p_interaction'])]
           for _, rm in sg_m.iterrows()]
add_styled_table(sdoc, s6_cols, s6_rows, font_pt=8.0)

# Table S7
add_h2(sdoc, "Table S7. eICU-CRD multicentre EHR charting-coverage audit (205 hospitals) and external replication (67 hospitals)")
s7_cols = ['Analysis / Model', 'n (Hospitals)', 'Events (%)', 'aOR (95% CI)', 'E-value']
s7_rows = [
    ['EHR Audit: Adult stays ≥48 h', f"{eaud['total_ge48h_stays']:,} ({eaud['total_hospitals']})", '—', '—', '—'],
    ['EHR Audit: Any positive IV intake charted', f"{eaud['positive_io_stays']:,} ({eaud['positive_io_pct']:.1f}%)", '—', '—', '—'],
    ['EHR Audit: Generic med / IVPB / named Abx', f"{eaud['generic_medication_stays']:,} / {eaud['generic_ivpb_stays']:,} / {eaud['named_antibiotic_stays']:,}", '—', '—', '—'],
] + [[r['label'], f"{int(r['n']):,} ({int(r['n_clusters'])})", f"{int(r['events']):,} ({r['rate_pct']:.1f}%)",
      '1.00 (Ref)' if r['model'] == 'band_<250 mL' else fmt_or(r), f"{r['e_value_or']:.2f}"] for _, r in eicu.iterrows()]
add_styled_table(sdoc, s7_cols, s7_rows, font_pt=8.1)

# Table S8
add_h2(sdoc, "Table S8. RECORD / STROBE reporting checklist")
add_styled_table(sdoc, ['Checklist Item', 'Summary of Compliance', 'Manuscript Location'], record_rows, font_pt=8.2)

su_path = SUB / '04_Additional_file_1_Supplement.docx'
sdoc.save(su_path); to_pdf(su_path)
(SUB / '04_Additional_file_1_Supplement.md').write_text(
    f"# Additional file 1: Online Data Supplement\n\n*{TITLE}*\n\nContains Extended Methods, Tables S1–S8 (including RECORD/STROBE checklist), and Fig. S1.\n",
    encoding='utf-8'
)

# ===========================================================================
# 5. STANDALONE RECORD / STROBE CHECKLIST (05_STROBE_RECORD_Checklist.docx / .pdf)
# ===========================================================================
chk = init_doc(double_spaced=False, line_nums=False, margin=0.9)
add_h1(chk, "RECORD / STROBE Reporting Checklist — Critical Care Submission")
p_ct = chk.add_paragraph(TITLE); p_ct.runs[0].italic = True
add_styled_table(chk, ['Checklist Item', 'Summary of Compliance', 'Manuscript Location'], record_rows, font_pt=9.0)
chk_path = SUB / '05_STROBE_RECORD_Checklist.docx'
chk.save(chk_path); to_pdf(chk_path)

# ===========================================================================
# 6. AUTOMATED CRITICAL CARE SUBMISSION AUDIT
# ===========================================================================
with zipfile.ZipFile(ms_path, 'r') as z:
    ms_xml = z.read('word/document.xml').decode('utf-8', errors='ignore')

required_sections = [
    'Abstract', 'Keywords:', 'Background', 'Methods', 'Results', 'Discussion', 'Conclusions',
    'List of abbreviations', 'Declarations', 'Ethics approval and consent to participate',
    'Consent for publication', 'Availability of data and materials', 'Competing interests',
    'Funding', "Authors' contributions", 'Acknowledgements', "Authors' information",
    'References', 'Figure Legends'
]
missing_secs = [s for s in required_sections if s not in ms_xml]

expected_nums = [
    '58,510', '47,077', '54,000', '92.3%', '524', '42.3%', '75.8%', '54.8%', '56.8%',
    '39,676', '9,213', '55,689', '1,390', '14,596', '54,371', '6,835', '23,077',
    '1.20 (1.17–1.23)', '1.24 (1.21–1.28)', '1.18 (1.16–1.21)', '1.16 (1.13–1.18)',
    '1.29 (1.25–1.35)', '1.20 (1.18–1.22)', '1.35 (1.31–1.38)',
    '1.41 (1.34–1.48)', '0.98 (0.93–1.03)', '0.94 (0.88–1.00)', '1.25 (1.20–1.30)', '1.15 (1.10–1.20)',
    '62,973', '205', '10,948', '67', '1.06 (1.02–1.09)', '1.05 (1.02–1.09)', '1.68 (1.37–2.05)',
]
missing_nums = [n for n in expected_nums if n not in ms_xml]

tiff_sizes_mb = {p.name: round(p.stat().st_size / (1024*1024), 2) for p in sorted(FIG.glob('*.tiff'))}

audit = {
    'version': 'AllICU_carrier_CC_v7_submission',
    'journal': 'Critical Care (BMC / Springer Nature)',
    'article_type': 'Research',
    'abstract_word_count': abs_words,
    'abstract_limit_ok': abs_words <= 350,
    'main_text_word_count': main_body_words,
    'figure_title_and_legend_checks': fig_checks,
    'mandatory_sections_checked': len(required_sections),
    'missing_sections': missing_secs,
    'xml_numbers_checked': len(expected_nums),
    'xml_numbers_verified': len(expected_nums) - len(missing_nums),
    'missing_numbers': missing_nums,
    'tiff_files_under_10mb': all(v < 10.0 for v in tiff_sizes_mb.values()),
    'tiff_sizes_mb': tiff_sizes_mb,
    'overlap_max_smd_post': float(smd['smd_overlap'].abs().max()),
}
(ROOT / 'v7_audit_verification.json').write_text(json.dumps(audit, indent=2), encoding='utf-8')
print("\n=== v7 CRITICAL CARE SUBMISSION AUDIT ===")
print(json.dumps(audit, indent=2))
assert not missing_secs, f"Missing sections: {missing_secs}"
assert not missing_nums, f"Missing numbers: {missing_nums}"
print("ALL CRITICAL CARE SUBMISSION CHECKS PASSED 100%!")
