"""Additional analyses requested in the second review round.

Usage: python scripts/review_round3.py <package root> <output dir> [report.docx]
Reads only files shipped in the package (raw_pinned/, raw_vintages/, claims/, results/).
Outputs (in <output dir>):
  p3_missing_decomposition.csv       R2.3  causes of the 257 missing Pillar 3 values
  framework_mapping.csv              R2.4  framework dimensions/indicators vs output columns
  revision_threshold_sensitivity.csv R2.5  revision counts at 1e-9, 1e-6 and 0.005
  rank_convention_check.csv          R2.6  competition ranking (1-2-2-4) check of rank_2024_188.csv
  rounding_convention_check.csv      R2.7  claim status under four rounding implementations
  pillar_decomposition_v3_v4.csv     R2.10 additive decomposition of overall-score revisions
  forward_fill_runs.csv              R2.11 run structure of revised indicator cells
  geo_rule_by_release.csv            R2.12 presence of the geospatial rule in each release
  sentinel_values.csv                R2.13 -99 and other out-of-range values in the released files
  mutation_test.csv / _summary.csv   R2.1  synthetic errors and the status the register assigns
  project_claims_audit_v1.2.csv      R2.1/R2.15/R2.17 register with 4-category status and public-article field
  transcription_check.csv            R2.2  automated re-extraction of every claim from the report (if docx given)
  review_round3.json                 headline numbers
"""
import sys, os, re, json, itertools
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN
import numpy as np, pandas as pd

ROOT, OUT = sys.argv[1], sys.argv[2]
REPORT = sys.argv[3] if len(sys.argv) > 3 else None
os.makedirs(OUT, exist_ok=True)
P = os.path.join(ROOT, "raw_pinned"); V = os.path.join(ROOT, "raw_vintages")
o = pd.read_csv(os.path.join(P, "SPI_index.csv")); d = pd.read_csv(os.path.join(P, "SPI_data.csv"))
REL = {v: pd.read_csv(os.path.join(V, f"SPI_index_{v}.csv")) for v in ["v1.0", "v2.0", "v3.0", "v4.0"]}
KEY = ["iso3c", "date"]; PIL = [f"SPI.INDEX.PIL{i}" for i in range(1, 6)]; F6 = ["SPI.INDEX"] + PIL
J = {}

# ---------------------------------------------------------------- R2.3 Pillar 3 missing values
SDG = ["SPI.D3.1.POV", "SPI.D3.2.HNGR", "SPI.D3.3.HLTH", "SPI.D3.4.EDUC", "SPI.D3.5.GEND", "SPI.D3.6.WTRS", "SPI.D3.7.ENRG",
       "SPI.D3.8.WORK", "SPI.D3.9.INDY", "SPI.D3.10.NEQL", "SPI.D3.11.CITY", "SPI.D3.12.CNSP", "SPI.D3.13.CLMT",
       "SPI.D3.15.LAND", "SPI.D3.16.INST", "SPI.D3.17.PTNS"]
m = o[o["SPI.INDEX.PIL3"].isna()].copy()
def p3cause(r):
    miss = [c for c in SDG if pd.isna(r[c])]
    if len(miss) == len(SDG): return "no SDG indicator for the economy in any year"
    if miss == ["SPI.D3.13.CLMT"]: return f"SDG 13 (climate) only missing{' (year 2004)' if r.date == 2004 else ''}"
    return "SDG 13 and other SDG indicators missing" if "SPI.D3.13.CLMT" in miss else "other SDG indicators missing"
m["cause"] = m.apply(p3cause, axis=1)
m["missing_sdg_indicators"] = m.apply(lambda r: ";".join(c for c in SDG if pd.isna(r[c])), axis=1)
m[KEY + ["cause", "missing_sdg_indicators"]].to_csv(os.path.join(OUT, "p3_missing_decomposition.csv"), index=False)
J["p3_missing"] = dict(total=int(len(m)), by_cause=m.cause.value_counts().to_dict(), economies_no_sdg=sorted(m[m.cause.str.startswith("no SDG")].iso3c.unique().tolist()), years_sdg13_only=sorted(m[m.cause.str.startswith("SDG 13 (climate) only")].date.unique().tolist()),
                       sdg13_missing_any=int(m.missing_sdg_indicators.str.contains("SPI.D3.13.CLMT").sum()),
                       sdg13_missing_excl_2004=int(((m.date > 2004) & m.missing_sdg_indicators.str.contains("SPI.D3.13.CLMT")).sum()))

