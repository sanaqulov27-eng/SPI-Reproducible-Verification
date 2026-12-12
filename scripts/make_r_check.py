"""Build an R script that executes the official index_weights and index chunks of the pinned
02-SPI_index.Rmd verbatim (only the OECD API lookup, used by a non-evaluated alternative chunk, is removed)."""
import sys, re
rmd, data_csv, out_csv, out_r = sys.argv[1:5]
L = open(rmd, encoding="utf8").read().split("\n")
def chunk(name):
    s = next(i for i, l in enumerate(L) if l.startswith("```{r " + name + "}"))
    e = next(i for i in range(s + 1, len(L)) if L[i].startswith("```"))
    return s + 1, e  # 0-based [s, e) body, i.e. file lines s+1..e
w0, w1 = chunk("index_weights"); i0, i1 = chunk("index")
body = L[i0:i1]
# drop the OECD country API query block (first statement(s) of chunk; only used by eval=FALSE chunk)
txt = "\n".join(body)
txt = re.sub(r"#get a list of oecd countries.*?oecd_country_df <- oecd_country_query\[\[2\]\] %>%\s*as_tibble\(\)", "# [removed: OECD API lookup, unused by the evaluated index]", txt, flags=re.S)
hdr = f'''suppressPackageStartupMessages({{library(dplyr); library(zoo); library(readr)}})
# Executes lines {w0+1}-{w1} (index_weights) and {i0+1}-{i1} (index) of the pinned 02-SPI_index.Rmd verbatim.
end_date <- 2024
spi_df_final <- read_csv("{data_csv}", show_col_types = FALSE) %>% mutate(income = income_level, weights = 1)
'''
r = hdr + "\n".join(L[w0:w1]) + "\n" + txt + f'\nwrite_csv(ungroup(spi_index_df) %>% select(iso3c, date, starts_with("SPI")), "{out_csv}", na = "NA")\ncat("rows", nrow(spi_index_df), "\\n")\n'
open(out_r, "w").write(r)
print("weights lines", w0 + 1, w1, "index lines", i0 + 1, i1)
