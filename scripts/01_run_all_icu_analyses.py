"""Comprehensive v6 All-ICU Dual-Database (MIMIC-IV + eICU-CRD) Multi-Outcome Statistical Pipeline."""
import gzip, json, pickle, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import chi2, norm
from scipy.special import expit

warnings.filterwarnings('ignore')

import os
REPO = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('DATA_DIR', REPO / 'data'))
OUT  = Path(os.environ.get('OUT_DIR', REPO / 'results' / 'tables'))
OUT.mkdir(parents=True, exist_ok=True)

def evalue_or(or_val):
    if pd.isna(or_val) or or_val <= 1.0:
        return 1.0
    rr = np.sqrt(or_val)
    return float(rr + np.sqrt(rr * (rr - 1.0)))

class LogitResult:
    def __init__(self, names, beta, cov):
        self.params = pd.Series(beta, index=names)
        self.cov_df = pd.DataFrame(cov, index=names, columns=names)
        self.bse = pd.Series(np.sqrt(np.maximum(np.diag(cov), 1e-18)), index=names)
        z = self.params / self.bse
        self.pvalues = pd.Series(2.0 * norm.sf(np.abs(z)), index=names)
    def cov_params(self):
        return self.cov_df

def irls_logit(X, y, w=None, max_iter=60, tol=1e-8, ridge=1e-6):
    n, k = X.shape
    if w is None:
        w = np.ones(n, dtype=float)
    beta = np.zeros(k, dtype=float)
    p0 = np.clip(np.sum(w * y) / np.sum(w), 1e-5, 1.0 - 1e-5)
    beta[0] = np.log(p0 / (1.0 - p0))
    def obj(b):
        eta = X @ b
        ll = np.sum(w * (y * eta - np.logaddexp(0.0, eta)))
        return ll - 0.5 * ridge * np.sum(b[1:] ** 2)
    cur_ll = obj(beta)
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -25.0, 25.0)
        mu = expit(eta)
        W = w * np.maximum(mu * (1.0 - mu), 1e-9)
        pen = np.zeros(k, dtype=float)
        pen[1:] = ridge * beta[1:]
        grad = X.T @ (w * (y - mu)) - pen
        H = (X.T * W) @ X
        H[1:, 1:].flat[::k] += ridge
        H[0, 0] += 1e-10
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        # Backtracking line search to guarantee monotone convergence
        alpha = 1.0
        for _ls in range(20):
            cand = beta + alpha * step
            cand_ll = obj(cand)
            if np.isfinite(cand_ll) and cand_ll >= cur_ll - 1e-10:
                beta = cand
                cur_ll = cand_ll
                break
            alpha *= 0.5
        if np.max(np.abs(alpha * step)) < tol:
            break
    eta = np.clip(X @ beta, -25.0, 25.0)
    mu = expit(eta)
    W = w * np.maximum(mu * (1.0 - mu), 1e-9)
    H = (X.T * W) @ X
    H[1:, 1:].flat[::k] += ridge
    H[0, 0] += 1e-10
    return beta, mu, H

def fit_cluster_logit(df, y_col, X_cols, cluster_col, target_col, weights=None):
    mask = df[y_col].notna().values
    sub = df.loc[mask, [y_col, cluster_col] + X_cols].copy().reset_index(drop=True)
    y = sub[y_col].astype(float).values
    keep_x = [c for c in X_cols if sub[c].nunique(dropna=False) > 1]
    X_mat = np.column_stack([np.ones(len(sub), dtype=float)] + [sub[c].astype(float).values for c in keep_x])
    names = ['const'] + keep_x
    w = np.ones(len(sub), dtype=float) if weights is None else np.asarray(weights, dtype=float)
    beta, mu, H = irls_logit(X_mat, y, w)
    # Exact cluster-robust Huber-White sandwich covariance
    scores = X_mat * (w * (y - mu))[:, None]
    cl_codes, cl_uniques = pd.factorize(sub[cluster_col].values)
    G = len(cl_uniques)
    k = len(names)
    S_cl = np.zeros((G, k), dtype=float)
    np.add.at(S_cl, cl_codes, scores)
    meat = S_cl.T @ S_cl
    bread = np.linalg.inv(H)
    scale = (G / max(G - 1, 1))
    cov = scale * (bread @ meat @ bread)
    res = LogitResult(names, beta, cov)
    b = res.params[target_col]
    se = res.bse[target_col]
    or_v = float(np.exp(b))
    lo = float(np.exp(b - 1.96 * se))
    hi = float(np.exp(b + 1.96 * se))
    p = float(res.pvalues[target_col])
    return {
        'n': int(len(sub)), 'events': int(y.sum()), 'rate_pct': float(y.mean() * 100.0),
        'n_clusters': int(G),
        'OR': or_v, 'lo': lo, 'hi': hi, 'p': p,
        'e_value_or': evalue_or(or_v), 'e_value_lo': evalue_or(lo),
    }, res

def predict_ps(df, treat_col, covs):
    keep_c = [c for c in covs if df[c].nunique(dropna=False) > 1]
    X_mat = np.column_stack([np.ones(len(df), dtype=float)] + [df[c].astype(float).values for c in keep_c])
    y = df[treat_col].astype(float).values
    _, mu, _ = irls_logit(X_mat, y)
    return np.clip(mu, 1e-6, 1.0 - 1e-6)

def rcs3_basis(x, k1, k2, k3):
    x = np.asarray(x, dtype=float)
    def pos3(v):
        return np.maximum(v, 0.0) ** 3
    s2 = (pos3(x - k1) - pos3(x - k2) * (k3 - k1) / (k3 - k2) + pos3(x - k3) * (k2 - k1) / (k3 - k2)) / ((k3 - k1) ** 2)
    return x, s2

def fmt_med_iqr(s, dec=0):
    s = pd.to_numeric(s, errors='coerce').dropna()
    if len(s) == 0:
        return '—'
    q50, q25, q75 = s.median(), s.quantile(0.25), s.quantile(0.75)
    return f"{q50:.{dec}f} ({q25:.{dec}f}–{q75:.{dec}f})"

def fmt_n_pct(s):
    s = pd.to_numeric(s, errors='coerce').dropna()
    n = int((s > 0).sum())
    return f"{n:,} ({n/len(s)*100:.1f}%)"

# ===========================================================================
# 1. LOAD & PREPARE MIMIC-IV ALL-ADULT ICU COHORT
# ===========================================================================
print("Loading MIMIC-IV all-adult ICU dataset...")
m_raw = pd.read_csv(DATA / 'mimic_lm24.csv.gz', low_memory=False)
m = m_raw[m_raw['recorded_iv_0_24h'].fillna(0) > 0].copy().reset_index(drop=True)

