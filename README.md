# Web Traffic Analytics

Analysis of how visitors move through a website and where they leave.

## Question
Which pages and sources drive traffic, where do visitors drop off in the main journey
(home > product > cart > checkout), and how do mobile and desktop visitors differ?

## Data
- `web_sessions.csv`, `page_views.csv` (task Project files) - place them in `data/`
- Month analysed: **<YYYY-MM, e.g. 2024-03>**, date range **<start> to <end>**
- Source: <Project files / GA demo account / Kaggle link>

## How to run
```bash
pip install -r requirements.txt
python analysis.py --month YYYY-MM
```
Outputs are written to `outputs/` (metrics, top pages, top sources, journey, device comparison, charts, summary.md).

If your columns are named differently, edit `CANDIDATES` / `STAGES` at the top of `analysis.py`.

## Key results (<date range>)
| Metric | Value |
|---|---|
| Users | |
| Sessions | |
| Page views | |
| Avg engagement time | |
| Engagement rate | |

Top 5 pages, top 3 sources, biggest drop-off step, mobile vs desktop: see `outputs/` and the report.

## Report
Google Docs (view access): <paste link>

## Repository structure
```
analysis.py            analysis + chart generation
requirements.txt
data/                  input CSVs (add yours; remove if the data is large or private)
outputs/               tables and charts
report/REPORT.md       text of the report
```