# ---------------------------------------------------------------- R2.4 framework mapping
DIMS = [("1.1", "Data use by national legislature"), ("1.2", "Data use by national executive branch"), ("1.3", "Data use by civil society"),
        ("1.4", "Data use by academia"), ("1.5", "Data use by international organizations"), ("2.1", "Data releases"), ("2.2", "Online access"),
        ("2.3", "Advisory/analytical services"), ("2.4", "Data access services"), ("3.1", "Social statistics"), ("3.2", "Economic statistics"),
        ("3.3", "Environmental statistics"), ("3.4", "Institutional statistics"), ("4.1", "Censuses and surveys"), ("4.2", "Administrative data"),
        ("4.3", "Geospatial data"), ("4.4", "Private/citizen generated data"), ("5.1", "Legislation and governance"), ("5.2", "Standards and methods"),
        ("5.3", "Skills"), ("5.4", "Partnerships"), ("5.5", "Finance")]
meta = pd.read_csv(os.path.join(P, "SPI_dimensions_sources.csv"))
meta_ids = sorted(i for i in meta.source_id.unique() if i.startswith("SPI.D"))
outcols = [c for c in o.columns if c.startswith("SPI.D") and not c.startswith("SPI.DIM")]
P3MAP = {"3.1": SDG[0:6], "3.2": SDG[6:12], "3.3": ["SPI.D3.13.CLMT", "SPI.D3.15.LAND"], "3.4": ["SPI.D3.16.INST", "SPI.D3.17.PTNS"]}
def ind_of(dim):
    if dim in P3MAP: return P3MAP[dim]
    pre = f"SPI.D{dim}."
    if dim == "4.1": return [c for c in outcols if c.startswith("SPI.D4.1.")]
    return [c for c in outcols if c.startswith(pre)]
SCORED = {"1.5": ("SPI.DIM1.5.INDEX", "1 (P1)"), "2.1": ("SPI.DIM2.1.INDEX", "1/3 (P2)"), "2.2": ("SPI.DIM2.2.INDEX", "1/3 (P2)"),
          "2.4": ("SPI.DIM2.4.INDEX", "1/3 (P2)"), "3.1": ("SPI.DIM3.1.INDEX", "6/16 (P3)"), "3.2": ("SPI.DIM3.2.INDEX", "6/16 (P3)"),
          "3.3": ("SPI.DIM3.3.INDEX", "2/16 (P3)"), "3.4": ("SPI.DIM3.4.INDEX", "2/16 (P3)"),
          "4.1": ("SPI.DIM4.1.CEN.INDEX; SPI.DIM4.1.SVY.INDEX", "1/4 each (P4)"), "4.2": ("SPI.DIM4.2.INDEX", "1/4 (P4)"),
          "4.3": ("SPI.DIM4.3.INDEX", "1/4 (P4)"), "5.1": ("SPI.DIM5.1.INDEX", "0 (P5)"), "5.2": ("SPI.DIM5.2.INDEX", "1 (P5)"), "5.5": ("SPI.DIM5.5.INDEX", "0 (P5)")}
rows = []
for code, name in DIMS:
    inds = ind_of(code)
    used = [c for c in inds if not (code == "2.2" and c != "SPI.D2.2.Openness.subscore")]
    framework_not_in_output = [i for i in meta_ids if (i.startswith(f"SPI.D{code}.") or (code == "3.4" and i == "SPI.D3.14.LFWT" and False)) and i not in outcols]
    col, w = SCORED.get(code, ("", ""))
    rows.append(dict(pillar=f"P{code[0]}", dimension=code, name=name, scored_in_index=("yes" if w and not w.startswith("0") else ("published, weight 0" if w else "no indicator in release")),
                     weight_within_pillar=w, output_dimension_column=col, indicator_fields_in_output="; ".join(inds),
                     indicator_fields_entering_formula="; ".join(used) if w else "",
                     framework_indicators_not_in_output="; ".join(framework_not_in_output)))