# Derive outcomes
m['intime_dt'] = pd.to_datetime(m['intime'], errors='coerce')
m['dod_dt'] = pd.to_datetime(m['dod'], errors='coerce')
m['death_28d'] = (((m['dod_dt'] - m['intime_dt']).dt.total_seconds() / 86400.0 <= 29.0) & m['dod_dt'].notna()) | (
    (m['hosp_death'] == 1) & (m['los'] <= 29.0)
)
m['death_28d'] = m['death_28d'].astype(int)
m['hosp_death'] = m['hosp_death'].astype(int)
m['icu_death'] = m['icu_death'].astype(int)
m['esrd_flag'] = m['esrd_any'].fillna(False).astype(bool)
m['rrt_7d_int'] = np.where(~m['esrd_flag'], m['rrt_7d'].fillna(False).astype(int), np.nan)
m['aki_inc'] = np.where(m['risk_evaluable'] == True, m['event_serum_or_rrt'].astype(float), np.nan)
m['aki_serum'] = np.where(m['risk_evaluable'] == True, m['event_serum'].astype(float), np.nan)
# MAKE-7d: competing-risk-free composite among non-ESRD stays (post-24h hospital death or incident AKI/RRT)
m['make_7d'] = np.where(
    ~m['esrd_flag'],
    ((m['hosp_death'] == 1) | (m['aki_24to7d_incident_kdigo'].fillna(False).astype(bool)) | (m['rrt_7d'].fillna(False).astype(bool))).astype(float),
    np.nan
)
m['prolonged_icu_7d'] = np.where(m['icu_death'] == 0, (m['los'] >= 7.0).astype(float), np.nan)

# Exposures (per 500 mL)
m['carrier_ml'] = m['med_total_0_24h'].fillna(0.0)
m['carrier_500'] = m['carrier_ml'] / 500.0
m['aqueous_500'] = m['med_aqueous_0_24h'].fillna(0.0) / 500.0
m['abx_500'] = m['antibiotic_infusion_0_24h'].fillna(0.0) / 500.0
m['vaso_car_500'] = m['vasopressor_carrier_0_24h'].fillna(0.0) / 500.0
m['other_nonabx_500'] = np.maximum(m['carrier_ml'] - m['antibiotic_infusion_0_24h'].fillna(0.0) - m['vasopressor_carrier_0_24h'].fillna(0.0), 0.0) / 500.0
m['nonabx_500'] = np.maximum(m['carrier_ml'] - m['antibiotic_infusion_0_24h'].fillna(0.0), 0.0) / 500.0
m['carrier_share_10pct'] = m['med_share_0_24h'].fillna(0.0) * 10.0  # per +10% share
m['carrier_kg_5'] = np.where(m['weight_final'] > 25, (m['carrier_ml'] / m['weight_final']) / 5.0, np.nan)

# Unit grouping for subspecialty analysis
def map_unit(u):
    u = str(u)
    if u in ('MICU', 'MICU/SICU'):
        return 'Medical / Mixed ICU'
    if u in ('SICU', 'TSICU'):
        return 'Surgical / Trauma ICU'
    if u in ('CVICU', 'CCU'):
        return 'Cardiac / CVICU'
    if 'Neuro' in u:
        return 'Neuro ICU'
    return 'Other ICU'

m['unit_grp'] = m['unit'].apply(map_unit)

# Covariate design matrix preparation
m['age_10'] = m['age_at_intime'].fillna(m['age_at_intime'].median()) / 10.0
m['male_i'] = m['male'].fillna(0).astype(float)
m['emerg_adm'] = (m['adm_type_c'].astype(str).str.upper().str.contains('EMER|URGENT')).astype(float)
for u in ['Surgical / Trauma ICU', 'Cardiac / CVICU', 'Neuro ICU', 'Other ICU']:
    m[f'u_{u[:4]}'] = (m['unit_grp'] == u).astype(float)
m['era_2020'] = (~m['era_2008_2019'].fillna(True).astype(bool)).astype(float)
for bcol in ['sepsis', 'shock', 'chf', 'ckd', 'liver', 'diabetes', 'invasive_vent_24h', 'niv_24h', 'vaso_any_24h']:
    m[bcol] = pd.to_numeric(m[bcol], errors='coerce').fillna(0).astype(float)

lab_cols = ['creat_base_adj', 'bun_base', 'lactate_base', 'albumin_base', 'hct_base', 'plt_base', 'wbc_base']
for lc in lab_cols:
    vals = pd.to_numeric(m[lc], errors='coerce')
    m[f'{lc}_miss'] = vals.isna().astype(float)
    med = vals.median()
    # Log-transform skewed labs
    if lc in ('creat_base_adj', 'bun_base', 'lactate_base', 'wbc_base'):
        m[f'{lc}_imp'] = np.log1p(np.maximum(vals.fillna(med), 0.0))
    else:
        m[f'{lc}_imp'] = vals.fillna(med)

m['cryst_cont_L'] = m['continuous_crystalloid_0_24h'].fillna(0.0) / 1000.0
m['resus_bolus_L'] = m['resuscitation_bolus_0_24h'].fillna(0.0) / 1000.0
m['blood_L'] = m['blood_0_24h'].fillna(0.0) / 1000.0
m['colloid_L'] = m['colloid_0_24h'].fillna(0.0) / 1000.0
m['total_iv_L'] = m['recorded_iv_0_24h'].fillna(0.0) / 1000.0
m['balance_iv_L'] = m['balance_iv_0_24h'].fillna(m['balance_iv_0_24h'].median()) / 1000.0
m['n_med_drugs'] = pd.to_numeric(m['n_med_drugs_0_24h'], errors='coerce').fillna(0.0)
m['n_vaso_drugs'] = pd.to_numeric(m['n_vaso_drugs_0_24h'], errors='coerce').fillna(0.0)

BASE_COVS = (
    ['age_10', 'male_i', 'emerg_adm', 'u_Surg', 'u_Card', 'u_Neur', 'u_Othe',
     'era_2020',
     'sepsis', 'shock', 'chf', 'ckd', 'liver', 'diabetes',
     'invasive_vent_24h', 'niv_24h', 'vaso_any_24h']
    + [f'{lc}_imp' for lc in lab_cols]
    + [f'{lc}_miss' for lc in lab_cols]
    + ['cryst_cont_L', 'resus_bolus_L', 'blood_L', 'colloid_L']
)

# ===========================================================================
# 2. LOAD & PREPARE eICU-CRD MULTICENTRE EXTERNAL COHORT
# ===========================================================================
print("Loading eICU-CRD multicentre dataset...")
with gzip.open(DATA / 'eicu_label_flags.pkl.gz', 'rb') as f:
    ef = pickle.load(f)
