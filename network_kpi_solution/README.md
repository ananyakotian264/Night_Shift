RECEIPT: DGP1.eyJ2IjoxLCJyIjoiMjMyMDcwIiwibiI6IkFuYW55YSBQcmF2ZWVuIEtvdGlhbiIsInMiOjE3OTcyMjc1NjI5MDksImEiOnsiYTEiOiIyNzI4NzgiLCJhMiI6Ijc1OTczLjkxIiwiYTMiOiIxNyIsImE0IjoiNDIuMDgiLCJhNSI6Ik1IMTA2MC0xLCBNSDEyMDgtMSwgTUg0MjUyLTMsIE1INjE5MS0zLCBNSDg5NTUtMyIsImE2IjoiNzUsOTc2Ljg5IiwiYTciOiIxMyJ9LCJ0Ijp7ImExIjpbMjAwMzgxMywyMDAzODEzXSwiYTIiOlsyMDEzNTA0LDIxMzE4NDFdLCJhMyI6WzIwMjM4MzcsMjAyMzgzN10sImE0IjpbMjAzNDQwNSwyMDM0NDA1XSwiYTUiOlsyMDcxNjY2LDIwNzE2NjZdLCJhNiI6WzQzNDQ1MTgsNDM0NDUxOF0sImE3IjpbNDM3MDc2NSw0MzcwNzY1XX0sImNyIjo0MTI4MTA4LCJnIjoxMTE3OTMyNH0.1iz7o9f


# Night_Shift — Mobile Network KPI Monitoring & Incident Detection

A lightweight network monitoring and analytics platform that processes 48 hours of mobile network performance data and helps identify outages, traffic patterns, and potentially sleeping cells across 480 network cells.

Built as part of the DigiPlus IT Campus Assessment.

**Repository:** https://github.com/ananyakotian264/Night_Shift

**Live Link:** https://night-shift-noc.onrender.com/

---

## 1. Project Overview

Night_Shift is designed to simulate the work of a mobile network operations team during a night shift.

The network contains 480 cells, with each cell generating performance readings at five-minute intervals. Over a 48-hour monitoring window, this produces a large stream of KPI records that must be processed, cleaned, and analysed.

The objective is to turn these raw readings into useful operational information:

- How much traffic did the network carry?
- Which sites experienced outages?
- Which incidents were planned and which were unplanned?
- Which cells appear available but are not carrying traffic?
- How did the network behave over the monitoring period?

The application combines a Python data-processing pipeline with a web-based dashboard to make these findings easier to understand.

## 2. Key Features

### Data Processing Pipeline

- Reads `kpi_5min.csv` incrementally, row by row.
- Uses multiple workers for parallel processing.
- Handles duplicate readings using the highest `ingest_seq`.
- Handles late-arriving readings according to the assessment rules.
- Calculates traffic from cumulative downlink counters.
- Stores processed information for analysis.

### Incident Detection

- Identifies cells that are down using `avail_sec`.
- Detects consecutive downtime intervals.
- Groups overlapping incidents at the same site.
- Distinguishes planned maintenance incidents from unplanned incidents.
- Supports the updated three-consecutive-interval incident rule.

### Sleeping Cell Detection

Identifies cells that report availability but show unusually low or zero traffic during periods when they would normally be active.

Suspects are evaluated using historical traffic and supporting KPI evidence rather than availability alone.

### Web Dashboard

The custom dark-themed Network Operations Centre dashboard provides:

- Network traffic overview.
- Planned and unplanned incident statistics.
- Traffic throughput visualisation.
- Interactive incident register.
- Cell activity heatmap.
- Sleeping-cell investigation panel.
- Vendor-related KPI insights.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Data processing | Pandas |
| Parallel processing | Python multiprocessing / workers |
| Data storage | SQLite |
| Backend API | Flask |
| Frontend | HTML5, CSS3, JavaScript |
| Charts | Chart.js |
| Version control | Git and GitHub |

## 4. Project Structure

```text
Night_Shift/
│
├── data/
│   ├── kpi_5min.csv
│   ├── kpi_late.csv
│   ├── cells.csv
│   └── maintenance.csv
│
├── output/
│   ├── network.db
│   ├── summary.json
│   ├── incidents.json
│   ├── sleeping_cells.json
│   └── heatmap.json
│
├── web/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── pipeline.py
├── analyze.py
├── apply_change.py
├── benchmark.py
├── server.py
├── app.py
├── requirements.txt
└── README.md
```

## 5. Installation and Setup

### Prerequisites

- Python 3.10 or later.
- Git.
- pip.
- A modern web browser.

### Step 1: Clone the repository

```bash
git clone https://github.com/ananyakotian264/Night_Shift.git
cd Night_Shift
```

### Step 2: Create a virtual environment

Windows:

```powershell
python -m venv venv
venv\Scripts\activate
```

Linux / macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Add the assessment datasets

Place the supplied CSV files inside the `data/` directory.

The application expects:

- `kpi_5min.csv` — original KPI readings.
- `cells.csv` — cell metadata.
- `maintenance.csv` — approved maintenance windows.
- `kpi_late.csv` — additional late-arriving readings supplied in the change request.