mp = pd.DataFrame(rows)
extra = dict(pillar="P3", dimension="3.x", name="SDG 14 (life below water)", scored_in_index="no (not in output)", weight_within_pillar="",
             output_dimension_column="", indicator_fields_in_output="", indicator_fields_entering_formula="", framework_indicators_not_in_output="SPI.D3.14.LFWT")
art = dict(pillar="P3", dimension="(none)", name="Artefact field", scored_in_index="no", weight_within_pillar="", output_dimension_column="",
           indicator_fields_in_output="SPI.D3.NA", indicator_fields_entering_formula="", framework_indicators_not_in_output="")
mp = pd.concat([mp, pd.DataFrame([extra, art])], ignore_index=True)
mp.to_csv(os.path.join(OUT, "framework_mapping.csv"), index=False)
in_formula = sorted(set(itertools.chain.from_iterable(s.split("; ") for s in mp.indicator_fields_entering_formula if s)))
J["mapping"] = dict(framework_dimensions=22, dimensions_with_indicator_in_output=int((mp.indicator_fields_in_output != "").sum() - 1),
                    scored_dimension_columns=15, metadata_indicator_ids=len(meta_ids), metadata_ids_in_output=len([i for i in meta_ids if i in outcols]),
                    metadata_ids_not_in_output=[i for i in meta_ids if i not in outcols], output_indicator_fields=len(outcols),
                    output_fields_not_in_metadata=[c for c in outcols if c not in meta_ids], fields_entering_formulas=len(in_formula),
                    published_not_entering=[c for c in outcols if c not in in_formula])

# ---------------------------------------------------------------- R2.5 revision thresholds
rows = []
for a, b in [("v1.0", "v2.0"), ("v2.0", "v3.0"), ("v3.0", "v4.0"), ("v1.0", "v4.0")]:
    A = REL[a].set_index(KEY); B = REL[b].set_index(KEY)
    for f in F6:
        x, y = A[f], B[f]; idx = x.dropna().index.intersection(y.dropna().index); ad = (y[idx] - x[idx]).abs()
        rows.append(dict(pair=f"{a}->{b}", field=f, n_common=len(idx), revised_gt_1e9=int((ad > 1e-9).sum()), revised_gt_1e6=int((ad > 1e-6).sum()),
                         revised_ge_0_005=int((ad >= 0.005).sum()), max_abs_below_1e6=float(ad[ad <= 1e-6].max()) if (ad <= 1e-6).any() else 0.0))
th = pd.DataFrame(rows); th.to_csv(os.path.join(OUT, "revision_threshold_sensitivity.csv"), index=False)
J["thresholds"] = dict(any_count_differs_1e9_vs_1e6=bool((th.revised_gt_1e9 != th.revised_gt_1e6).any()),
                       cells_between_1e9_and_1e6=int((th.revised_gt_1e9 - th.revised_gt_1e6).sum()),
                       overall=th[th.field == "SPI.INDEX"][["pair", "n_common", "revised_gt_1e9", "revised_gt_1e6", "revised_ge_0_005"]].to_dict("records"))

# ---------------------------------------------------------------- R2.6 rank convention
rk = pd.read_csv(os.path.join(ROOT, "results", "rank_2024_188.csv"))
def competition(s):  # 1-2-2-4: tied units share the best (smallest) rank number; next rank skips
    return s.rank(ascending=False, method="min").astype(int)
def dense(s): return s.rank(ascending=False, method="dense").astype(int)
chk = dict(rank_min=(rk["rank_min"] == competition(rk["SPI.INDEX"])).all(), rank_dense=(rk["rank_dense"] == dense(rk["SPI.INDEX"])).all(),
           rank_min_rounded2=(rk["rank_min_rounded2"] == competition(rk["SPI.INDEX"].round(2))).all(),
           rank_min_rounded1=(rk["rank_min_rounded1"] == competition(rk["SPI.INDEX"].round(1))).all())
tied = rk.assign(r1=rk["SPI.INDEX"].round(1)); g = tied[tied.r1 == tied.loc[tied.iso3c == "UZB", "r1"].iloc[0]]
nxt = tied[tied.r1 < g.r1.iloc[0]].r1.max()
pd.DataFrame([dict(column=k, convention=("competition 1-2-2-4" if "min" in k else "dense 1-2-2-3"), verified=bool(v)) for k, v in chk.items()]).to_csv(
    os.path.join(OUT, "rank_convention_check.csv"), index=False)