with gzip.open(DATA / 'eicu_24h_cohort.pkl.gz', 'rb') as f:
    ec24 = pickle.load(f)[['patientunitstayid', 'unitdischargestatus', 'apacheadmissiondx']].drop_duplicates('patientunitstayid')
g48 = pd.read_csv(DATA / 'eicu_generic48.csv.gz')
gf = pd.read_csv(DATA / 'eicu_generic48_features.csv.gz')
eicu = g48.merge(gf[['patientunitstayid', 'hr_0_12', 'hr_12_24', 'map_0_12', 'map_12_24', 'rr_0_12', 'rr_12_24',
                      'spo2_0_12', 'spo2_12_24', 'creat_timely', 'bun_timely', 'hct_timely', 'plt_timely', 'wbc_timely']],
                 on='patientunitstayid', how='left').merge(ec24, on='patientunitstayid', how='left')

eicu['hosp_death'] = eicu['event'].astype(int)
eicu['icu_death'] = (eicu['unitdischargestatus'].astype(str) == 'Expired').astype(int)
eicu['prolonged_icu_7d'] = np.where(eicu['icu_death'] == 0, (eicu['unitdischargeoffset'] >= 10080).astype(float), np.nan)
eicu['age_10'] = pd.to_numeric(eicu['age_num'], errors='coerce').fillna(65.0) / 10.0
eicu['female_i'] = pd.to_numeric(eicu['female'], errors='coerce').fillna(0.0)
eicu['wt_imp'] = pd.to_numeric(eicu['admissionweight'], errors='coerce').fillna(pd.to_numeric(eicu['admissionweight'], errors='coerce').median())
eicu['wt_miss'] = pd.to_numeric(eicu['admissionweight'], errors='coerce').isna().astype(float)
eicu['sepsis_dx'] = eicu['apacheadmissiondx'].astype(str).str.lower().str.contains('sepsis|septic').astype(float)

def map_eicu_unit(u):
    u = str(u)
    if u in ('Med-Surg ICU', 'MICU'):
        return 'Medical / Mixed ICU'
    if u in ('SICU',):
        return 'Surgical / Trauma ICU'
    if any(k in u for k in ('Cardiac', 'CCU', 'CTICU', 'CSICU')):
        return 'Cardiac / CVICU'
    if 'Neuro' in u:
        return 'Neuro ICU'
    return 'Other ICU'

eicu['unit_grp'] = eicu['unittype'].apply(map_eicu_unit)
for u in ['Surgical / Trauma ICU', 'Cardiac / CVICU', 'Neuro ICU', 'Other ICU']:
    eicu[f'eu_{u[:4]}'] = (eicu['unit_grp'] == u).astype(float)

e_labs = ['creat_timely', 'bun_timely', 'hct_timely', 'plt_timely', 'wbc_timely']
e_vits = ['hr_12_24', 'map_12_24', 'rr_12_24', 'spo2_12_24']
for col in e_labs + e_vits:
    v = pd.to_numeric(eicu[col], errors='coerce')
    if col.endswith('12_24'):
        alt = pd.to_numeric(eicu[col.replace('12_24', '0_12')], errors='coerce')
        v = v.fillna(alt)
    eicu[f'{col}_miss'] = v.isna().astype(float)
    med = v.median()
    if col in ('creat_timely', 'bun_timely', 'wbc_timely'):
        eicu[f'{col}_imp'] = np.log1p(np.maximum(v.fillna(med), 0.0))
    else:
        eicu[f'{col}_imp'] = v.fillna(med)

EICU_COVS = (
    ['age_10', 'female_i', 'wt_imp', 'wt_miss', 'sepsis_dx', 'eu_Surg', 'eu_Card', 'eu_Neur', 'eu_Othe']
    + [f'{c}_imp' for c in e_labs + e_vits]
    + [f'{c}_miss' for c in e_labs + e_vits]
)

# ===========================================================================
# 3. TABLE 1 & HIDDEN FLUID COMPOSITION BY SUBSPECIALTY
# ===========================================================================
print("Building Table 1 and fluid composition summaries...")
m['band'] = pd.cut(m['carrier_ml'], bins=[-1, 249.999, 499.999, 999.999, 1e9],
                   labels=['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL'])

t1_rows = []
for lbl, sub in [('MIMIC All (0–24 h)', m)] + [(f'MIMIC {b}', m[m['band'] == b]) for b in ['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL']]:
    aki_s = sub[sub['aki_inc'].notna()]
    rrt_s = sub[sub['rrt_7d_int'].notna()]
    mk_s = sub[sub['make_7d'].notna()]
    pr_s = sub[sub['prolonged_icu_7d'].notna()]
    t1_rows.append({
        'group': lbl, 'N': int(len(sub)),
        'age': fmt_med_iqr(sub['age_at_intime'], 0),
        'male': fmt_n_pct(sub['male_i']),
        'med_mixed_icu': fmt_n_pct(sub['unit_grp'] == 'Medical / Mixed ICU'),
        'cardiac_icu': fmt_n_pct(sub['unit_grp'] == 'Cardiac / CVICU'),
        'surg_icu': fmt_n_pct(sub['unit_grp'] == 'Surgical / Trauma ICU'),
        'sepsis': fmt_n_pct(sub['sepsis']),
        'shock': fmt_n_pct(sub['shock']),
        'inv_vent': fmt_n_pct(sub['invasive_vent_24h']),
        'vasopressor': fmt_n_pct(sub['vaso_any_24h']),
        'creat': fmt_med_iqr(sub['creat_base_adj'], 2),
        'lactate': fmt_med_iqr(sub['lactate_base'], 1),
        'carrier_ml': fmt_med_iqr(sub['carrier_ml'], 0),
        'aqueous_ml': fmt_med_iqr(sub['med_aqueous_0_24h'], 0),
        'abx_ml': fmt_med_iqr(sub['antibiotic_infusion_0_24h'], 0),
        'vaso_ml': fmt_med_iqr(sub['vasopressor_carrier_0_24h'], 0),
        'cryst_cont_ml': fmt_med_iqr(sub['continuous_crystalloid_0_24h'], 0),
        'resus_ml': fmt_med_iqr(sub['resuscitation_bolus_0_24h'], 0),
        'total_iv_ml': fmt_med_iqr(sub['recorded_iv_0_24h'], 0),
        'carrier_share_pct': fmt_med_iqr(sub['med_share_0_24h'] * 100.0, 1),
        'hosp_death': fmt_n_pct(sub['hosp_death']),
        'icu_death': fmt_n_pct(sub['icu_death']),
        'death_28d': fmt_n_pct(sub['death_28d']),
        'aki_inc': fmt_n_pct(aki_s['aki_inc']) + f" [n={len(aki_s):,}]",
        'rrt_7d': fmt_n_pct(rrt_s['rrt_7d_int']),
        'make_7d': fmt_n_pct(mk_s['make_7d']),
        'prolonged_icu': fmt_n_pct(pr_s['prolonged_icu_7d']),
    })