### Step 5: Run the processing pipeline

```bash
python pipeline.py --workers 4
```

The pipeline processes the input feed using four workers and stores the processed data.

### Step 6: Generate analytics

```bash
python analyze.py
```

This generates the summary, incident, sleeping-cell and heatmap outputs.

### Step 7: Apply the change request (when required)

After processing the original dataset, run:

```bash
python apply_change.py
python analyze.py
```

This incorporates the additional late-arriving records and recalculates the results using the revised incident rule.

The existing database is retained so that the original feed does not need to be processed again.

### Step 8: Start the dashboard

```bash
python server.py
```

Open the following address in your browser:

```text
http://127.0.0.1:5000
```

## 6. Data Processing and Business Rules

The implementation follows the assessment's operational rules.

**Duplicate readings:** Only one reading is retained per cell per interval. When duplicates exist, the reading with the highest `ingest_seq` is selected.

**Late readings:** The original feed accepts readings arriving no more than two hours after their interval. The supplied change-request backfill is incorporated separately.

**Traffic calculation:** `dl_bytes_total` is a cumulative counter. Traffic is calculated using the difference between consecutive readings for each cell. If the counter decreases, it is treated as a reset and the current reading is counted as traffic. The first reading contributes zero.

**Cell availability:** A cell is considered down only when `avail_sec` equals zero. A missing reading is not automatically considered an outage.

**Incident detection:** The original rule requires two consecutive down intervals. The change request updates this requirement to three consecutive down intervals.

**Incident classification:** Incidents fully contained within approved maintenance windows are classified as planned. Other incidents are unplanned.

**PRB utilisation:** Empty values are excluded from the average. Vendor-specific units are normalised based on the observed dataset.

## 7. Data Dictionary Finding

One important inconsistency was identified between the supplied data dictionary and the actual dataset.

The dictionary describes the PRB utilisation formats for BRAVO and CHARLIE in the opposite way to what is observed in the data.

The observed values indicate:

- ALPHA provides PRB utilisation as a percentage (0–100).
- BRAVO provides PRB utilisation as a percentage (0–100).
- CHARLIE provides PRB utilisation as a ratio (0–1).

The implementation follows the actual dataset rather than blindly trusting the incorrect dictionary description.

This correction is important because averaging percentages and ratios without normalisation would produce misleading utilisation results.

## 8. Performance Benchmark

The pipeline was designed to support parallel processing. Performance is measured using the same input dataset with one worker and four workers.

| Configuration | Rows processed | Processing time | Throughput |
|---|---:|---:|---:|
| 1 worker | [FILL IN] | [FILL IN] seconds | [FILL IN] rows/sec |
| 4 workers | [FILL IN] | [FILL IN] seconds | [FILL IN] rows/sec |

**Benchmark methodology:**

- Use the same input file for both runs.
- Keep the hardware and environment unchanged.
- Measure the complete processing duration.
- Calculate throughput using:

```text
Rows per second = Total rows processed / Processing time in seconds
```

The figures above must be populated using actual benchmark results from `benchmark.py`. No performance improvement is assumed without measurement.

## 9. Assessment Findings

The original and updated results are generated from the supplied assessment dataset.

The original dashboard showed:

- Total traffic: 75,973.9 GB (before the change request).
- Unplanned site incidents: 17.
- Planned site incidents: 7.
- Sleeping-cell suspects: 5.

The change request introduces late-arriving readings and changes the incident threshold from two to three consecutive down intervals.

The updated results are calculated again using the revised data and rules. The final assessment answers and receipt should be taken from the completed assessment page.

## 10. What Was Cut or Kept Out of Scope

To keep the implementation focused on the assessment requirements, the following were intentionally excluded:

- Live integration with an actual telecom operator.
- Real-time connectivity to physical cell towers.
- Authentication and user-management screens.
- External network-management APIs.
- Predictive machine-learning models.
- Geographical tower mapping without verified location coordinates.
- Cloud deployment and production infrastructure.

The project focuses on reliable data processing, rule-based detection, performance measurement and a clear operational dashboard.

## 11. Design Decisions and Limitations

The dashboard is designed as a monitoring and investigation tool rather than a production telecom management system.

The cell activity heatmap represents activity across time; it is not a geographical map.

Sleeping-cell detection produces suspects for investigation. It does not automatically establish that a cell has failed.

The system also depends on the quality and completeness of the supplied CSV files.

## 12. Future Improvements

Possible extensions include:

- Real-time streaming from network monitoring systems.
- Geographical visualisation of cell towers.
- More advanced anomaly detection.
- Historical comparisons and automated reports.
- Additional network performance indicators.
- Deployment to a cloud environment.

## 13. Author and Repository

**Project:** Night_Shift — Mobile Network KPI Monitoring & Incident Detection

**Assessment:** DigiPlus IT Campus Assessment

**GitHub:** https://github.com/ananyakotian264/Night_Shift

The repository contains the implementation, processing logic, analytics and dashboard source code.

---

*Built with Python, Flask, HTML, CSS and JavaScript.*
