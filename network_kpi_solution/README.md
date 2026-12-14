RECEIPT: DGP1.eyJ2IjoxLCJyIjoiMjMyMDcwIiwibiI6IkFuYW55YSBQcmF2ZWVuIEtvdGlhbiIsInMiOjE3OTcyMjc1NjI5MDksImEiOnsiYTEiOiIyNzI4NzgiLCJhMiI6Ijc1OTczLjkxIiwiYTMiOiIxNyIsImE0IjoiNDIuMDgiLCJhNSI6Ik1IMTA2MC0xLCBNSDEyMDgtMSwgTUg0MjUyLTMsIE1INjE5MS0zLCBNSDg5NTUtMyJ9LCJ0Ijp7ImExIjpbMjAwMzgxMywyMDAzODEzXSwiYTIiOlsyMDEzNTA0LDIxMzE4NDFdLCJhMyI6WzIwMjM4MzcsMjAyMzgzN10sImE0IjpbMjAzNDQwNSwyMDM0NDA1XSwiYTUiOlsyMDcxNjY2LDIwNzE2NjZdfSwiY3IiOm51bGwsImciOjI3NTU5OTB9.dklpzw

# Mobile Network KPI Monitoring

A streaming ingestion and monitoring application for 480 mobile-network cells, using the supplied 48-hour KPI feed, cell catalogue, and maintenance windows.

## What it does

- Reads `kpi_5min.csv` sequentially with Python's `csv.DictReader`; it never calls `pandas.read_csv` on the KPI feed.
- Sends bounded batches to 1 or 4 worker threads for parsing and validation.
- Writes accepted rows to SQLite as they arrive. The primary key `(cell_id, ts)` deduplicates readings; an UPSERT keeps the row with the greatest `ingest_seq`.
- Uses an event-time watermark: a row more than 2 hours behind the greatest timestamp seen so far is rejected as late. This is the practical interpretation possible from the supplied fields: there is no explicit wall-clock arrival timestamp, so lateness is inferred from ingest order and event timestamps.
- Calculates traffic from the running downlink byte counter, treating a negative delta as a counter reset and counting the new reading as traffic. The first reading for each cell contributes zero.
- Detects cell outages from two or more consecutive intervals where `avail_sec == 0`. Missing rows are not outages. Overlapping outages on the same site are merged.
- Marks a site incident as planned only when the complete incident lies inside an approved maintenance window for that site. Maintenance timestamps are India time (UTC+05:30); KPI timestamps are UTC.
- Flags likely sleeping cells using a day-over-day comparison: at least 6 consecutive day-2 intervals with zero traffic and positive availability, where the same cell and time slots on day 1 each carried more than 1 MB.
- Shows incidents, a 480-cell-by-576-interval activity heatmap, and sleeping-cell evidence in Streamlit.

## Run it

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt

python pipeline.py --workers 4
python analyze.py
streamlit run app.py
```

Open the local URL printed by Streamlit. No login is required.

## Benchmark (1 worker vs 4 workers)

Run:

```bash
python benchmark.py
```

Measured on the supplied 18.6 MB CSV in this execution environment, batch size 2,000:

| Workers | Input rows | Unique cell/intervals | Elapsed | Rows/second |
|---:|---:|---:|---:|---:|
| 1 | 278,311 | 272,878 | 4.797 s | 58,014 |
| 4 | 278,311 | 272,878 | 4.559 s | 61,043 |

These are one-run measurements, not a universal performance claim. Re-run on the target machine; CPU, disk, Python version, and SQLite performance will change the result. Four workers are used in the default run. The work is mostly CSV parsing and SQLite writes, so adding threads is not expected to scale linearly.

## Findings from the supplied dataset

- Input: 278,311 KPI rows, 480 catalogue cells, 576 five-minute timestamps (48 hours).
- Duplicate cell/timestamp rows: 5,433 removed by keeping the highest `ingest_seq`; resulting unique readings: 272,878.
- Late rows rejected by the two-hour event-time watermark: 0. Malformed rows: 0.
- Total downlink traffic: **75,973.912 GB** (decimal GB, 1 GB = 1,000,000,000 bytes).
- Daily traffic: 44,224.813 GB on 2026-12-07 and 31,749.099 GB on 2026-12-08.
- Outages: 49 cell-level outage runs merge into 24 site-level incidents: 17 unplanned and 7 planned.
- Five day-2 sleeping-cell suspects:

| Cell | Site | Day-2 UTC window | Duration | Previous-day traffic in matching slots |
|---|---|---|---:|---:|
| MH1060-1 | MH1060 | 03:55–07:00 | 185 min | 7.422 GB |
| MH4252-3 | MH4252 | 04:45–08:10 | 210 min | 32.199 GB |
| MH6191-3 | MH6191 | 06:20–10:00 | 225 min | 12.145 GB |
| MH1208-1 | MH1208 | 09:45–13:10 | 205 min | 28.552 GB |
| MH8955-3 | MH8955 | 11:00–15:05 | 245 min | 23.095 GB |

  Evidence for all five: zero calculated traffic while `avail_sec` remained positive, `rrc_conn` averaged zero, and the same time slots on day 1 carried material traffic. These are suspects, not proof of a hardware fault.

### Data dictionary correction

The PRB utilisation description for vendor scaling is reversed for BRAVO and CHARLIE. The actual data shows:

- ALPHA: percentage values on a 0–100 scale.
- BRAVO: percentage values on a 0–100 scale.
- CHARLIE: ratio values on a 0–1 scale.

The analysis converts CHARLIE's ratio to a percentage for consistent dashboard display. This correction is based on the observed distribution in `kpi_5min.csv`, not the dictionary sentence.

## Important implementation notes / limitations

1. The supplied KPI file has `ingest_seq` but no arrival timestamp. Therefore the 2-hour late-row rule is implemented as an event-time watermark relative to the greatest event timestamp observed in arrival order. If the producer supplies a true arrival timestamp, replace this approximation with `arrival_ts - ts <= 2 hours`.
2. The cell catalogue contains no latitude/longitude. The console therefore shows a logical heatmap of all cells over time, not a geographic street map. Coordinates would be required for a real geographic map.
3. The sleeping-cell rule is deliberately explainable and conservative: same-time previous-day traffic is the baseline. A production detector should use multiple weeks of comparable weekdays, seasonality, and local peer cells.
4. The app uses SQLite as a disk-backed store so the full source CSV is never loaded into memory. The dashboard loads the compact derived heatmap JSON for visualization.
5. No external AI/LLM service is required; the rules are deterministic and auditable.

## What was cut

- No authentication/login, alert delivery, live network socket, or external map tiles.
- No geographic map because the supplied catalogue has no coordinates.
- No machine-learning model: two days of data are insufficient for a defensible seasonal baseline; the sleeping-cell detector uses an explicit day-over-day rule instead.
- No claim that a sleeping-cell suspect is a confirmed hardware failure.

## Repository checklist

- [ ] Replace the receipt placeholder on line 1 with the receipt supplied by the assessment platform.
- [ ] Create a public Git repository and push this project.
- [ ] Commit regularly (the assessment requests at least every 30 minutes).
- [ ] Run the commands above from a clean environment and verify the console opens.
- [ ] Submit the public repository URL and receipt through the assessment form.