pd.DataFrame(t1_rows).to_csv(OUT / 'table1_all_icu.csv', index=False)

# Fluid composition by ICU subspecialty & Sepsis status
comp_rows = []
for lbl, sub in (
    [('All Adult ICU (0–24 h)', m), ('Sepsis', m[m['sepsis'] == 1]), ('Non-Sepsis', m[m['sepsis'] == 0])]
    + [(u, m[m['unit_grp'] == u]) for u in ['Medical / Mixed ICU', 'Cardiac / CVICU', 'Surgical / Trauma ICU', 'Neuro ICU']]
):
    tot_iv = sub['recorded_iv_0_24h'].sum()
    tot_car = sub['carrier_ml'].sum()
    comp_rows.append({
        'stratum': lbl, 'n': int(len(sub)),
        'pos_carrier_pct': float((sub['carrier_ml'] > 0).mean() * 100.0),
        'carrier_med': float(sub['carrier_ml'].median()),
        'carrier_q25': float(sub['carrier_ml'].quantile(0.25)),
        'carrier_q75': float(sub['carrier_ml'].quantile(0.75)),
        'total_iv_med': float(sub['recorded_iv_0_24h'].median()),
        'resus_med': float(sub['resuscitation_bolus_0_24h'].median()),
        'cryst_cont_med': float(sub['continuous_crystalloid_0_24h'].median()),
        'share_med_pct': float(sub['med_share_0_24h'].median() * 100.0),
        'share_q25_pct': float(sub['med_share_0_24h'].quantile(0.25) * 100.0),
        'share_q75_pct': float(sub['med_share_0_24h'].quantile(0.75) * 100.0),
        'pooled_carrier_pct': float(tot_car / tot_iv * 100.0),
        'pooled_cryst_cont_pct': float(sub['continuous_crystalloid_0_24h'].sum() / tot_iv * 100.0),
        'pooled_resus_pct': float(sub['resuscitation_bolus_0_24h'].sum() / tot_iv * 100.0),
        'pooled_blood_colloid_pct': float((sub['blood_0_24h'].sum() + sub['colloid_0_24h'].sum()) / tot_iv * 100.0),
        'pooled_other_pct': float(max(0.0, 100.0 - (tot_car + sub['continuous_crystalloid_0_24h'].sum() + sub['resuscitation_bolus_0_24h'].sum() + sub['blood_0_24h'].sum() + sub['colloid_0_24h'].sum()) / tot_iv * 100.0)),
        'carrier_abx_pct': float(sub['antibiotic_infusion_0_24h'].sum() / tot_car * 100.0),
        'carrier_vaso_pct': float(sub['vasopressor_carrier_0_24h'].sum() / tot_car * 100.0),
        'carrier_other_nonabx_pct': float(max(0.0, 100.0 - (sub['antibiotic_infusion_0_24h'].sum() + sub['vasopressor_carrier_0_24h'].sum()) / tot_car * 100.0)),
    })
# Also 24–72 h daily rate in complete_72h cohort
m72 = m[(m['complete_72h'] == True) & (m['recorded_iv_24_72h'].fillna(0) > 0)].copy()
tot_iv72 = m72['recorded_iv_24_72h'].sum()
tot_car72 = m72['med_total_24_72h'].sum()
comp_rows.append({
    'stratum': 'All Adult ICU (24–72 h, /24 h rate)', 'n': int(len(m72)),
    'pos_carrier_pct': float((m72['med_total_24_72h'] > 0).mean() * 100.0),
    'carrier_med': float(m72['med_total_24_72h'].median() / 2.0),
    'carrier_q25': float(m72['med_total_24_72h'].quantile(0.25) / 2.0),
    'carrier_q75': float(m72['med_total_24_72h'].quantile(0.75) / 2.0),
    'total_iv_med': float(m72['recorded_iv_24_72h'].median() / 2.0),
    'resus_med': float(m72['resuscitation_bolus_24_72h'].median() / 2.0),
    'cryst_cont_med': float(m72['continuous_crystalloid_24_72h'].median() / 2.0),
    'share_med_pct': float(m72['med_share_24_72h'].median() * 100.0),
    'share_q25_pct': float(m72['med_share_24_72h'].quantile(0.25) * 100.0),
    'share_q75_pct': float(m72['med_share_24_72h'].quantile(0.75) * 100.0),
    'pooled_carrier_pct': float(tot_car72 / tot_iv72 * 100.0),
    'pooled_cryst_cont_pct': float(m72['continuous_crystalloid_24_72h'].sum() / tot_iv72 * 100.0),
    'pooled_resus_pct': float(m72['resuscitation_bolus_24_72h'].sum() / tot_iv72 * 100.0),
    'pooled_blood_colloid_pct': np.nan, 'pooled_other_pct': np.nan,
    'carrier_abx_pct': float(m72['antibiotic_infusion_24_72h'].sum() / tot_car72 * 100.0),
    'carrier_vaso_pct': float(m72['vasopressor_carrier_24_72h'].sum() / tot_car72 * 100.0),
    'carrier_other_nonabx_pct': float(max(0.0, 100.0 - (m72['antibiotic_infusion_24_72h'].sum() + m72['vasopressor_carrier_24_72h'].sum()) / tot_car72 * 100.0)),
})
pd.DataFrame(comp_rows).to_csv(OUT / 'fluid_composition_all_icu.csv', index=False)

# ===========================================================================
# 4. SEVEN CLINICAL OUTCOMES IN MIMIC-IV ALL-ICU
# ===========================================================================
print("Fitting 7 clinical outcome models in MIMIC-IV...")
outcomes = [
    ('hosp_death', 'Hospital mortality (post-24 h)'),
    ('icu_death', 'ICU mortality (post-24 h)'),
    ('death_28d', '28-day mortality (post-24 h)'),
    ('aki_inc', 'Incident KDIGO-AKI (24 h to Day 7)'),
    ('aki_serum', 'Incident serum-creatinine AKI (24 h to Day 7)'),
    ('rrt_7d_int', 'Incident RRT within 7 days (non-ESRD)'),
    ('make_7d', 'MAKE-7d (Death or Incident AKI/RRT)'),
    ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 days (survivors)'),
]
mo_rows = []
for ycol, lbl in outcomes:
    r, _ = fit_cluster_logit(m, ycol, ['carrier_500'] + BASE_COVS, 'subject_id', 'carrier_500')
    r['outcome'] = ycol
    r['label'] = lbl
    mo_rows.append(r)
