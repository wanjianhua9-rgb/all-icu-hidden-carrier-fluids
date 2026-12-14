"""Generate v7 Critical Care submission figures: Times New Roman (Liberation Serif), larger fonts,
Critical Care / BMC clinical palette, exported in 300-dpi LZW TIFF (<10 MB), PDF, SVG, and 300-dpi PNG."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.lines import Line2D
from PIL import Image

import os
REPO = Path(__file__).resolve().parent.parent
ANA  = Path(os.environ.get('TABLES_DIR', REPO / 'results' / 'tables'))
FIG  = Path(os.environ.get('FIGURES_DIR', REPO / 'results' / 'figures'))
FIG.mkdir(parents=True, exist_ok=True)

# Times New Roman (Liberation Serif is metric-identical to Times New Roman on Linux) + larger fonts
plt.rcParams.update({
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'Liberation Serif', 'Nimbus Roman', 'DejaVu Serif'],
    'mathtext.fontset': 'stix',
    'font.size': 11.0,
    'axes.titlesize': 12.6,
    'axes.titleweight': 'bold',
    'axes.labelsize': 11.5,
    'axes.labelweight': 'bold',
    'axes.edgecolor': '#2C3E50',
    'axes.linewidth': 1.0,
    'xtick.labelsize': 10.4,
    'ytick.labelsize': 10.4,
    'legend.fontsize': 10.0,
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'svg.fonttype': 'none',
    'pdf.fonttype': 42,
})

# Critical Care / BMC Springer Nature Clinical Palette
CC_BLUE    = '#00468B'   # Authoritative clinical navy-blue
CC_SKY     = '#428BCA'   # Secondary clinical blue
CC_TEAL    = '#00798C'   # Clinical teal (renal / antibiotics)
CC_RED     = '#C8102E'   # Critical Care crimson (vasopressors / high-risk / eICU)
CC_GOLD    = '#B87300'   # Warm clinical ochre (resuscitation / MAKE-7d)
CC_PLUM    = '#6A3D9A'   # Clinical plum (prolonged ICU stay)
CC_SLATE   = '#425563'   # Neutral charcoal-slate
CC_GRAY    = '#D0D7DE'   # Subtle neutral gray
CC_BG_BLUE = '#EDF4FA'   # Soft clinical blue tint
CC_BG_RED  = '#FDF2F4'   # Soft crimson tint
CC_BG_GRAY = '#F4F6F8'   # Soft neutral band

# Load verified analysis outputs
fc   = pd.read_csv(ANA / 'fluid_composition_all_icu.csv')
mo   = pd.read_csv(ANA / 'mimic_multi_outcomes.csv')
db   = pd.read_csv(ANA / 'dose_bands_all_icu.csv')
sens = pd.read_csv(ANA / 'sensitivity_all_icu.csv')
ow   = pd.read_csv(ANA / 'overlap_weighting_all_icu.csv')
smd  = pd.read_csv(ANA / 'overlap_smd_all_icu.csv')
spc  = pd.read_csv(ANA / 'splines_all_icu_curves.csv')
spt  = pd.read_csv(ANA / 'splines_all_icu_tests.csv')
trj  = pd.read_csv(ANA / 'trajectories_72h_all_icu.csv')
sg   = pd.read_csv(ANA / 'subgroups_all_icu.csv')
eicu = pd.read_csv(ANA / 'eicu_external_results.csv')

def save_cc_formats(fig, stem, save_tiff=True):
    png_path = FIG / f'{stem}.png'
    for ext in ('pdf', 'svg', 'png'):
        fig.savefig(FIG / f'{stem}.{ext}', bbox_inches='tight', facecolor='white', dpi=300)
    plt.close(fig)
    if save_tiff:
        tif_path = FIG / f'{stem}.tiff'
        with Image.open(png_path) as im:
            im.convert('RGB').save(tif_path, format='TIFF', compression='tiff_lzw', dpi=(300, 300))
        sz_mb = tif_path.stat().st_size / (1024 * 1024)
        print(f"Saved {stem}.{{pdf,svg,png,tiff}} (TIFF: {sz_mb:.2f} MB)")
    else:
        print(f"Saved {stem}.{{pdf,svg,png}}")

# ===========================================================================
# FIGURE 1: Study Architecture, Hidden Fluid Burden, Dose Bands & Drug Classes
# ===========================================================================
fig = plt.figure(figsize=(18.0, 13.4))
gs = fig.add_gridspec(2, 2, width_ratios=[1.06, 1.04], height_ratios=[1.02, 1.04],
                      wspace=0.28, hspace=0.36)

# --- Panel A: Dual-Database Cohort Architecture ---
ax = fig.add_subplot(gs[0, 0])
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.axis('off')
ax.set_title('A. Dual-Database Study Architecture', loc='left', pad=8)

def draw_box(ax, x, y, w, h, title, body, fc_col, ec_col, title_col):
    box = patches.FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.10,rounding_size=0.16',
                                 facecolor=fc_col, edgecolor=ec_col, linewidth=1.35)
    ax.add_patch(box)
    ax.text(x + w/2, y + h*0.76, title, ha='center', va='center', fontsize=9.8, fontweight='bold', color=title_col)
    ax.text(x + w/2, y + h*0.32, body, ha='center', va='center', fontsize=8.8, color='#1A202C', linespacing=1.22)

draw_box(ax, 0.12, 7.85, 4.72, 1.65, 'MIMIC-IV v3.1 (10 Adult ICUs)',
         '94,458 stays → 85,242 first stays\n67,224 surviving ≥24 h landmark', CC_BG_BLUE, CC_BLUE, CC_BLUE)
draw_box(ax, 0.12, 5.15, 4.72, 1.85, 'Primary IV-Recorded Cohort (0–24 h)',
         'n = 58,510 stays (47,077 patients)\n54,000 (92.3%) positive carrier volume\nMedian 524 mL | 42.3% of visible IV', '#DCEAF7', CC_BLUE, CC_BLUE)
draw_box(ax, 0.12, 2.50, 2.26, 1.85, 'Incident AKI Set',
         'n = 39,676\nKDIGO 24 h–Day 7\n9,213 (23.2%)', '#E6F4F6', CC_TEAL, CC_TEAL)
draw_box(ax, 2.58, 2.50, 2.26, 1.85, 'Paired 72-h Set',
         'n = 23,077\n0–24 → 24–72 h\nTrajectory models', '#FEF6E4', CC_GOLD, '#8A5600')
draw_box(ax, 0.12, 0.15, 4.72, 1.55, 'Post-24 h Clinical Endpoints',
         'Hosp (11.0%) • ICU (7.1%) • 28-d (14.6%)\nRRT 7d (2.5%) • MAKE-7d (26.2%) • ≥7 d (12.6%)', CC_BG_GRAY, CC_SLATE, '#1A202C')

for (x0, y0, x1, y1) in [(2.48, 7.85, 2.48, 7.08), (1.25, 5.15, 1.25, 4.43), (3.71, 5.15, 3.71, 4.43),
                         (1.25, 2.50, 1.25, 1.78), (3.71, 2.50, 3.71, 1.78)]:
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='->', color=CC_SLATE, lw=1.3))

draw_box(ax, 5.16, 7.85, 4.72, 1.65, 'eICU-CRD v2.0 (205 US Hospitals)',
         '62,973 adult ICU stays surviving ≥48 h\nMulticentre EHR charting-coverage audit', CC_BG_RED, CC_RED, CC_RED)
draw_box(ax, 5.16, 5.15, 4.72, 1.85, 'EHR Charting-Coverage Audit',
         '35,919 (57.0%) with positive IV intake\n9,653 generic med • 5,769 IVPB\n3,098 named antibiotic labels', '#FADEE3', CC_RED, CC_RED)
draw_box(ax, 5.16, 2.50, 4.72, 1.85, 'Quantified External Replication (48 h)',
         'n = 10,948 stays across 67 US hospitals\nMedian 560 mL (strict clock 500 mL)\n100% matched labs + 24-h vitals', CC_BG_RED, CC_RED, CC_RED)
draw_box(ax, 5.16, 0.15, 4.72, 1.55, 'External Replication Endpoints',
         'Hospital mortality: 1,433 (13.1%)\nICU: 853 (7.8%) • ICU ≥7 d: 2,007 (19.9%)', CC_BG_GRAY, CC_SLATE, '#1A202C')

for (x0, y0, x1, y1) in [(7.52, 7.85, 7.52, 7.08), (7.52, 5.15, 7.52, 4.43), (7.52, 2.50, 7.52, 1.78)]:
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='->', color=CC_RED, lw=1.3))

# --- Panel B: Pooled IV Composition + Per-Stay Median Carrier Share ---
ax = fig.add_subplot(gs[0, 1])
order_b = [
    'All Adult ICU (24–72 h, /24 h rate)',
    'Neuro ICU',
    'Surgical / Trauma ICU',
    'Medical / Mixed ICU',
    'Cardiac / CVICU',
    'Non-Sepsis',
    'Sepsis',
    'All Adult ICU (0–24 h)',
]
fc_b = fc.set_index('stratum').loc[order_b].reset_index()
labels_b = [
    'All ICU 24–72 h\n(n = 23,077)',
    'Neuro ICU\n(n = 4,818)',
    'Surgical / Trauma\n(n = 14,597)',
    'Medical / Mixed\n(n = 21,769)',
    'Cardiac / CVICU\n(n = 17,133)',
    'Non-Sepsis\n(n = 47,984)',
    'Sepsis\n(n = 10,526)',
    'All ICU 0–24 h\n(n = 58,510)',
]
y = np.arange(len(fc_b))
c_car = fc_b['pooled_carrier_pct'].fillna(0).values
c_cry = fc_b['pooled_cryst_cont_pct'].fillna(0).values
c_res = fc_b['pooled_resus_pct'].fillna(0).values
c_oth = np.maximum(0.0, 100.0 - c_car - c_cry - c_res)

ax.barh(y, c_car, height=0.62, color=CC_BLUE, label='Medication-carrier fluid')
ax.barh(y, c_cry, left=c_car, height=0.62, color=CC_SKY, label='Continuous crystalloid')
ax.barh(y, c_res, left=c_car+c_cry, height=0.62, color=CC_GOLD, label='Resuscitation boluses')
ax.barh(y, c_oth, left=c_car+c_cry+c_res, height=0.62, color=CC_GRAY, label='Blood / colloid / other')

for i, row in fc_b.iterrows():
    ax.text(102.5, i, f"Median share: {row['share_med_pct']:.1f}%\n({row['carrier_med']:.0f} mL)",
            va='center', ha='left', fontsize=9.4, color='#1A202C', fontweight='bold' if i in (0, 4, 6, 7) else 'normal')

ax.set_yticks(y)
ax.set_yticklabels(labels_b, fontsize=9.8)
ax.set_xlim(0, 148)
ax.set_xticks([0, 25, 50, 75, 100])
ax.set_xlabel('Share of Pooled Recorded IV Fluid Volume (%)')
ax.set_title('B. Hidden Fluid Composition Across ICU Subspecialties', loc='left', pad=8)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.legend(loc='upper center', bbox_to_anchor=(0.42, -0.15), ncol=2, frameon=False, fontsize=9.8)

# --- Panel C: Dose-Band Gradients Across 4 Major Outcomes ---
ax = fig.add_subplot(gs[1, 0])
bands = ['<250 mL', '250–499 mL', '500–999 mL', '≥1,000 mL']
outs_c = [
    ('hosp_death', 'Hospital mortality', CC_BLUE, 'o'),
    ('aki_inc', 'Incident KDIGO-AKI', CC_TEAL, 's'),
    ('make_7d', 'MAKE-7d composite', CC_GOLD, '^'),
    ('prolonged_icu_7d', 'Prolonged ICU ≥7 d', CC_PLUM, 'D'),
]
x_pos = np.arange(len(bands))
offsets = [-0.24, -0.08, 0.08, 0.24]
for idx, (oc, olbl, col, mk) in enumerate(outs_c):
    sub = db[db['outcome'] == oc].set_index('band').loc[bands]
    ors = sub['OR'].values
    los = sub['lo'].values
    his = sub['hi'].values
    xp = x_pos + offsets[idx]
    ax.errorbar(xp, ors, yerr=[ors - los, his - ors], fmt=mk, color=col, markersize=7.2,
                capsize=3.5, elinewidth=1.6, label=olbl)
    ax.plot(xp, ors, color=col, lw=1.4, alpha=0.6)
    dy = 0.08 if idx != 1 else -0.17
    ax.text(xp[-1] + 0.04, ors[-1] + dy, f"{ors[-1]:.2f}",
            fontsize=9.8, color=col, fontweight='bold', ha='left')

ax.axhline(1.0, color=CC_SLATE, ls='--', lw=1.1)
ax.set_xticks(x_pos)
ax.set_xticklabels(bands, fontsize=10.4)
ax.set_xlim(-0.48, 3.68)
ax.set_ylim(0.80, 3.48)
ax.set_ylabel('Adjusted Odds Ratio (95% CI, vs. <250 mL)')
ax.set_xlabel('0–24 h Medication-Carrier Fluid Dose Band')
ax.set_title('C. Dose-Band Gradients Across Four Clinical Outcomes', loc='left', pad=8)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.grid(axis='y', color='#E2E8F0', lw=0.7)
ax.legend(loc='upper left', frameon=True, facecolor='white', edgecolor=CC_GRAY, fontsize=9.8)

# --- Panel D: Parent Drug-Class Decomposition ---
ax = fig.add_subplot(gs[1, 1])
y = np.arange(len(fc_b))
abx = fc_b['carrier_abx_pct'].values
vas = fc_b['carrier_vaso_pct'].values
oth = fc_b['carrier_other_nonabx_pct'].values

ax.barh(y, abx, height=0.62, color=CC_TEAL, label='Antibiotic infusions')
ax.barh(y, vas, left=abx, height=0.62, color=CC_RED, label='Vasopressor carriers')
ax.barh(y, oth, left=abx+vas, height=0.62, color='#8D99AE', label='Other non-antibiotic drips')

for i in range(len(fc_b)):
    if abx[i] >= 15:
        ax.text(abx[i]/2, i, f"{abx[i]:.0f}%", va='center', ha='center', color='white', fontsize=9.6, fontweight='bold')
    if vas[i] >= 12:
        ax.text(abx[i] + vas[i]/2, i, f"{vas[i]:.0f}%", va='center', ha='center', color='white', fontsize=9.6, fontweight='bold')
    if oth[i] >= 15:
        ax.text(abx[i] + vas[i] + oth[i]/2, i, f"{oth[i]:.0f}%", va='center', ha='center', color='#1A202C', fontsize=9.6, fontweight='bold')

ax.set_yticks(y)
ax.set_yticklabels(labels_b, fontsize=9.8)
ax.set_xlim(0, 102)
ax.set_xlabel('Share of Total Medication-Carrier Volume (%)')
ax.set_title('D. Carrier Fluid Composition by Parent Drug Class', loc='left', pad=8)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.legend(loc='upper center', bbox_to_anchor=(0.48, -0.15), ncol=3, frameon=False, fontsize=9.8)

save_cc_formats(fig, 'Figure_1_AllICU_Fluid_Burden')

# ===========================================================================
# FIGURE 2: Multi-Outcome, Drug-Class Decomposition & eICU-CRD Replication
# ===========================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(19.2, 11.4), gridspec_kw={'width_ratios': [1.22, 1.04], 'wspace': 0.56})

rows_a = [('HEADER', 'Primary Post-24 h Outcomes (per 500 mL)', None, None, None, None)]
for _, r in mo.iterrows():
    lbl = r['label'].replace(' (post-24 h)', '').replace(' (24 h to Day 7)', '').replace(' (non-ESRD)', '')
    if 'serum-creatinine' in lbl.lower():
        continue
    rows_a.append(('ITEM', lbl, r['OR'], r['lo'], r['hi'], CC_BLUE))

rows_a.append(('HEADER', 'Hospital Mortality — Sensitivity & 3-Class Decomposition', None, None, None, None))
m_sens_keys = ['aqueous_only', 'balance_adj', 'drug_intensity', 'decomp_vaso', 'decomp_other_nonabx', 'decomp_abx']
for k in m_sens_keys:
    r = sens[(sens['outcome'] == 'hosp_death') & (sens['model'] == k)].iloc[0]
    col = CC_RED if k == 'decomp_vaso' else (CC_TEAL if k == 'decomp_abx' else CC_SLATE)
    lbl = r['label'].replace('Joint decomp: ', '3-class model: ')
    rows_a.append(('ITEM', lbl, r['OR'], r['lo'], r['hi'], col))

rows_a.append(('HEADER', 'Incident KDIGO-AKI — Sensitivity & 3-Class Decomposition', None, None, None, None))
for k in m_sens_keys:
    r = sens[(sens['outcome'] == 'aki_inc') & (sens['model'] == k)].iloc[0]
    col = CC_RED if k == 'decomp_vaso' else (CC_GOLD if k == 'decomp_other_nonabx' else CC_TEAL)
    lbl = r['label'].replace('Joint decomp: ', '3-class model: ')
    rows_a.append(('ITEM', lbl, r['OR'], r['lo'], r['hi'], col))

y_a = np.arange(len(rows_a))[::-1]
for yp, (kind, lbl, orv, lo, hi, col) in zip(y_a, rows_a):
    if kind == 'HEADER':
        ax1.axhspan(yp - 0.43, yp + 0.43, color=CC_BG_BLUE, zorder=0)
        ax1.text(0.84, yp, lbl, va='center', ha='left', fontsize=10.3, fontweight='bold', color=CC_BLUE)
    else:
        ax1.errorbar(orv, yp, xerr=[[orv - lo], [hi - orv]], fmt='o', color=col,
                     markersize=6.8, capsize=3.2, elinewidth=1.6, zorder=3)
        ax1.text(1.56, yp, f"{orv:.2f} ({lo:.2f}–{hi:.2f})", va='center', ha='left', fontsize=9.8,
                 color=col if col in (CC_RED, CC_TEAL) else '#1A202C',
                 fontweight='bold' if '3-class' in lbl or 'Hospital mortality' in lbl or 'Incident KDIGO-AKI' in lbl else 'normal')

ax1.axvline(1.0, color=CC_SLATE, ls='--', lw=1.1)
ax1.set_yticks([yp for yp, r in zip(y_a, rows_a) if r[0] == 'ITEM'])
ax1.set_yticklabels([r[1] for r in rows_a if r[0] == 'ITEM'], fontsize=10.0)
ax1.set_xlim(0.82, 2.02)
ax1.set_xticks([0.85, 1.0, 1.2, 1.4, 1.6])
ax1.set_xlabel('Adjusted Odds Ratio (95% CI, per 500 mL carrier fluid)')
ax1.set_title('A. MIMIC-IV Multi-Outcome & Confounding Dissection (n = 58,510)', loc='left', pad=10)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
ax1.grid(axis='x', color='#E2E8F0', lw=0.7)

# --- Panel B: eICU-CRD Multicentre External Replication ---
rows_b = [('HEADER', 'Continuous Models (per 500 mL, 67 US Hospitals)', None, None, None, None)]
e_cont = ['hosp_unadj', 'hosp_adj_retro', 'hosp_adj_entered48', 'hosp_adj_strict48', 'icu_adj_retro', 'prolonged_icu_7d']
e_labels = {
    'hosp_unadj': 'Hospital mortality — unadjusted',
    'hosp_adj_retro': 'Hospital mortality — adjusted',
    'hosp_adj_entered48': 'Hospital mortality — entered ≤48 h clock',
    'hosp_adj_strict48': 'Hospital mortality — strict pre-landmark',
    'icu_adj_retro': 'ICU mortality — adjusted',
    'prolonged_icu_7d': 'Prolonged ICU ≥7 d (survivors)',
}
for k in e_cont:
    r = eicu[eicu['model'] == k].iloc[0]
    rows_b.append(('ITEM', e_labels[k], r['OR'], r['lo'], r['hi'], CC_RED if 'prolonged' not in k else CC_PLUM))

rows_b.append(('HEADER', 'Dose Bands vs. <250 mL (Hospital Mortality)', None, None, None, None))
for k, lbl in [('band_250–499 mL', '250–499 mL (n = 2,127)'),
               ('band_500–999 mL', '500–999 mL (n = 2,391)'),
               ('band_≥1,000 mL', '≥1,000 mL (n = 3,602)')]:
    r = eicu[eicu['model'] == k].iloc[0]
    rows_b.append(('ITEM', lbl, r['OR'], r['lo'], r['hi'], CC_RED))

rows_b.append(('HEADER', 'Overlap-Weighted (≥1,000 vs. <1,000 mL)', None, None, None, None))
for db_name, oc_name, lbl, col in [
    ('eICU-CRD', 'hosp_death', 'eICU-CRD: Hospital mortality (RD +2.2%)', CC_RED),
    ('eICU-CRD', 'prolonged_icu_7d', 'eICU-CRD: Prolonged ICU ≥7 d (RD +3.3%)', CC_PLUM),
    ('MIMIC-IV', 'hosp_death', 'MIMIC-IV: Hospital mortality (RD +3.1%)', CC_BLUE),
    ('MIMIC-IV', 'aki_inc', 'MIMIC-IV: Incident KDIGO-AKI (RD +5.5%)', CC_TEAL),
    ('MIMIC-IV', 'make_7d', 'MIMIC-IV: MAKE-7d (RD +6.6%)', CC_GOLD),
]:
    r = ow[(ow['database'] == db_name) & (ow['outcome'] == oc_name)].iloc[0]
    rows_b.append(('ITEM', lbl, r['OR'], r['lo'], r['hi'], col))

y_b = np.arange(len(rows_b))[::-1]
for yp, (kind, lbl, orv, lo, hi, col) in zip(y_b, rows_b):
    if kind == 'HEADER':
        ax2.axhspan(yp - 0.43, yp + 0.43, color=CC_BG_RED, zorder=0)
        ax2.text(0.86, yp, lbl, va='center', ha='left', fontsize=10.3, fontweight='bold', color=CC_RED)
    else:
        ax2.errorbar(orv, yp, xerr=[[orv - lo], [hi - orv]], fmt='s', color=col,
                     markersize=6.6, capsize=3.2, elinewidth=1.6, zorder=3)
        ax2.text(2.22, yp, f"{orv:.2f} ({lo:.2f}–{hi:.2f})", va='center', ha='left', fontsize=9.8,
                 color='#1A202C', fontweight='bold' if 'adjusted' in lbl or 'MIMIC-IV' in lbl else 'normal')

ax2.axvline(1.0, color=CC_SLATE, ls='--', lw=1.1)
ax2.set_yticks([yp for yp, r in zip(y_b, rows_b) if r[0] == 'ITEM'])
ax2.set_yticklabels([r[1] for r in rows_b if r[0] == 'ITEM'], fontsize=10.0)
ax2.set_xlim(0.84, 3.05)
ax2.set_xticks([1.0, 1.25, 1.5, 1.75, 2.0])
ax2.set_xlabel('Adjusted Odds Ratio (95% CI, hospital-clustered)')
ax2.set_title('B. eICU-CRD External Replication (n = 10,948) & Overlap Weighting', loc='left', pad=10)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)
ax2.grid(axis='x', color='#E2E8F0', lw=0.7)

save_cc_formats(fig, 'Figure_2_MultiOutcome_DualDB_Forest')

# ===========================================================================
# FIGURE 3: 2x2 Restricted Cubic Splines
# ===========================================================================
fig, axes = plt.subplots(2, 2, figsize=(15.4, 10.8), sharex=True)
panels_s = [
    ('hosp_death', 'A. Post-24 h Hospital Mortality (n = 58,510)', CC_BLUE, (0.55, 2.55)),
    ('aki_inc', 'B. Incident KDIGO-AKI, 24 h–Day 7 (n = 39,676)', CC_TEAL, (0.65, 2.15)),
    ('make_7d', 'C. MAKE-7d Composite (n = 55,689)', CC_GOLD, (0.60, 2.45)),
    ('prolonged_icu_7d', 'D. Prolonged ICU Stay ≥7 Days (n = 54,371)', CC_PLUM, (0.50, 3.95)),
]
for ax, (oc, title, col, ylim) in zip(axes.flat, panels_s):
    sub = spc[spc['outcome'] == oc].sort_values('dose_ml')
    tst = spt[spt['outcome'] == oc].iloc[0]
    x = sub['dose_ml'].values
    ax.fill_between(x, sub['lo'].values, sub['hi'].values, color=col, alpha=0.16)
    ax.plot(x, sub['OR'].values, color=col, lw=2.6)
    ax.axhline(1.0, color=CC_SLATE, ls='--', lw=1.1)
    ax.axvline(500.0, color='#94A3B8', ls=':', lw=1.15)
    for vx in (250, 1000, 1500, 2000):
        idx_v = np.argmin(np.abs(x - vx))
        ax.plot(x[idx_v], sub['OR'].values[idx_v], 'o', color=col, markersize=5.8)
    p_nl = '<0.001' if tst['p_nonlin'] < 0.001 else f"{tst['p_nonlin']:.3f}"
    badge = f"Reference: 500 mL (OR = 1.00)\nOverall P < 0.001\nNon-linearity P {p_nl}"
    ax.text(0.04, 0.94, badge, transform=ax.transAxes, va='top', ha='left', fontsize=10.0,
            bbox=dict(boxstyle='round,pad=0.38', facecolor='white', edgecolor=CC_GRAY, alpha=0.95))
    ax.set_title(title, loc='left', pad=8)
    ax.set_ylim(*ylim)
    ax.set_xlim(0, 2500)
    ax.set_ylabel('Adjusted Odds Ratio (95% CI)')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.grid(color='#E2E8F0', lw=0.7)

axes[1, 0].set_xlabel('0–24 h Medication-Carrier Fluid Volume (mL)')
axes[1, 1].set_xlabel('0–24 h Medication-Carrier Fluid Volume (mL)')
fig.tight_layout()
save_cc_formats(fig, 'Figure_3_MultiOutcome_Splines')

# ===========================================================================
# FIGURE 4: Paired 72-h Trajectories & 8-Axis Dual-Endpoint Subgroups
# ===========================================================================
fig = plt.figure(figsize=(19.2, 11.8))
gs = fig.add_gridspec(1, 2, width_ratios=[0.95, 1.38], wspace=0.42)

# --- Panel A: Paired 0-24h -> 24-72h Trajectories ---
ax1 = fig.add_subplot(gs[0, 0])
t_order = ['Persistently low', 'De-escalating', 'Escalating', 'Persistently high']
t_lbls = [
    'Persistently low\n(<500 → <500 mL/d)\nn = 6,317',
    'De-escalating\n(≥500 → <500 mL/d)\nn = 3,810',
    'Escalating\n(<500 → ≥500 mL/d)\nn = 1,781',
    'Persistently high\n(≥500 → ≥500 mL/d)\nn = 11,169',
]
y_t = np.arange(len(t_order))[::-1]
tm = trj[trj['outcome'] == 'hosp_death'].set_index('trajectory').loc[t_order]
tp = trj[trj['outcome'] == 'prolonged_icu_7d'].set_index('trajectory').loc[t_order]

ax1.errorbar(tm['OR'].values, y_t + 0.14,
             xerr=[tm['OR'].values - tm['lo'].values, tm['hi'].values - tm['OR'].values],
             fmt='o', color=CC_BLUE, markersize=7.8, capsize=3.8, elinewidth=1.8, label='Post-72 h hospital mortality')
ax1.errorbar(tp['OR'].values, y_t - 0.14,
             xerr=[tp['OR'].values - tp['lo'].values, tp['hi'].values - tp['OR'].values],
             fmt='D', color=CC_PLUM, markersize=7.2, capsize=3.8, elinewidth=1.8, label='Prolonged ICU stay ≥7 d (survivors)')

for i, tr in enumerate(t_order):
    yp = y_t[i]
    rm, rp = tm.loc[tr], tp.loc[tr]
    txt_m = 'Ref (10.2%)' if tr == 'Persistently low' else f"{rm['OR']:.2f} ({rm['lo']:.2f}–{rm['hi']:.2f}) [{rm['rate_pct']:.1f}%]"
    txt_p = 'Ref (20.6%)' if tr == 'Persistently low' else f"{rp['OR']:.2f} ({rp['lo']:.2f}–{rp['hi']:.2f}) [{rp['rate_pct']:.1f}%]"
    ax1.text(3.18, yp + 0.14, txt_m, va='center', ha='left', fontsize=9.6, color=CC_BLUE, fontweight='bold' if tr != 'Persistently low' else 'normal')
    ax1.text(3.18, yp - 0.14, txt_p, va='center', ha='left', fontsize=9.6, color=CC_PLUM)

ax1.axvline(1.0, color=CC_SLATE, ls='--', lw=1.1)
ax1.set_yticks(y_t)
ax1.set_yticklabels(t_lbls, fontsize=10.0)
ax1.set_xlim(0.72, 5.25)
ax1.set_xticks([1.0, 1.5, 2.0, 2.5, 3.0])
ax1.set_xlabel('Adjusted Odds Ratio (95% CI, vs. Persistently low)')
ax1.set_title('A. Paired 0–24 h → 24–72 h Trajectories (n = 23,077)', loc='left', pad=10)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
ax1.grid(axis='x', color='#E2E8F0', lw=0.7)
ax1.legend(loc='upper center', bbox_to_anchor=(0.45, -0.09), ncol=1, frameon=True, facecolor='white', edgecolor=CC_GRAY, fontsize=10.0)

# --- Panel B: Dual-Endpoint 8-Axis Subgroups ---
ax2 = fig.add_subplot(gs[0, 1])
sg_m = sg[sg['outcome'] == 'hosp_death'].reset_index(drop=True)
sg_a = sg[sg['outcome'] == 'aki_inc'].reset_index(drop=True)

axes_order = ['Sepsis status', 'ICU subspecialty', 'Invasive ventilation', 'Vasopressor (0–24 h)',
              'Shock diagnosis', 'Baseline creatinine', 'Age', 'Sex']
y_entries = []
for ax_name in axes_order:
    sub_m = sg_m[sg_m['axis'] == ax_name]
    sub_a = sg_a[sg_a['axis'] == ax_name].set_index('subgroup')
    p_im = sub_m['p_interaction'].iloc[0]
    p_ia = sub_a['p_interaction'].iloc[0]
    pm_s = '<0.001' if p_im < 0.001 else f"{p_im:.3f}"
    pa_s = '<0.001' if p_ia < 0.001 else f"{p_ia:.3f}"
    y_entries.append(('HDR', f"{ax_name}  (Pint: Mort {pm_s} | AKI {pa_s})", None, None))
    for _, rm in sub_m.iterrows():
        ra = sub_a.loc[rm['subgroup']]
        y_entries.append(('ROW', f"  {rm['subgroup']}", rm, ra))

y_s = np.arange(len(y_entries))[::-1]
for yp, (kind, lbl, rm, ra) in zip(y_s, y_entries):
    if kind == 'HDR':
        ax2.axhspan(yp - 0.43, yp + 0.43, color=CC_BG_BLUE, zorder=0)
        ax2.text(0.93, yp, lbl, va='center', ha='left', fontsize=9.6, fontweight='bold', color=CC_BLUE)
    else:
        ax2.errorbar(rm['OR'], yp + 0.15, xerr=[[rm['OR'] - rm['lo']], [rm['hi'] - rm['OR']]],
                     fmt='o', color=CC_BLUE, markersize=5.4, capsize=2.4, elinewidth=1.4)
        ax2.errorbar(ra['OR'], yp - 0.15, xerr=[[ra['OR'] - ra['lo']], [ra['hi'] - ra['OR']]],
                     fmt='D', color=CC_TEAL, markersize=5.0, capsize=2.4, elinewidth=1.4)
        ax2.text(1.57, yp, f"M {rm['OR']:.2f} ({rm['lo']:.2f}–{rm['hi']:.2f}) | A {ra['OR']:.2f} ({ra['lo']:.2f}–{ra['hi']:.2f})",
                 va='center', ha='left', fontsize=9.0, color='#1A202C')

ax2.axvline(1.0, color=CC_SLATE, ls='--', lw=1.1)
ax2.set_yticks([yp for yp, e in zip(y_s, y_entries) if e[0] == 'ROW'])
ax2.set_yticklabels([e[1] for e in y_entries if e[0] == 'ROW'], fontsize=9.6)
ax2.set_xlim(0.92, 2.34)
ax2.set_xticks([1.0, 1.15, 1.30, 1.45])
ax2.set_xlabel('Adjusted Odds Ratio per 500 mL (95% CI)')
ax2.set_title('B. Eight-Axis Subgroup Interactions: Mortality (M) & Incident AKI (A)', loc='left', pad=10)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)
ax2.grid(axis='x', color='#E2E8F0', lw=0.7)
leg_el = [Line2D([0], [0], marker='o', color=CC_BLUE, lw=1.5, markersize=6.2, label='Hospital mortality (M)'),
          Line2D([0], [0], marker='D', color=CC_TEAL, lw=1.5, markersize=5.8, label='Incident KDIGO-AKI (A)')]
ax2.legend(handles=leg_el, loc='upper center', bbox_to_anchor=(0.45, -0.09), ncol=2, frameon=True, facecolor='white', edgecolor=CC_GRAY, fontsize=10.0)

save_cc_formats(fig, 'Figure_4_Trajectories_Subgroups')

# ===========================================================================
# FIGURE S1: Overlap Weighting Love Plot
# ===========================================================================
smd_plot = smd.copy()
smd_plot['abs_unw'] = smd_plot['smd_unweighted'].abs()
smd_plot['abs_ow'] = smd_plot['smd_overlap'].abs()
smd_plot = smd_plot.sort_values('abs_unw', ascending=True).tail(22).reset_index(drop=True)
nice_map = {
    'vaso_any_24h': 'Vasopressor infusion (0–24 h)',
    'invasive_vent_24h': 'Invasive mechanical ventilation',
    'resus_bolus_L': 'Resuscitation boluses (L)',
    'sepsis': 'Sepsis diagnosis',
    'blood_L': 'Blood products (L)',
    'shock': 'Shock diagnosis',
    'lactate_base_imp': 'Baseline lactate (log)',
    'u_Card': 'Cardiac / CVICU',
    'albumin_base_miss': 'Baseline albumin missing',
    'lactate_base_miss': 'Baseline lactate missing',
    'male_i': 'Male sex',
    'colloid_L': 'Colloid volume (L)',
    'wbc_base_imp': 'Baseline WBC (log)',
    'hct_base_imp': 'Baseline hematocrit',
    'u_Neur': 'Neuro ICU',
    'age_10': 'Age (per 10 years)',
    'emerg_adm': 'Emergency admission',
    'cryst_cont_L': 'Continuous crystalloid (L)',
    'plt_base_imp': 'Baseline platelets',
    'liver': 'Chronic liver disease',
    'albumin_base_imp': 'Baseline albumin',
    'niv_24h': 'Non-invasive ventilation',
    'chf': 'Congestive heart failure',
    'u_Surg': 'Surgical / Trauma ICU',
    'u_Othe': 'Other ICU',
    'ckd': 'Chronic kidney disease',
    'diabetes': 'Diabetes mellitus',
    'creat_base_adj_imp': 'Baseline creatinine (log)',
    'bun_base_imp': 'Baseline BUN (log)',
    'era_2020': '2020–2022 era',
    'wbc_base_miss': 'Baseline WBC missing',
    'plt_base_miss': 'Baseline platelets missing',
    'hct_base_miss': 'Baseline hematocrit missing',
    'creat_base_adj_miss': 'Baseline creatinine missing',
    'bun_base_miss': 'Baseline BUN missing',
}
smd_plot['label'] = smd_plot['covariate'].map(lambda c: nice_map.get(c, c))

fig, ax = plt.subplots(figsize=(10.4, 8.6))
y = np.arange(len(smd_plot))
ax.scatter(smd_plot['abs_unw'], y, color=CC_RED, s=64, label='Unweighted (≥1,000 vs. <1,000 mL)', zorder=3)
ax.scatter(smd_plot['abs_ow'], y, color=CC_TEAL, marker='D', s=58, label='Overlap-weighted (exact balance, max |SMD| < 0.001)', zorder=4)
for i in range(len(smd_plot)):
    ax.plot([smd_plot['abs_ow'].iloc[i], smd_plot['abs_unw'].iloc[i]], [i, i], color=CC_GRAY, lw=1.2, zorder=2)

ax.axvline(0.10, color=CC_SLATE, ls='--', lw=1.2, label='Conventional balance threshold (|SMD| = 0.10)')
ax.set_yticks(y)
ax.set_yticklabels(smd_plot['label'], fontsize=10.2)
ax.set_xlabel('Absolute Standardized Mean Difference (|SMD|)')
ax.set_title('Covariate Balance Before and After Overlap Weighting (MIMIC-IV, n = 58,510)', loc='left', pad=10)
ax.set_xlim(-0.03, max(0.95, smd_plot['abs_unw'].max() + 0.08))
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.grid(axis='x', color='#E2E8F0', lw=0.7)
ax.legend(loc='lower right', frameon=True, facecolor='white', edgecolor=CC_GRAY, fontsize=9.8)
fig.tight_layout()
save_cc_formats(fig, 'Figure_S1_Overlap_Balance')

# ===========================================================================
# GRAPHICAL ABSTRACT (Times New Roman + Critical Care Palette)
# ===========================================================================
fig, ax = plt.subplots(figsize=(16.0, 8.4))
ax.set_xlim(0, 16.0)
ax.set_ylim(0, 8.4)
ax.axis('off')

hdr = patches.FancyBboxPatch((0.25, 7.02), 15.5, 1.12, boxstyle='round,pad=0.06,rounding_size=0.16',
                             facecolor=CC_BLUE, edgecolor=CC_BLUE)
ax.add_patch(hdr)
ax.text(8.0, 7.72, 'Hidden Medication-Carrier Fluids Across All Critically Ill Adults',
        ha='center', va='center', fontsize=16.5, fontweight='bold', color='white')
ax.text(8.0, 7.28, 'Multi-Outcome Associations, Therapeutic-Indication Decomposition, and Multicentre Replication in MIMIC-IV (n = 58,510) & eICU-CRD (n = 10,948)',
        ha='center', va='center', fontsize=10.8, color='#DCEAF7')

def ga_card(x, y, w, h, top_col, num, title, lines):
    card = patches.FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.06,rounding_size=0.18',
                                  facecolor='#FAFBFC', edgecolor=CC_GRAY, linewidth=1.35)
    ax.add_patch(card)
    bar = patches.FancyBboxPatch((x, y + h - 0.78), w, 0.78, boxstyle='round,pad=0.06,rounding_size=0.16',
                                 facecolor=top_col, edgecolor=top_col)
    ax.add_patch(bar)
    ax.text(x + 0.25, y + h - 0.39, f"{num}  {title}", ha='left', va='center',
            fontsize=11.6, fontweight='bold', color='white')
    cy = y + h - 1.18
    for bold_txt, sub_txt in lines:
        ax.text(x + 0.26, cy, bold_txt, ha='left', va='top', fontsize=10.6, fontweight='bold', color='#1A202C')
        cy -= 0.40
        ax.text(x + 0.26, cy, sub_txt, ha='left', va='top', fontsize=9.6, color='#334155', linespacing=1.28)
        cy -= 0.84

ga_card(0.25, 1.55, 4.92, 5.15, CC_BLUE, '1', 'Ubiquitous Hidden Fluid Burden', [
    ('42.3% of visible Day-1 IV fluid', 'Median 524 mL (IQR 197–999) in 58,510 stays;\nrises to 56.8% (590 mL/24 h) on Days 2–3.'),
    ('Highest in Cardiac/CVICU & Sepsis', 'Cardiac/CVICU: 75.8% share (718 mL); Sepsis:\n54.8% (859 mL); Non-Sepsis: 38.7% (450 mL).'),
    ('eICU-CRD Multicentre EHR Audit', '62,973 ≥48-h stays across 205 US hospitals:\n57.0% charted IV intake; 10,948 quantified.'),
])

ga_card(5.54, 1.55, 4.92, 5.15, CC_TEAL, '2', 'Consistent Multi-Outcome Risk', [
    ('Mortality (MIMIC-IV, per 500 mL)', 'Hospital aOR 1.20 (1.17–1.23) • ICU aOR 1.24\n28-day aOR 1.18 • Overlap RD +3.1%.'),
    ('Renal & Recovery Endpoints', 'Incident KDIGO-AKI aOR 1.16 (1.13–1.18)\nRRT 7d 1.29 • MAKE-7d 1.20 • ICU ≥7 d 1.35.'),
    ('eICU-CRD External Replication', 'Hospital mortality aOR 1.06 (1.02–1.09); strict\n1.05; ≥1,000 vs <250 mL 1.68; ICU ≥7 d 1.06.'),
])

ga_card(10.83, 1.55, 4.92, 5.15, CC_RED, '3', 'Indication-Specific Pathways', [
    ('Mortality vs. AKI Dissociation', '3-class model: Mortality driven by vasopressor\ncarriers (aOR 1.41), null for antibiotics (0.98).'),
    ('Renal Signal Driven by Other Drips', 'Incident AKI driven by other drips (aOR 1.25)\nand antibiotics (1.15), null for vasopressors (0.94).'),
    ('De-Escalation Phenotype Reassuring', 'Paired 72-h trajectories (n = 23,077): De-escalating\nmatches low risk (aOR 0.95); Escalating 2.02.'),
])

foot = patches.FancyBboxPatch((0.25, 0.22), 15.5, 1.05, boxstyle='round,pad=0.06,rounding_size=0.14',
                              facecolor=CC_BG_BLUE, edgecolor=CC_BLUE, linewidth=1.35)
ax.add_patch(foot)
ax.text(8.0, 0.74,
        'Clinical Implication: Medication-carrier fluids account for 42%–57% of bedside IV volume across all adult ICUs and track\n'
        'mortality, AKI, RRT, MAKE-7d, and prolonged ICU stay via distinct indication pathways—supporting structured fluid stewardship.',
        ha='center', va='center', fontsize=10.6, fontweight='bold', color=CC_BLUE, linespacing=1.35)

save_cc_formats(fig, 'Graphical_abstract', save_tiff=True)
print("All v7 Critical Care figures generated successfully.")
