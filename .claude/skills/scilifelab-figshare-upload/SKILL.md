---
name: scilifelab-figshare-upload
description: >
  Use when preparing, uploading or updating a dataset in the SciLifeLab Data Repository (Figshare at figshare.scilifelab.se):
  deciding the item layout, writing README.txt and MANIFEST.txt, staging files from an HPC cluster, converting tables to Parquet,
  reserving DOIs, uploading with the Figshare API instead of the browser, or answering reviewer comments.
  Also for any Figshare item, collection or DOI question for the user's research data.
---

# SciLifeLab Data Repository (Figshare): how we upload datasets

Worked out on the LMO metatranscriptome data (six items, one collection, about 30 GB).
Read the instructions again each time; they change: https://www.scilifelab.se/data-ai/repository/submission/ and https://www.scilifelab.se/data-ai/repository/review/ (reviewer checklist).

## Decisions to take with the user before staging

- **What is the data, and what is reproducible?** Don't upload what a public source holds or a script rebuilds; upload the script, the manifest and checksums instead.
  User-provided inputs that no public source holds are uploaded in their own item.
- **Item layout.** One item per run or output set, plus one item for shared inputs or annotation that several runs use.
  Separate items when filtering or parameters differ, so each says clearly what it is.
  Figshare file lists are flat (no folders): use `tar` or `zip` for directories.
- **Formats.** Tables as TSV.gz and Parquet (CLAUDE.md rule: ask before building Parquet).
  Skip very large derived files that a script regenerates (say so in "Not included").
- **Licence.** CC BY 4.0 unless there is a reason; the repository offers CC0, CC BY variants, MIT, GPL, Apache, BSD-3, Restricted Access.
- **Authors, ORCIDs, funding, publication.** Ask; funding differs per sample period and per run, and shared items list each.
- **Sequence reads belong in ENA.** Ask whether they are submitted; never write accession numbers until they exist.
  Say "not yet deposited at ENA" in the README and leave accession columns empty.
- **Privacy.** Scan staged text for e-mail addresses.
  Cluster paths (`/cfs/.../<user>/...`) in configs and logs: ask once, the user decided "fine" for the LMO data.
- **Collection.** Collections can hold private items and get their own DOI.
  The user creates it after the items exist; READMEs then lack its DOI unless it is reserved first. Ask the order.

## What the reviewers check (from the review page)

README with DOI, description, authors, licence and date of last update; MANIFEST listing every uploaded file (not itself);
title without underscores, bold or file extensions; at least three keywords, abbreviations explained in the description;
item type; depositor ORCID connected; funding linked; licence suits the type; publisher = research principal for datasets
(the university); contact e-mail is institutional, never private; "Contains Human Data Information" answered; no `.DS_Store`, `__MACOSX`, `._*` in zips.
Review takes about a week; unanswered comments for five weeks return the item as "declined".
Published files cannot be altered; changing files or an embargo sends the item back to review.

## Files in every item

- `README.txt` (plain text; Markdown inside is fine), `MANIFEST.txt`, `md5sums.txt`.
  The user's example for the manifest: `name [size]` per line, sizes in KiB/MiB/GiB, byte order, every file except itself.
  The README is a file of its own, not inside an archive.
- An item holding pipeline run output also includes the run's MultiQC report (`multiqc_report.html`), as a file of its own.
- README content: title; what the item holds; authors with ORCID; own DOI; `Last updated: YYYY-MM-DD`; funding; the other items with DOIs; run or method record (versions, commit, parameters, launches);
  a table of every file and table with rows and columns; samples; "Not included"; licence; what is unknown (database versions not recorded, and so on).
  One sentence per line.