pd.DataFrame(mo_rows).to_csv(OUT / 'mimic_multi_outcomes.csv', index=False)

# ===========================================================================
# 5. CATEGORICAL DOSE BANDS FOR 4 KEY OUTCOMES
# ===========================================================================
print("Fitting categorical dose-band models...")
for b in ['250–499 mL', '500–999 mL', '≥1,000 mL']:
    m[f'b_{b}'] = (m['band'] == b).astype(float)
b_cols = ['b_250–499 mL', 'b_500–999 mL', 'b_≥1,000 mL']
db_rows = []
for ycol, olbl in [
    ('hosp_death', 'Hospital mortality'),
    ('aki_inc', 'Incident KDIGO-AKI'),
    ('make_7d', 'MAKE-7d'),
    ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 d'),
]:
    _, res = fit_cluster_logit(m, ycol, b_cols + BASE_COVS, 'subject_id', b_cols[0])
    for b in ['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL']:
        sub = m[(m['band'] == b) & (m[ycol].notna())]
        if b == '<250 mL':
            or_v, lo, hi, p = 1.0, 1.0, 1.0, np.nan
        else:
            col = f'b_{b}'
            est, se = res.params[col], res.bse[col]
            or_v, lo, hi, p = float(np.exp(est)), float(np.exp(est - 1.96 * se)), float(np.exp(est + 1.96 * se)), float(res.pvalues[col])
        db_rows.append({
            'outcome': ycol, 'outcome_label': olbl, 'band': b,
            'n': int(len(sub)), 'events': int(sub[ycol].sum()), 'rate_pct': float(sub[ycol].mean() * 100.0),
            'OR': or_v, 'lo': lo, 'hi': hi, 'p': p,
        })
pd.DataFrame(db_rows).to_csv(OUT / 'dose_bands_all_icu.csv', index=False)

# ===========================================================================
# 6. 15-SPECIFICATION SENSITIVITY BATTERY (HOSPITAL MORTALITY & INCIDENT AKI)
# ===========================================================================
print("Running 15-specification sensitivity battery for Mortality and AKI...")
m['carrier_w99'] = np.minimum(m['carrier_ml'], m['carrier_ml'].quantile(0.99)) / 500.0
m_first = m.sort_values('intime_dt').drop_duplicates('subject_id', keep='first').copy()
m_pos = m[m['carrier_ml'] > 0].copy()
m_era = m[m['era_2008_2019'] == True].copy()
m_wt = m[m['carrier_kg_5'].notna()].copy()

sens_rows = []
for ycol, olbl in [('hosp_death', 'Hospital mortality'), ('aki_inc', 'Incident KDIGO-AKI')]:
    specs = [
        ('unadjusted', 'Unadjusted', m, ['carrier_500'], 'carrier_500'),
        ('primary', 'Main model (full adjustment)', m, ['carrier_500'] + BASE_COVS, 'carrier_500'),
        ('aqueous_only', 'Aqueous carrier only (excl. propofol)', m, ['aqueous_500'] + BASE_COVS, 'aqueous_500'),
        ('weight_indexed', 'Weight-indexed carrier (per +5 mL/kg)', m_wt, ['carrier_kg_5'] + BASE_COVS, 'carrier_kg_5'),
        ('total_iv_adj', 'Adjusted for total visible IV fluid', m, ['carrier_500', 'total_iv_L'] + [c for c in BASE_COVS if c not in ('cryst_cont_L', 'resus_bolus_L', 'blood_L', 'colloid_L')], 'carrier_500'),
        ('balance_adj', 'Adjusted for 24-h IV fluid balance', m, ['carrier_500', 'balance_iv_L'] + BASE_COVS, 'carrier_500'),
        ('carrier_share', 'Carrier share (per +10% of total IV)', m, ['carrier_share_10pct', 'total_iv_L'] + [c for c in BASE_COVS if c not in ('cryst_cont_L', 'resus_bolus_L', 'blood_L', 'colloid_L')], 'carrier_share_10pct'),
        ('era_2008_2019', '2008–2019 complete-IV era only', m_era, ['carrier_500'] + [c for c in BASE_COVS if c != 'era_2020'], 'carrier_500'),
        ('winsor_p99', 'Carrier winsorized at 99th percentile', m, ['carrier_w99'] + BASE_COVS, 'carrier_w99'),
        ('positive_only', 'Positive carrier volume only (>0 mL)', m_pos, ['carrier_500'] + BASE_COVS, 'carrier_500'),
        ('first_patient', 'First ICU stay per unique patient', m_first, ['carrier_500'] + BASE_COVS, 'carrier_500'),
        ('drug_intensity', 'Plus concurrent medication & vasopressor count', m, ['carrier_500', 'n_med_drugs', 'n_vaso_drugs'] + BASE_COVS, 'carrier_500'),
    ]
    for skey, slbl, df_use, xcols, tcol in specs:
        r, _ = fit_cluster_logit(df_use, ycol, xcols, 'subject_id', tcol)
        r.update({'outcome': ycol, 'outcome_label': olbl, 'model': skey, 'label': slbl})
        sens_rows.append(r)

    # Joint 3-class decomposition: vasopressor carriers, other non-antibiotic drips, antibiotic infusions
    _, res_dc = fit_cluster_logit(m, ycol, ['vaso_car_500', 'other_nonabx_500', 'abx_500'] + BASE_COVS, 'subject_id', 'vaso_car_500')
    sub_dc = m[m[ycol].notna()]
    for skey, slbl, tcol in [
        ('decomp_vaso', 'Joint decomp: vasopressor carriers', 'vaso_car_500'),
        ('decomp_other_nonabx', 'Joint decomp: other non-antibiotic drips', 'other_nonabx_500'),
        ('decomp_abx', 'Joint decomp: antibiotic infusions', 'abx_500'),
    ]:
        b, se = res_dc.params[tcol], res_dc.bse[tcol]
        or_v, lo, hi, p = float(np.exp(b)), float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se)), float(res_dc.pvalues[tcol])
        sens_rows.append({
            'outcome': ycol, 'outcome_label': olbl, 'model': skey, 'label': slbl,
            'n': int(len(sub_dc)), 'events': int(sub_dc[ycol].sum()), 'rate_pct': float(sub_dc[ycol].mean() * 100.0),
            'n_clusters': int(sub_dc['subject_id'].nunique()),
            'OR': or_v, 'lo': lo, 'hi': hi, 'p': p,
            'e_value_or': evalue_or(or_v), 'e_value_lo': evalue_or(lo),
        })