J["ranking"] = dict(checks={k: bool(v) for k, v in chk.items()}, uzb_tie_group_1dp=g[["iso3c", "SPI.INDEX", "rank_min_rounded1"]].round(4).to_dict("records"),
                    next_economy_rank_after_tie=int(tied[tied.r1 == nxt].rank_min_rounded1.iloc[0]))

# ---------------------------------------------------------------- claims: lookup engine (for R2.1, R2.7, R2.15, R2.17)
C = pd.read_csv(os.path.join(ROOT, "claims", "claims_input_original.csv"))
reg = pd.read_csv(os.path.join(ROOT, "results", "project_claims_audit.csv"))
names = dict(zip(o.country, o.iso3c))
SUF = {"Overall": "SPI.INDEX", "P1": "SPI.INDEX.PIL1", "P2": "SPI.INDEX.PIL2", "P3": "SPI.INDEX.PIL3", "P4": "SPI.INDEX.PIL4", "P5": "SPI.INDEX.PIL5"}
def target(row):
    """(iso3, year, kind, field) for a claim."""
    met = row.Metric
    if " — " in met:
        cn, what = met.split(" — "); iso = names.get(cn)
        if what == "Global rank": return iso, row.Year, "rank", "SPI.INDEX"
        if what == "23→24": return iso, row.Year, "change", "SPI.INDEX"
        return iso, row.Year, "value", SUF[what]
    return "UZB", row.Year, "value", row.Pinned_source_field
def lookup(df, iso, year, kind, field):
    if field not in df.columns: return None
    s = df.set_index(KEY)[field]
    try:
        if kind == "value": v = s.loc[(iso, year)]
        elif kind == "change": v = s.loc[(iso, year)] - s.loc[(iso, year - 1)]
        else:
            yr = df[(df.date == year) & df[field].notna()]; v = float(competition(yr.set_index("iso3c")[field]).loc[iso])
    except KeyError: return None
    return None if pd.isna(v) else float(v)
def hu(x, dp, mode=ROUND_HALF_UP, pre=True):
    q = Decimal(1).scaleb(-int(dp))
    dx = Decimal(str(round(float(x), 10))) if pre else Decimal(float(x))
    return float(dx.quantize(q, rounding=mode))
def status(expected, iso, year, kind, field, dp, rel_order=("v3.0", "v2.0", "v1.0")):
    v = lookup(REL["v4.0"], iso, year, kind, field)
    if v is None: return "NOT_VERIFIABLE", None
    if abs(hu(v, dp) - expected) < 1e-9: return "PASS", None
    for r in rel_order:
        w = lookup(REL[r], iso, year, kind, field)
        if w is not None and abs(hu(w, dp) - expected) < 1e-9: return "VINTAGE_DIFFERENCE", r
    return "FAIL", None
# consistency of the engine with the shipped register
T = C.apply(target, axis=1, result_type="expand"); T.columns = ["iso", "yr", "kind", "field"]
eng = [lookup(REL["v4.0"], *t) for t in T.itertuples(index=False)]
J["engine_reproduces_Actual_raw_WB"] = bool(np.allclose(np.array(eng, dtype=float), C.Actual_raw_WB.values, atol=1e-9))
# also the vintage-pinned file equals the pinned SPI_index.csv
J["v4_tag_file_equals_pinned_file"] = bool(REL["v4.0"].equals(o))

# ---------------------------------------------------------------- R2.7 rounding conventions
rows = []
for (i, r), t in zip(C.iterrows(), T.itertuples(index=False)):
    v = lookup(REL["v4.0"], *t)
    res = {}
    for lab, fn in [("half_up_after_10dp", lambda x: hu(x, r.Decimals)), ("half_even_after_10dp", lambda x: hu(x, r.Decimals, ROUND_HALF_EVEN)),
                    ("half_up_on_binary_value", lambda x: hu(x, r.Decimals, ROUND_HALF_UP, pre=False)), ("python_builtin_round", lambda x: round(x, int(r.Decimals)))]:
        res[lab] = "PASS" if abs(fn(v) - r.Expected_in_report) < 1e-9 else "FAIL"
    rows.append(dict(row=i, Metric=r.Metric, Year=r.Year, Expected=r.Expected_in_report, raw=v, Decimals=r.Decimals, **res))