- `md5sums.txt` lists everything except itself and `MANIFEST.txt` (each cannot contain the other's checksum).
- Run `scripts/refresh_item.sh ITEM_DIR` after every edit of any file in the item, README included. It rewrites both files and verifies.
  Hidden files (`.README.txt.swp`) are skipped; check the directory has none that matter.
- Sample tables: join the pipeline's sample names to the lab's sample table; ship a `samples.tsv` with the name used in the tables and the lab's name side by side.
  Don't rewrite names inside result tables unless asked; document renames.

## Workflow

1. **Create each item in the web form** with one small placeholder file (Figshare needs a file to create it), then **reserve the DOI** ("Manage persistent identifiers").
   Collect the DOIs in one `dois.txt`.
2. **Write READMEs with all DOIs** before uploading data. The reserved DOI is the base DOI and always points to the latest version.
3. **One canonical staging directory.** Syncing a second copy over it once overwrote edits.
   If staging is on the cluster, use symlinks to the big existing files and build the rest there; the upload script follows symlinks.
4. **Parquet:** `scripts/tsv_to_parquet.py` (DuckDB in a conda env, run through sbatch).
   It keeps `sample` as text, turns `NA` into NULL, disables quote handling and compares row counts with the TSV.
   Slurm's shared partition gave about 0.9 GB per core: the first job died by OOM because DuckDB's `memory_limit` exceeded the allocation.
   Ask for `-n 32` (28 GB) and set `--memory 20GB`.
5. **Upload with the API script, not the browser** (browser uploads of large files fail, and it cannot resume).
   Token: Account, Applications, personal token. Keep it in `~/.config/figshare/token` (mode 600), which the script reads when `FIGSHARE_TOKEN` is not set; never paste it in chat or put it in a project.
   The cluster login nodes reach `api.figshare.com`, so run the script where the files are.
   ```
   scripts/upload_missing.py ITEM_ID DIR              # dry run: ok / missing / differs / pending / remote only
   scripts/upload_missing.py ITEM_ID DIR --go         # upload missing files
   scripts/upload_missing.py ITEM_ID DIR --go --replace   # also delete and redo "created" or changed files
   ```
   The item ID is the number at the end of the reserved DOI (`10.17044/scilifelab.<ID>`); the script prints the title first.
   It uploads one file at a time with retries, never publishes, never touches remote-only files.
6. **Final dry run per item** must say `missing 0, differs 0, pending 0`.
7. **Fill in the form** (title, authors, categories, at least three keywords, description, licence, publisher, contact e-mail, human data flag, funding, related materials), then "Submit for review".

## Giving students access while items are embargoed

An embargoed item (`embargo_type: file`) lists no files in the public API, even with a private link (`articles/<id>?private_link=<token>` gives metadata and an empty file list), and `figshare.com/s/<token>` is a JavaScript page that scripts cannot read.
A file can still be fetched, with the numeric file id:

```
curl -L -o NAME "https://ndownloader.figshare.com/files/<id>?private_link=<token>"
```

Use the host `ndownloader.figshare.com`: `figshare.com/ndownloader/...` answers HTTP 202 with an AWS WAF challenge.
It redirects to a presigned S3 URL that expires after 10 s, so let `curl -L` follow it at once.
Checked 2026-12-21: a 1.9 MiB Parquet file from an embargoed item matched its md5.

The ids are not secret, the private-link token is.
Generate the id list after the last upload or replace (a replaced file gets a new id):

```
scripts/upload_missing.py --list-ids ITEM_ID > itemN.tsv    # item, name, id, size, md5, status
```

Keep one TSV per item, and the link tokens, in a private repository that students are invited to when the data for their project is chosen.
The token stays in one variable per item at the top of the project's `data/Makefile`, so replacing it with the DOI after publication is one edit.
Once the embargo ends, the API lists files, ids and md5s without any link, and the TSVs are no longer needed.
Prefer `.parquet` over `.tsv.gz` where both exist, and verify each download against the md5.

## Gotchas that cost time

- Status `created` = upload started, not completed. Its MD5 and size are the ones the client declared, so they match even for half-sent files; only `available` is finished.
  `moving_to_final` is probably a brief post-upload state: the script leaves any other status alone (`PENDING`).
- Same-named files in sibling items (`pipeline_info.tar`) were mixed up once in the browser; the dry run's size and MD5 showed it.
- Never edit a local file while the upload runs: the script computes all MD5s at the start.
- Do not run two uploads, or an upload and a browser upload, against one item.
- Editors with open buffers (gvim) overwrite changes made by others: close or `:e!` before and after.
- `ls`-based manifests include editor swap files: the scripts skip dotfiles.
- The upload scripts of SciLifeLab (github.com/ScilifelabDataCentre/SciLifeLab-Data-Repository-API-examples) use `https://api.figshare.com/v2/`; the token selects the SciLifeLab repository.
- Replacing files of a published item (v1, embargoed) or of an item in review with `upload_missing.py --go --replace` works; the item then has to be submitted for review again (user's report, 2026-12-21).
  Update all READMEs and checksum files first so the items go to review only once.
- Keep API calls few: the script makes about two read calls per item plus the uploads.

## Pattern for reproducible derived data without storing inputs

When inputs are public (genomes from NCBI): upload a manifest with one row per input (source, file, MD5, tool version, arguments, fixed identifiers, a check value of the result),
a script that rebuilds one output and compares it with the check value, the conda environments, and the annotation tables.
Pin tool versions per row, fix identifiers (locus tags) explicitly rather than rely on a tool's default, record drift of public files (changed or removed since the run) and say what is lost.
Validate the claim on a stratified sample (here 60 of 40,279) and report the failures in the README.