pd.DataFrame(sens_rows).to_csv(OUT / 'sensitivity_all_icu.csv', index=False)

# ===========================================================================
# 7. OVERLAP-WEIGHTED PROPENSITY SCORE ANALYSIS (MIMIC-IV: ≥1,000 vs <1,000 mL)
# ===========================================================================
print("Running overlap-weighted propensity score models (MIMIC-IV)...")
m['high_1000'] = (m['carrier_ml'] >= 1000.0).astype(int)
ps = predict_ps(m, 'high_1000', BASE_COVS)
m['ow_w'] = np.where(m['high_1000'] == 1, 1.0 - ps, ps)

smd_rows = []
for c in BASE_COVS:
    v1 = m.loc[m['high_1000'] == 1, c].values
    v0 = m.loc[m['high_1000'] == 0, c].values
    sd_pool = np.sqrt(0.5 * (np.var(v1) + np.var(v0)))
    smd_pre = abs(v1.mean() - v0.mean()) / sd_pool if sd_pool > 1e-12 else 0.0
    w1 = m.loc[m['high_1000'] == 1, 'ow_w'].values
    w0 = m.loc[m['high_1000'] == 0, 'ow_w'].values
    m1_w = np.sum(w1 * v1) / np.sum(w1)
    m0_w = np.sum(w0 * v0) / np.sum(w0)
    smd_post = abs(m1_w - m0_w) / sd_pool if sd_pool > 1e-12 else 0.0
    smd_rows.append({'covariate': c, 'smd_unweighted': float(smd_pre), 'smd_overlap': float(smd_post)})
smd_df = pd.DataFrame(smd_rows)
smd_df.to_csv(OUT / 'overlap_smd_all_icu.csv', index=False)

ow_rows = []
for ycol, olbl in [
    ('hosp_death', 'Hospital mortality'),
    ('aki_inc', 'Incident KDIGO-AKI'),
    ('make_7d', 'MAKE-7d'),
    ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 d'),
]:
    sub = m[m[ycol].notna()].copy().reset_index(drop=True)
    # Re-fit PS on exact outcome risk set for exact balance
    p_hat = predict_ps(sub, 'high_1000', BASE_COVS)
    w = np.where(sub['high_1000'] == 1, 1.0 - p_hat, p_hat)
    r, _ = fit_cluster_logit(sub, ycol, ['high_1000'], 'subject_id', 'high_1000', weights=w)
    r_hi = float(np.sum(w[sub['high_1000'] == 1] * sub.loc[sub['high_1000'] == 1, ycol].values) / np.sum(w[sub['high_1000'] == 1]))
    r_lo = float(np.sum(w[sub['high_1000'] == 0] * sub.loc[sub['high_1000'] == 0, ycol].values) / np.sum(w[sub['high_1000'] == 0]))
    r.update({
        'database': 'MIMIC-IV', 'outcome': ycol, 'outcome_label': olbl,
        'n_high': int((sub['high_1000'] == 1).sum()), 'n_low': int((sub['high_1000'] == 0).sum()),
        'ow_risk_low_pct': r_lo * 100.0, 'ow_risk_high_pct': r_hi * 100.0, 'ow_rd_pct': (r_hi - r_lo) * 100.0,
        'max_smd_pre': float(smd_df['smd_unweighted'].max()), 'max_smd_post': float(smd_df['smd_overlap'].max()),
    })
    ow_rows.append(r)

# ===========================================================================
# 8. RESTRICTED CUBIC SPLINES (4 KEY OUTCOMES)
# ===========================================================================
print("Fitting restricted cubic splines...")
pos_v = m.loc[m['carrier_ml'] > 0, 'carrier_ml']
k1, k2, k3 = float(pos_v.quantile(0.10)), float(pos_v.quantile(0.50)), float(pos_v.quantile(0.90))
x1_all, x2_all = rcs3_basis(m['carrier_ml'].values, k1, k2, k3)
m['rcs1'], m['rcs2'] = x1_all / 500.0, x2_all / 500.0

grid = np.linspace(0.0, float(pos_v.quantile(0.975)), 60)
gx1, gx2 = rcs3_basis(grid, k1, k2, k3)
rx1, rx2 = rcs3_basis(np.array([500.0]), k1, k2, k3)
dx1 = (gx1 - rx1[0]) / 500.0
dx2 = (gx2 - rx2[0]) / 500.0

spl_t_rows, spl_c_rows = [], []
for ycol, olbl in [
    ('hosp_death', 'Hospital mortality'),
    ('aki_inc', 'Incident KDIGO-AKI'),
    ('make_7d', 'MAKE-7d'),
    ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 d'),
]:
    _, res = fit_cluster_logit(m, ycol, ['rcs1', 'rcs2'] + BASE_COVS, 'subject_id', 'rcs1')
    b_vec = np.array([res.params['rcs1'], res.params['rcs2']])
    cov = res.cov_params().loc[['rcs1', 'rcs2'], ['rcs1', 'rcs2']].values
    wald_all = float(b_vec @ np.linalg.inv(cov) @ b_vec)
    p_all = float(chi2.sf(wald_all, 2))
    p_nl = float(res.pvalues['rcs2'])
    spl_t_rows.append({'outcome': ycol, 'outcome_label': olbl, 'k1': k1, 'k2': k2, 'k3': k3, 'p_overall': p_all, 'p_nonlin': p_nl})
    for i, d_ml in enumerate(grid):
        diff = np.array([dx1[i], dx2[i]])
        lp = float(diff @ b_vec)
        se = float(np.sqrt(max(diff @ cov @ diff, 0.0)))
        spl_c_rows.append({
            'outcome': ycol, 'outcome_label': olbl, 'dose_ml': float(d_ml),
            'OR': float(np.exp(lp)), 'lo': float(np.exp(lp - 1.96 * se)), 'hi': float(np.exp(lp + 1.96 * se)),
        })
pd.DataFrame(spl_t_rows).to_csv(OUT / 'splines_all_icu_tests.csv', index=False)
pd.DataFrame(spl_c_rows).to_csv(OUT / 'splines_all_icu_curves.csv', index=False)

# ===========================================================================
# 9. PAIRED 0-24h -> 24-72h DYNAMIC TRAJECTORIES (n = 23,417)
# ===========================================================================
print("Running paired 0-24h -> 24-72h trajectory models...")
m72['w1_hi'] = (m72['med_total_0_24h'] >= 500.0).astype(int)
m72['w2_hi'] = ((m72['med_total_24_72h'] / 2.0) >= 500.0).astype(int)
m72['traj'] = np.select(
    [(m72['w1_hi'] == 0) & (m72['w2_hi'] == 0),
     (m72['w1_hi'] == 1) & (m72['w2_hi'] == 0),
     (m72['w1_hi'] == 0) & (m72['w2_hi'] == 1),
     (m72['w1_hi'] == 1) & (m72['w2_hi'] == 1)],
    ['Persistently low', 'De-escalating', 'Escalating', 'Persistently high'],
    default=''
)
for tr in ['De-escalating', 'Escalating', 'Persistently high']:
    m72[f'tr_{tr}'] = (m72['traj'] == tr).astype(float)