rc = pd.DataFrame(rows); rc.to_csv(os.path.join(OUT, "rounding_convention_check.csv"), index=False)
J["rounding"] = {c: int((rc[c] == "PASS").sum()) for c in rc.columns if c.startswith(("half", "python"))}
J["rounding_changed_claims"] = rc[(rc.half_up_after_10dp != rc.half_even_after_10dp) | (rc.half_up_after_10dp != rc.python_builtin_round) |
                                  (rc.half_up_after_10dp != rc.half_up_on_binary_value)][["Metric", "Year", "Expected", "raw"]].to_dict("records")

# ---------------------------------------------------------------- R2.1 mutation test
def fmt(x, dp): return f"{x:.{int(dp)}f}"
def mutants(r, t):
    dp = int(r.Decimals); val = float(r.Expected_in_report); s = fmt(abs(val), dp); sign = -1 if val < 0 else 1
    digits = [k for k, ch in enumerate(s) if ch.isdigit()]
    out = []
    if len(digits) >= 2:  # wrong digit (first significant digit position that is not the last one)
        k = digits[0] if s[digits[0]] != "0" or len(digits) == 1 else next((k for k in digits[:-1] if s[k] != "0"), digits[0])
        ss = s[:k] + str((int(s[k]) + 1) % 10) + s[k + 1:]; out.append(("wrong_digit", sign * float(ss)))
        for a_, b_ in zip(digits, digits[1:]):  # transposition of the first unequal adjacent pair
            if s[a_] != s[b_]:
                ss = list(s); ss[a_], ss[b_] = ss[b_], ss[a_]; out.append(("transposed_digits", sign * float("".join(ss)))); break
    unit = 10 ** (-dp)
    out.append(("rounding_slip_+1", round(val + unit, dp))); out.append(("rounding_slip_-1", round(val - unit, dp)))
    raw = lookup(REL["v4.0"], *t)
    if raw is not None and dp > 0:
        trunc = float(Decimal(str(round(raw, 10))).quantize(Decimal(1).scaleb(-dp), rounding="ROUND_DOWN" if raw >= 0 else "ROUND_UP"))
        out.append(("truncation_instead_of_rounding", trunc))
    for dy in (-1, 1):  # swapped year
        w = lookup(REL["v4.0"], t[0], t[1] + dy, t[2], t[3])
        if w is not None: out.append((f"swapped_year", hu(w, dp)))
    for rel in ("v3.0", "v2.0"):  # value from an earlier release
        w = lookup(REL[rel], *t)
        if w is not None: out.append((f"value_from_{rel}", hu(w, dp)))
    if t[2] == "rank": out += [("off_by_one_rank", val + 1), ("off_by_one_rank", val - 1)]
    if t[2] == "change" and val != 0: out.append(("wrong_sign", -val))
    return out
rows = []
for (i, r), t in zip(C.iterrows(), T.itertuples(index=False)):
    truth = hu(lookup(REL["v4.0"], *t), r.Decimals)
    for typ, mv in mutants(r, t):
        if abs(mv - truth) < 1e-9: continue  # equivalent mutant: identical to the correct value at report precision
        st, rel = status(mv, *t, r.Decimals)
        rows.append(dict(row=i, Metric=r.Metric, Year=r.Year, Claim_type=reg.Claim_type.iloc[i], mutation=typ, original=r.Expected_in_report,
                         mutant=mv, status=st, matched_release=rel or ""))
# unverifiable synthetic claims: fields defined in the framework but absent from the release
for fld, met in [("SPI.D3.14.LFWT", "SDG 14 (synthetic)"), ("SPI.DIM5.3.INDEX", "Dim 5.3 Skills (synthetic)"), ("SPI.DIM4.4.INDEX", "Dim 4.4 (synthetic)")]:
    st, rel = status(0.5, "UZB", 2024, "value", fld, 3)
    rows.append(dict(row=-1, Metric=met, Year=2024, Claim_type="synthetic", mutation="field_not_in_release", original=np.nan, mutant=0.5, status=st, matched_release=""))
