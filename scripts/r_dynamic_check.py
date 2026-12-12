"""Run the official aggregation code (index_weights and index chunks of the pinned 02-SPI_index.Rmd) verbatim in R
and compare its output, column by column, with the released SPI_index.csv and with this package's Python
reconstruction (results/e2e_reconstruction_full_panel.csv).
Usage: python scripts/r_dynamic_check.py <package root> <output dir>   (needs Rscript with dplyr, zoo, readr)"""
import sys, os, subprocess, json
import pandas as pd, numpy as np
ROOT, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
P = os.path.join(ROOT, "raw_pinned"); here = os.path.dirname(os.path.abspath(__file__))
rscript = os.path.join(OUT, "run_official_index_chunks.R"); rout = os.path.join(OUT, "r_index_output.csv")
subprocess.run([sys.executable, "-I", os.path.join(here, "make_r_check.py"), os.path.join(P, "02-SPI_index.Rmd"), os.path.join(P, "SPI_data.csv"), rout, rscript], check=True)
subprocess.run(["Rscript", rscript], check=True, capture_output=True)
ver = subprocess.run(["Rscript", "-e", 'cat(R.version.string, "dplyr", as.character(packageVersion("dplyr")), "zoo", as.character(packageVersion("zoo")), "readr", as.character(packageVersion("readr")))'], capture_output=True, text=True).stdout
R = pd.read_csv(rout); O = pd.read_csv(os.path.join(P, "SPI_index.csv")); E = pd.read_csv(os.path.join(ROOT, "results", "e2e_reconstruction_full_panel.csv"))
E = E.rename(columns={c: c.replace("RECON_", "") for c in E.columns})
KEY = ["iso3c", "date"]; TOL = 1e-9; rows = []
for name, other in [("R_vs_released_file", O), ("R_vs_python_reconstruction", E)]:
    cols = [c for c in R.columns if c.startswith("SPI") and c in other.columns]
    m = R[KEY + cols].merge(other[KEY + cols], on=KEY, suffixes=("_r", "_o"), validate="1:1")
    for c in cols:
        a, b = m[c + "_r"], m[c + "_o"]; both = a.notna() & b.notna()
        rows.append(dict(comparison=name, field=c, n_rows=len(m), n_compared=int(both.sum()), n_match=int(((a - b).abs()[both] <= TOL).sum()),
                         n_missingness_mismatch=int((a.isna() != b.isna()).sum()), max_abs_diff=float((a - b).abs()[both].max()) if both.any() else 0.0))
S = pd.DataFrame(rows); S["all_match"] = (S.n_match == S.n_compared) & (S.n_missingness_mismatch == 0)
S.to_csv(os.path.join(OUT, "r_dynamic_check_summary.csv"), index=False)
res = S.groupby("comparison").agg(fields=("field", "count"), cells=("n_compared", "sum"), all_match=("all_match", "all"), max_abs_diff=("max_abs_diff", "max")).reset_index()
info = dict(r_version=ver.strip(), results=res.to_dict("records")); json.dump(info, open(os.path.join(OUT, "r_dynamic_check.json"), "w"), indent=1)
print(json.dumps(info, indent=1))
