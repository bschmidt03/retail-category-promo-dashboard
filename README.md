# Retail Category & Promotional Performance Dashboard

An interactive analytics dashboard that measures how much markdown and holiday
promotions actually lift sales, department by department, across 45 retail
stores and three years of weekly sales history. It merges store, weekly-sales,
and macroeconomic/markdown data into a single clean dataset, then surfaces the
kind of question a category manager or promotions analyst at a CPG supplier
asks every planning cycle: *which departments respond to promotion, and which
ones are we discounting for nothing?* The dashboard answers it with a
promotional-lift calculation, ranked charts, and auto-generated plain-English
recommendations per department.

## Why I built this

I currently drive for an Amazon DSP, which means I spend my days inside the
retail supply chain -- watching what moves, what doesn't, and how promotional
timing and inventory planning play out in the real world. I'm transitioning
into business analytics, and Northwest Arkansas is Walmart supplier country:
the companies here live and die by category performance and promotional ROI
data like this. I built this project to prove I can take a raw, messy retail
dataset and turn it into the kind of decision-support tool a Walmart supplier's
analytics team would actually use -- not just a chart, but a recommendation.

## Screenshots

![Dashboard overview -- KPIs, weekly sales trend, and promotional lift charts](screenshots/dashboard_full.png)

![Multi-department trend comparison](screenshots/dept_comparison.png)

![Store filtering and the full department lift table](screenshots/store_filter_and_tables.png)

A short demo GIF can go in `screenshots/` too -- record a quick pass through
the filters and drop it in alongside the screenshots above.

## What this demonstrates

- **Data pipeline building** -- merging three separate source files (weekly
  sales, store attributes, macro/markdown features) on different keys, cleaning
  nulls and duplicate columns, and validating the result into one analysis-ready
  table (`data.py`).
- **Promotional lift analysis** -- a from-scratch metric comparing average
  weekly sales during markdown-active or holiday weeks against all other weeks,
  computed per department, with thresholds to exclude departments too thin in
  data to trust.
- **Dashboard design** -- sidebar filtering, KPI summary tiles, trend and
  ranked-comparison charts, and a discoverable data table, built with a
  consistent, colorblind-aware color system rather than default chart colors.
- **Translating data into business recommendations** -- every department's
  lift number is turned into a plain-English insight ("Dept 99 shows a 237%
  lift during markdown/holiday weeks -- prioritize promo timing and inventory
  here") instead of leaving the reader to interpret a raw percentage.

## Setup

```bash
# 1. Clone the repo
git clone <your-repo-url>
cd retail-category-promo-dashboard

# 2. Install dependencies (a virtualenv is recommended)
pip install -r requirements.txt

# 3. Get the data (see "Data" below), then place train.csv, features.csv,
#    and stores.csv in the data/ folder

# 4. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. Use the sidebar to filter by store,
department, and date range.

## Data

This project uses the Kaggle **[Walmart Recruiting - Store Sales
Forecasting](https://www.kaggle.com/competitions/walmart-recruiting-store-sales-forecasting)**
dataset: `train.csv` (weekly sales by store/department), `features.csv`
(temperature, fuel price, CPI, unemployment, and MarkDown1-5 promotional
markdown data by store/week), and `stores.csv` (store type and size).

The raw CSVs aren't committed to this repo (see `.gitignore`) since Kaggle's
competition rules restrict redistributing the data outside the platform, and
`train.csv` alone is ~13 MB. To get them:

1. Accept the competition rules at the link above (required before download,
   even though the competition itself is long closed).
2. Download via the Kaggle CLI: `kaggle competitions download -c walmart-recruiting-store-sales-forecasting`
   -- or download `train.csv.zip`, `features.csv.zip`, and `stores.csv` manually
   from the competition's Data tab.
3. Unzip and place `train.csv`, `features.csv`, and `stores.csv` in `data/`.

## Tech stack

- **Python 3.13**
- **pandas** -- data loading, merging, cleaning, and the promotional-lift calculation
- **Streamlit** -- dashboard UI and filtering
- **Plotly** -- interactive charts
- **NumPy**

## Project structure

```
.
├── app.py              # Streamlit UI: filters, KPIs, charts, insights
├── data.py             # Data loading, merging, cleaning, lift analysis (no UI code)
├── requirements.txt
├── data/                # train.csv, features.csv, stores.csv (not committed -- see Data)
└── screenshots/
```