tr_cols = ['tr_De-escalating', 'tr_Escalating', 'tr_Persistently high']
tr_rows = []
for ycol, olbl in [('hosp_death', 'Post-72 h hospital mortality'), ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 d (survivors)')]:
    _, res = fit_cluster_logit(m72, ycol, tr_cols + BASE_COVS, 'subject_id', tr_cols[0])
    for tr in ['Persistently low', 'De-escalating', 'Escalating', 'Persistently high']:
        sub = m72[(m72['traj'] == tr) & (m72[ycol].notna())]
        if tr == 'Persistently low':
            or_v, lo, hi, p = 1.0, 1.0, 1.0, np.nan
        else:
            col = f'tr_{tr}'
            b, se = res.params[col], res.bse[col]
            or_v, lo, hi, p = float(np.exp(b)), float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se)), float(res.pvalues[col])
        tr_rows.append({
            'outcome': ycol, 'outcome_label': olbl, 'trajectory': tr,
            'n': int(len(sub)), 'events': int(sub[ycol].sum()), 'rate_pct': float(sub[ycol].mean() * 100.0),
            'OR': or_v, 'lo': lo, 'hi': hi, 'p': p,
        })
pd.DataFrame(tr_rows).to_csv(OUT / 'trajectories_72h_all_icu.csv', index=False)

# ===========================================================================
# 10. 8-AXIS SUBGROUP INTERACTIONS (MORTALITY & INCIDENT AKI)
# ===========================================================================
print("Running 8-axis subgroup interaction models...")
m['age_ge65'] = (m['age_at_intime'] >= 65.0).astype(int)
m['creat_ge15'] = (pd.to_numeric(m['creat_base_adj'], errors='coerce') >= 1.5).astype(int)

sg_defs = [
    ('Sepsis status', 'sepsis', [(0, 'Non-sepsis'), (1, 'Sepsis')]),
    ('ICU subspecialty', 'unit_grp', [('Medical / Mixed ICU', 'Medical / Mixed ICU'), ('Surgical / Trauma ICU', 'Surgical / Trauma ICU'), ('Cardiac / CVICU', 'Cardiac / CVICU'), ('Neuro ICU', 'Neuro ICU')]),
    ('Age', 'age_ge65', [(0, '<65 years'), (1, '≥65 years')]),
    ('Sex', 'male_i', [(0, 'Female'), (1, 'Male')]),
    ('Vasopressor (0–24 h)', 'vaso_any_24h', [(0, 'No vasopressor'), (1, 'Vasopressor infusion')]),
    ('Invasive ventilation', 'invasive_vent_24h', [(0, 'No invasive ventilation'), (1, 'Invasive ventilation')]),
    ('Baseline creatinine', 'creat_ge15', [(0, '<1.5 mg/dL'), (1, '≥1.5 mg/dL')]),
    ('Shock diagnosis', 'shock', [(0, 'No shock'), (1, 'Shock')]),
]
sg_rows = []
for ycol, olbl in [('hosp_death', 'Hospital mortality'), ('aki_inc', 'Incident KDIGO-AKI')]:
    for axis, col, levels in sg_defs:
        # Interaction P value (binary axes via single interaction term; 4-level ICU via Wald test)
        if len(levels) == 2:
            df_i = m[m[ycol].notna()].copy()
            df_i['ix_flag'] = (df_i[col] == levels[1][0]).astype(float)
            df_i['ix_term'] = df_i['carrier_500'] * df_i['ix_flag']
            extra = ['ix_term'] + ([] if col in BASE_COVS else ['ix_flag'])
            _, res_i = fit_cluster_logit(df_i, ycol, ['carrier_500'] + extra + BASE_COVS, 'subject_id', 'ix_term')
            p_int = float(res_i.pvalues['ix_term'])
        else:
            df_i = m[m[ycol].notna() & m['unit_grp'].isin([lv[0] for lv in levels])].copy()
            ix_cols = []
            for lv, _ in levels[1:]:
                cn = f'ix_{lv[:4]}'
                df_i[cn] = df_i['carrier_500'] * (df_i['unit_grp'] == lv).astype(float)
                ix_cols.append(cn)
            _, res_i = fit_cluster_logit(df_i, ycol, ['carrier_500'] + ix_cols + BASE_COVS, 'subject_id', ix_cols[0])
            b_ix = np.array([res_i.params[c] for c in ix_cols])
            c_ix = res_i.cov_params().loc[ix_cols, ix_cols].values
            p_int = float(chi2.sf(float(b_ix @ np.linalg.inv(c_ix) @ b_ix), len(ix_cols)))

        for lv_val, lv_lbl in levels:
            sub = m[(m[col] == lv_val) & (m[ycol].notna())].copy()
            covs_use = [c for c in BASE_COVS if c != col and not (col == 'unit_grp' and c.startswith('u_'))]
            r, _ = fit_cluster_logit(sub, ycol, ['carrier_500'] + covs_use, 'subject_id', 'carrier_500')
            r.update({'outcome': ycol, 'outcome_label': olbl, 'axis': axis, 'subgroup': lv_lbl, 'p_interaction': p_int})
            sg_rows.append(r)
pd.DataFrame(sg_rows).to_csv(OUT / 'subgroups_all_icu.csv', index=False)

# ===========================================================================
# 11. eICU-CRD MULTICENTRE EXTERNAL REPLICATION & CHARTING AUDIT
# ===========================================================================
print("Running eICU-CRD multicentre external validation models...")
eicu_audit = {
    'total_ge48h_stays': int(len(ef)),
    'total_hospitals': int(ef['hospitalid'].nunique()),
    'positive_io_stays': int(ef['positive_io'].sum()),
    'positive_io_pct': float(ef['positive_io'].mean() * 100.0),
    'generic_medication_stays': int(ef['generic_medication'].sum()),
    'generic_ivpb_stays': int(ef['generic_ivpb'].sum()),
    'named_antibiotic_stays': int(ef['named_antibiotic'].sum()),
    'quantified_48h_cohort_n': int(len(eicu)),
    'quantified_48h_hospitals': int(eicu['hospitalid'].nunique()),
    'quantified_48h_hosp_deaths': int(eicu['hosp_death'].sum()),
    'quantified_48h_hosp_death_pct': float(eicu['hosp_death'].mean() * 100.0),
    'quantified_48h_icu_deaths': int(eicu['icu_death'].sum()),
    'quantified_48h_icu_death_pct': float(eicu['icu_death'].mean() * 100.0),
    'quantified_48h_prolonged_icu_n': int(eicu['prolonged_icu_7d'].sum()),
    'quantified_48h_prolonged_icu_pct': float(eicu['prolonged_icu_7d'].mean() * 100.0),
    'all_value_med_iqr': fmt_med_iqr(eicu['all_value'], 0),
    'strict_value_med_iqr': fmt_med_iqr(eicu['strict_value'], 0),
}
(OUT / 'eicu_audit_summary.json').write_text(json.dumps(eicu_audit, indent=2))