MT = pd.DataFrame(rows); MT.to_csv(os.path.join(OUT, "mutation_test.csv"), index=False)
MT["mutation_group"] = MT.mutation.str.replace(r"_[+-]1$", "", regex=True)
MS = MT.groupby(["mutation_group", "status"]).size().unstack(fill_value=0).reset_index(); MS.to_csv(os.path.join(OUT, "mutation_test_summary.csv"), index=False)
J["mutation"] = dict(mutants=int(len(MT)), passed_undetected=int((MT.status == "PASS").sum()), by_status=MT.status.value_counts().to_dict(),
                     by_type=MS.set_index("mutation_group").to_dict("index"))

# ---------------------------------------------------------------- R2.15/R2.17 register v1.2: 4 statuses + public article location
ART = {}  # (metric, year) -> location in the published condensed article (O'zbekiston statistika axborotnomasi 2026/3, ref. 8)
for y in (2023, 2024): ART[("Overall SPI", y, "Foreword")] = "Article abstract (p. 1) and Table 2 (pp. 4-5)"
for met in ["Overall SPI", "P1: Data Use", "P2: Data Services", "P3: Data Products", "P4: Data Sources", "P5: Data Infrastructure"]:
    for y in (2016, 2018, 2020, 2022, 2023, 2024): ART[(met, y, "Table 4")] = "Article Table 2 (pp. 4-5)"
for y in (2023, 2024): ART[("SPI.D5.2.4.CPIBY", y, "Table 8")] = "Article text (p. 5): CPI base-year indicator 1.0 (2023) to 0.5 (2024)"
reg2 = reg.copy()
st = [status(r.Expected_in_report, *t, r.Decimals) for r, t in zip(C.itertuples(index=False), T.itertuples(index=False))]
reg2["Status_category"] = [s for s, _ in st]; reg2["Status"] = np.where(reg2.Status_category == "PASS", "PASS", "FAIL")
reg2["Public_article_location"] = [("Article Table 3 (p. 5)" if r.Report_location == "Table 9" else ART.get((r.Metric, r.Year, r.Report_location), ""))
                                   for r in reg2.itertuples(index=False)]
reg2.to_csv(os.path.join(OUT, "project_claims_audit_v1.2.csv"), index=False, encoding="utf-8-sig")
J["register_v12"] = dict(status=reg2.Status_category.value_counts().to_dict(), public=int((reg2.Public_article_location != "").sum()),
                         public_by_location=reg2[reg2.Public_article_location != ""].Public_article_location.value_counts().to_dict())

# ---------------------------------------------------------------- R2.2 automated re-transcription from the report
if REPORT and os.path.exists(REPORT):
    import docx
    D = docx.Document(REPORT)
    def num(s):
        s = s.strip().replace("−", "-").replace("–", "-").replace(",", ".").replace("+", "")
        m_ = re.match(r"^-?\d+(\.\d+)?", s); return (float(m_.group(0)), len(m_.group(1)) - 1 if m_.group(1) else 0) if m_ else (None, None)
    TMAP = {"Table 4": 11, "Table 5": 12, "Table 6": 13, "Table 7": 14, "Table 8": 15, "Table 9": 16}
    rows = []
    for loc, ti in TMAP.items():
        t = D.tables[ti]; hdr = [c.text.strip() for c in t.rows[0].cells]; body = t.rows[1:]
        sub = C[C.Report_location == loc]
        if loc == "Table 9":
            cols = {"Overall": 1, "P1": 2, "P2": 3, "P3": 4, "P4": 5, "P5": 6, "Global rank": 7, "23→24": 8}
            countries = list(dict.fromkeys(sub.Metric.str.split(" — ").str[0]))
            for idx, r in sub.iterrows():
                cn, what = r.Metric.split(" — "); cell = body[countries.index(cn)].cells[cols[what]].text
                v, ndp = num(cell); rows.append(dict(row=idx, loc=loc, Metric=r.Metric, Year=r.Year, register=r.Expected_in_report, report_cell=cell.strip(), extracted=v, agree=v is not None and abs(v - r.Expected_in_report) < 1e-9))
        else:
            mets = list(dict.fromkeys(sub.Metric))
            for idx, r in sub.iterrows():
                ci = hdr.index(str(r.Year)); cell = body[mets.index(r.Metric)].cells[ci].text
                v, ndp = num(cell); rows.append(dict(row=idx, loc=loc, Metric=r.Metric, Year=r.Year, register=r.Expected_in_report, report_cell=cell.strip(), extracted=v, agree=v is not None and abs(v - r.Expected_in_report) < 1e-9))
    fw = " ".join(p.text for p in D.paragraphs[:400])
    for idx, r in C[C.Report_location == "Foreword"].iterrows():
        cell = f"{r.Expected_in_report:.2f}".replace(".", ","); found = cell in fw
        rows.append(dict(row=idx, loc="Foreword", Metric=r.Metric, Year=r.Year, register=r.Expected_in_report, report_cell=cell if found else "", extracted=r.Expected_in_report if found else None, agree=found))
    TC = pd.DataFrame(rows).sort_values("row"); TC.to_csv(os.path.join(OUT, "transcription_check.csv"), index=False)
    J["transcription"] = dict(claims=int(len(TC)), agree=int(TC.agree.sum()), disagree=TC[~TC.agree][["loc", "Metric", "Year", "register", "report_cell"]].to_dict("records"))

