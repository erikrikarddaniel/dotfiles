#!/usr/bin/env python3
"""Convert gzipped TSV tables to Parquet with DuckDB and check the row counts.

Usage: tsv_to_parquet.py [--threads N] [--memory 20GB] FILE.tsv.gz ...
Writes FILE.parquet next to each input, skips existing outputs.
"NA" becomes NULL; "sample" stays text; quote characters are not special.
Keep --memory below the Slurm allocation (the shared partition gives about 0.9 GB per core).
"""
import gzip, os, subprocess, sys
import duckdb

args = sys.argv[1:]
threads = int(args[args.index("--threads") + 1]) if "--threads" in args else 4
memory = args[args.index("--memory") + 1] if "--memory" in args else "20GB"
files = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--threads", "--memory"))]

con = duckdb.connect()
con.execute(f"SET threads TO {threads}; SET memory_limit='{memory}'; SET preserve_insertion_order=false")
for tsv in files:
    pq = tsv[: -len(".tsv.gz")] + ".parquet"
    if os.path.exists(pq):
        continue
    with gzip.open(tsv, "rt") as f:
        header = f.readline().rstrip("\n").split("\t")
    types = ", types={'sample': 'VARCHAR'}" if "sample" in header else ""
    tmp = pq + ".tmp"
    con.execute(f"""COPY (SELECT * FROM read_csv('{tsv}', delim='\t', header=true, quote='', nullstr='NA',
        sample_size=-1{types})) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 1000000)""")
    n_pq = con.execute(f"SELECT count(*) FROM read_parquet('{tmp}')").fetchone()[0]
    n_tsv = int(subprocess.check_output(f"zcat '{tsv}' | wc -l", shell=True)) - 1
    if n_pq != n_tsv:
        sys.exit(f"{tsv}: {n_tsv} TSV rows but {n_pq} Parquet rows")
    os.rename(tmp, pq)
    print(f"{os.path.basename(pq)}: {n_pq} rows", flush=True)