e_rows = []
for skey, slbl, ycol, dcol, covs in [
    ('hosp_unadj', 'Hospital mortality — unadjusted (48 h, per 500 mL)', 'hosp_death', 'dose_retro', []),
    ('hosp_adj_retro', 'Hospital mortality — adjusted (48 h, per 500 mL)', 'hosp_death', 'dose_retro', EICU_COVS),
    ('hosp_adj_entered48', 'Hospital mortality — entered by 48 h clock', 'hosp_death', 'dose_entered48', EICU_COVS),
    ('hosp_adj_strict48', 'Hospital mortality — strict pre-landmark clock', 'hosp_death', 'dose_strict48', EICU_COVS),
    ('icu_adj_retro', 'ICU mortality — adjusted (48 h, per 500 mL)', 'icu_death', 'dose_retro', EICU_COVS),
    ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 days (survivors, per 500 mL)', 'prolonged_icu_7d', 'dose_retro', EICU_COVS),
]:
    r, _ = fit_cluster_logit(eicu, ycol, [dcol] + covs, 'hospitalid', dcol)
    r.update({'model': skey, 'label': slbl, 'outcome': ycol})
    e_rows.append(r)

# eICU overlap weighting (≥1,000 vs <1,000 mL over 48 h)
eicu['high_1000'] = (eicu['all_value'] >= 1000.0).astype(int)
for ycol, olbl in [('hosp_death', 'Hospital mortality'), ('prolonged_icu_7d', 'Prolonged ICU stay ≥7 d')]:
    sub = eicu[eicu[ycol].notna()].copy().reset_index(drop=True)
    p_hat = predict_ps(sub, 'high_1000', EICU_COVS)
    w = np.where(sub['high_1000'] == 1, 1.0 - p_hat, p_hat)
    r, _ = fit_cluster_logit(sub, ycol, ['high_1000'], 'hospitalid', 'high_1000', weights=w)
    r_hi = float(np.sum(w[sub['high_1000'] == 1] * sub.loc[sub['high_1000'] == 1, ycol].values) / np.sum(w[sub['high_1000'] == 1]))
    r_lo = float(np.sum(w[sub['high_1000'] == 0] * sub.loc[sub['high_1000'] == 0, ycol].values) / np.sum(w[sub['high_1000'] == 0]))
    r.update({
        'database': 'eICU-CRD', 'outcome': ycol, 'outcome_label': olbl,
        'n_high': int((sub['high_1000'] == 1).sum()), 'n_low': int((sub['high_1000'] == 0).sum()),
        'ow_risk_low_pct': r_lo * 100.0, 'ow_risk_high_pct': r_hi * 100.0, 'ow_rd_pct': (r_hi - r_lo) * 100.0,
        'max_smd_pre': np.nan, 'max_smd_post': 0.0,
    })
    ow_rows.append(r)

# eICU dose bands
eicu['eband'] = pd.cut(eicu['all_value'], bins=[-1, 249.999, 499.999, 999.999, 1e9],
                       labels=['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL'])
for b in ['250–499 mL', '500–999 mL', '≥1,000 mL']:
    eicu[f'eb_{b}'] = (eicu['eband'] == b).astype(float)
_, res_eb = fit_cluster_logit(eicu, 'hosp_death', ['eb_250–499 mL', 'eb_500–999 mL', 'eb_≥1,000 mL'] + EICU_COVS, 'hospitalid', 'eb_250–499 mL')
for b in ['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL']:
    sub = eicu[eicu['eband'] == b]
    if b == '<250 mL':
        or_v, lo, hi, p = 1.0, 1.0, 1.0, np.nan
    else:
        col = f'eb_{b}'
        est, se = res_eb.params[col], res_eb.bse[col]
        or_v, lo, hi, p = float(np.exp(est)), float(np.exp(est - 1.96 * se)), float(np.exp(est + 1.96 * se)), float(res_eb.pvalues[col])
    e_rows.append({
        'model': f'band_{b}', 'label': f'Dose band {b}', 'outcome': 'hosp_death',
        'n': int(len(sub)), 'events': int(sub['hosp_death'].sum()), 'rate_pct': float(sub['hosp_death'].mean() * 100.0),
        'n_clusters': int(sub['hospitalid'].nunique()),
        'OR': or_v, 'lo': lo, 'hi': hi, 'p': p, 'e_value_or': evalue_or(or_v), 'e_value_lo': evalue_or(lo),
    })

pd.DataFrame(e_rows).to_csv(OUT / 'eicu_external_results.csv', index=False)
pd.DataFrame(ow_rows).to_csv(OUT / 'overlap_weighting_all_icu.csv', index=False)

print("\n=== KEY v6 ALL-ICU RESULTS SUMMARY ===")
print("\n-- MIMIC-IV Multi-Outcomes (per 500 mL) --")
print(pd.DataFrame(mo_rows)[['label', 'n', 'events', 'rate_pct', 'OR', 'lo', 'hi', 'e_value_or']].to_string(index=False))
print("\n-- Overlap Weighting (MIMIC-IV & eICU-CRD, >=1,000 vs <1,000 mL) --")
print(pd.DataFrame(ow_rows)[['database', 'outcome_label', 'n', 'OR', 'lo', 'hi', 'ow_rd_pct', 'e_value_or']].to_string(index=False))
print("\n-- eICU-CRD Multicentre External Replication --")
print(pd.DataFrame(e_rows)[['label', 'n', 'events', 'rate_pct', 'OR', 'lo', 'hi']].to_string(index=False))
print("\n-- MIMIC-IV Sensitivity Highlights (Mortality & AKI) --")
sdf = pd.DataFrame(sens_rows)
print(sdf[sdf['model'].isin(['primary', 'aqueous_only', 'total_iv_adj', 'balance_adj', 'era_2008_2019', 'drug_intensity', 'decomp_vaso', 'decomp_other_nonabx', 'decomp_abx'])][['outcome', 'label', 'OR', 'lo', 'hi', 'e_value_or']].to_string(index=False))