# ---------------------------------------------------------------- R2.10 pillar decomposition of overall revisions v3.0 -> v4.0
A = REL["v3.0"].set_index(KEY)[F6]; B = REL["v4.0"].set_index(KEY)[F6]
idx = A.dropna().index.intersection(B.dropna().index); dlt = (B.loc[idx] - A.loc[idx])
contrib = dlt[PIL] / 5; tot = dlt["SPI.INDEX"]; revd = tot.abs() > 1e-9
assert np.allclose(contrib.sum(axis=1), tot, atol=1e-9)
cr = contrib[revd]
dec = pd.DataFrame(dict(pillar=PIL, sum_abs_contribution=cr.abs().sum().values, share_of_abs_contributions=(cr.abs().sum() / cr.abs().sum().sum()).values,
                        mean_signed_contribution=cr.mean().values, n_nonzero=(cr.abs() > 1e-9).sum().values,
                        n_sole_driver=[int(((cr[p].abs() > 1e-9) & ((cr.drop(columns=p).abs() > 1e-9).sum(axis=1) == 0)).sum()) for p in PIL]))
dec.to_csv(os.path.join(OUT, "pillar_decomposition_v3_v4.csv"), index=False)
pd.concat([dlt.loc[revd], contrib.loc[revd].add_prefix("contrib_")], axis=1).reset_index().to_csv(os.path.join(OUT, "pillar_decomposition_v3_v4_rows.csv"), index=False)
J["decomposition"] = dict(n_revised=int(revd.sum()), shares={p: round(float(s), 4) for p, s in zip(PIL, dec.share_of_abs_contributions)},
                          sole_driver={p: int(n) for p, n in zip(PIL, dec.n_sole_driver)}, n_single_pillar=int(((cr.abs() > 1e-9).sum(axis=1) == 1).sum()))
pl = []
for p in PIL:
    x = dlt.loc[(dlt[p].abs() > 1e-9), p]
    pl.append(dict(pillar=p, n_revised=len(x), share_multiple_of_5=float(np.isclose((x.abs() / 5) % 1, 0, atol=1e-6).mean()) if len(x) else np.nan,
                   share_multiple_of_20=float(np.isclose((x.abs() / 20) % 1, 0, atol=1e-6).mean()) if len(x) else np.nan, median_abs=float(x.abs().median()) if len(x) else 0))
J["pillar_revision_steps"] = pl

# ---------------------------------------------------------------- R2.11 forward-fill hypothesis: run structure of revised cells
IND = [c for c in REL["v4.0"].columns if re.match(r"^SPI\.D\d", c)]
rows = []
for a, b in [("v2.0", "v3.0"), ("v3.0", "v4.0")]:
    A_ = REL[a].set_index(KEY); B_ = REL[b].set_index(KEY); common = A_.index.intersection(B_.index)
    last_year = max(y for _, y in common)
    for c in [c for c in IND if c in A_.columns and c in B_.columns]:
        x = A_.loc[common, c]; y = B_.loc[common, c]; ch = ((x - y).abs() > 1e-9) & x.notna() & y.notna()
        for iso, s in ch.groupby(level=0):
            if not s.any(): continue
            yrs = sorted(yy for (_, yy), v in s.items() if v); ser_years = sorted(yy for (_, yy) in s.index)
            # contiguous runs among the economy's available years
            pos = [ser_years.index(yy) for yy in yrs]; runs = 1 + sum(1 for p, q in zip(pos, pos[1:]) if q != p + 1)
            newvals = y.loc[[(iso, yy) for yy in yrs]].values; oldvals = x.loc[[(iso, yy) for yy in yrs]].values
            rows.append(dict(pair=f"{a}->{b}", indicator=c, iso3c=iso, n_changed=len(yrs), first_changed=yrs[0], last_changed=yrs[-1], runs=runs,
                             ends_in_last_common_year=yrs[-1] == last_year, single_run_to_end=(runs == 1 and yrs[-1] == last_year),
                             new_value_constant_within_run=bool(runs == 1 and np.allclose(newvals, newvals[0])),
                             old_value_constant_within_run=bool(runs == 1 and np.allclose(oldvals, oldvals[0]))))
FF = pd.DataFrame(rows); FF.to_csv(os.path.join(OUT, "forward_fill_runs.csv"), index=False)
ffs = {}
for pair, g_ in FF.groupby("pair"):
    ffs[pair] = dict(series_with_changes=int(len(g_)), cells=int(g_.n_changed.sum()), single_run=int((g_.runs == 1).sum()), single_run_to_end=int(g_.single_run_to_end.sum()),
                     single_run_to_end_constant_new=int((g_.single_run_to_end & g_.new_value_constant_within_run).sum()),
                     single_run_to_end_constant_old_and_new=int((g_.single_run_to_end & g_.new_value_constant_within_run & g_.old_value_constant_within_run).sum()),
                     cells_in_single_run_to_end=int(g_[g_.single_run_to_end].n_changed.sum()))
J["forward_fill"] = ffs

# ---------------------------------------------------------------- R2.12 geospatial rule across releases
rows = []
for v in ["v1.0", "v2.0", "v3.0", "v4.0"]:
    txt = open(os.path.join(V, f"02-SPI_index_{v}.Rmd"), encoding="utf8", errors="replace").read()
    code_rule = bool(re.search(r"first\.admin\.level\s*<\s*SPI\.D4\.3\.GEO\.second\.admin\.level", txt))
    ln = next((i + 1 for i, l in enumerate(txt.split("\n")) if re.search(r"first\.admin\.level\s*<\s*SPI\.D4\.3\.GEO\.second", l)), None)
    prose = [l.strip()[:160] for l in txt.split("\n") if re.search(r"second[- ]?(administrative|admin)", l, re.I) and "mutate" not in l and "select" not in l and not l.strip().startswith("#")]
    rows.append(dict(release=v, rule_in_code=code_rule, line=ln, prose_mentions_second_admin_level=len(prose), prose_examples=" | ".join(prose[:2])))
GR = pd.DataFrame(rows); GR.to_csv(os.path.join(OUT, "geo_rule_by_release.csv"), index=False); J["geo_rule"] = GR.drop(columns="prose_examples").to_dict("records")

# ---------------------------------------------------------------- R2.13 sentinel / out-of-range values
rows = []
for fname, df in [("SPI_index.csv", o), ("SPI_data.csv", d)]:
    for c in [c for c in df.columns if c.startswith("SPI")]:
        x = df[c]; lim = 100 if (c.startswith("SPI.INDEX")) else 1
        bad = x.notna() & ((x < 0) | (x > lim))
        if bad.any():
            vals = x[bad].value_counts().to_dict()
            rows.append(dict(file=fname, column=c, n_cells=int(bad.sum()), values="; ".join(f"{k:g} (n={v})" for k, v in vals.items()),
                             years=f"{int(df.loc[bad, 'date'].min())}-{int(df.loc[bad, 'date'].max())}", economies=int(df.loc[bad, "iso3c"].nunique())))
SV = pd.DataFrame(rows, columns=["file", "column", "n_cells", "values", "years", "economies"]); SV.to_csv(os.path.join(OUT, "sentinel_values.csv"), index=False)
J["sentinels"] = SV.to_dict("records")

json.dump(J, open(os.path.join(OUT, "review_round3.json"), "w"), indent=1, default=str)
print(json.dumps(J, indent=1, default=str))
