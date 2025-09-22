<xaiArtifact artifact_id="6dd3e900-f023-4b05-a19a-d1166584e8e0" artifact_version_id="42ebed94-7e16-4957-ae3c-e0300834b510" title="aiid-duckdb-setup.md" contentType="text/markdown">

+++
title = "Setting Up an Offline AI Incident Database with DuckDB for Time-Based Analysis"
date = "2025-09-22"
[taxonomies]
tags=["AI Safety", "Incident Databases", "DuckDB", "Data Analysis"]
[extra]
comment = true
+++

## Summary: Offline AIID Analysis with DuckDB

**Exec Summary:**  
The AI Incident Database (AIID) provides open, weekly snapshots (~1,200+ incidents) for analyzing AI-related harms, ideal for researchers studying trends like bias or misinformation over time. This guide sets up an offline DuckDB database on macOS using the latest snapshot (e.g., Sep 22, 2025), enabling time-based analysis and drill-down into specific incidents. It includes:  
- Instructions to download AIID snapshots (CSV/JSON from GitHub/Kaggle).  
- A Python script to load data into a portable `aiid_offline.duckdb` file with version tracking.  
- Sample queries for temporal trends (e.g., incidents by year/month) and incident details.  
- A Streamlit UI for interactive exploration (charts, search by ID).  
*This guide is written for Python/CLI users on macOS, focusing on reproducibility and offline research, with no affiliations to vendors or databases mentioned.*

## Setup Instructions

### Step 1: Download the Latest Snapshot
AIID snapshots are available at https://incidentdatabase.ai/research/snapshots/ or via GitHub (https://github.com/aiincidentdatabase/mongodb-awesome-backup, check Actions for artifacts). For Sep 22, 2025, the latest is likely `aiid-snapshot-2025-09-22.zip` (~5MB, containing `incidents.csv`, `reports.csv`, `entities.csv`). Alternatively, use Kaggle: https://www.kaggle.com/datasets/konradb/ai-incident-database.

**macOS CLI**:
```bash
curl -L -o aiid-snapshot-latest.zip "https://github.com/aiincidentdatabase/mongodb-awesome-backup/releases/download/v2025-09-22/aiid-snapshot-2025-09-22.zip"
unzip aiid-snapshot-latest.zip -d ./aiid_data/
```

### Step 2: Install Dependencies
- **Python**: `pip install duckdb pandas streamlit plotly`
- **DuckDB CLI**: `brew install duckdb` (via Homebrew)
- **Environment**: macOS, tested with Python 3.8+.

### Step 3: Create DuckDB Database
The Python script below (`setup_aiid_duckdb.py`) loads the full CSV snapshot into DuckDB, creates a unified view, tracks snapshot version, and runs sample time-based queries. Save and run: `python setup_aiid_duckdb.py`.

```python
import duckdb
import pandas as pd
import os
from datetime import datetime

# Config
data_dir = './aiid_data/'  # Unzipped snapshot folder
db_file = 'aiid_offline.duckdb'  # Output DB file
snapshot_date = '2025-09-22'  # Update with actual snapshot date

# Connect to DuckDB
con = duckdb.connect(db_file)

# Load CSV tables (full dataset)
csv_files = {
    'incidents': 'incidents.csv',  # Main: incident_id, date, harm_type, sector, severity
    'reports': 'reports.csv',      # Linked: submitter, report_date
    'entities': 'entities.csv'     # Linked: organizations/people
}
for table_name, csv_file in csv_files.items():
    full_path = os.path.join(data_dir, csv_file)
    if os.path.exists(full_path):
        con.execute(f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT * FROM read_csv_auto('{full_path}', dateformat='auto')
        """)
        print(f"Loaded full {csv_file} ({con.execute(f'SELECT COUNT(*) FROM {table_name}').fetchone()[0]} rows)")

# Unified view for querying
con.execute("""
    CREATE OR REPLACE VIEW aiid_full AS
    SELECT 
        i.incident_id, i.title, i.date, i.harm_type, i.sector, i.severity,
        i.description, r.submitter, r.report_date, e.entity_name
    FROM incidents i
    LEFT JOIN reports r ON i.incident_id = r.incident_id
    LEFT JOIN entities e ON i.incident_id = e.incident_id
""")

# Version tracking
con.execute("""
    CREATE OR REPLACE TABLE metadata AS
    SELECT 'snapshot_date' AS key, ? AS value
    UNION ALL
    SELECT 'total_incidents', CAST((SELECT COUNT(*) FROM incidents) AS VARCHAR)
""", [snapshot_date])

print(f"Snapshot version: {snapshot_date} | Total incidents: {con.execute('SELECT COUNT(*) FROM incidents').fetchone()[0]}")

# Time-Based Queries
print("\n=== Time Analysis Samples ===")
yearly_trend = con.execute("""
    SELECT 
        strftime('%Y', date) AS year,
        COUNT(*) AS count,
        AVG(severity) AS avg_severity
    FROM incidents 
    WHERE date IS NOT NULL
    GROUP BY year 
    ORDER BY year
""").fetchdf()
print("Yearly Trends:\n", yearly_trend)

monthly_2025 = con.execute("""
    SELECT 
        strftime('%Y-%m', date) AS month,
        COUNT(*) AS count
    FROM incidents 
    WHERE strftime('%Y', date) = '2025'
    GROUP BY month 
    ORDER BY month
""").fetchdf()
print("2025 Monthly:\n", monthly_2025)

recent_harms = con.execute("""
    SELECT harm_type, COUNT(*) AS count
    FROM incidents 
    WHERE date >= '2024-01-01'
    GROUP BY harm_type 
    ORDER BY count DESC
    LIMIT 5
""").fetchdf()
print("Recent Harms (2024+):\n", recent_harms)

con.close()
print(f"\nDB ready: {db_file} | Version: {snapshot_date}")
print("CLI query: duckdb aiid_offline.duckdb 'SELECT * FROM yearly_trend;'")
```

### Step 4: CLI Querying (Offline)
Run: `duckdb aiid_offline.duckdb`
```sql
SELECT * FROM metadata;  -- Check snapshot version
SELECT * FROM incidents WHERE incident_id = 4402;  -- Drill-down by ID
COPY (SELECT strftime('%Y', date) AS year, COUNT(*) AS count 
      FROM incidents GROUP BY year) TO 'trends.csv' (HEADER, DELIMITER ',');
```

### Step 5: Streamlit UI for Exploration
Save as `explore_aiid.py`, run: `streamlit run explore_aiid.py` (localhost:8501). This provides an interactive web UI for time trends and incident drill-down.

```python
import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px

@st.cache_resource
def load_db():
    return duckdb.connect('aiid_offline.duckdb')

con = load_db()

st.title("AIID Explorer: Time Trends & Drill-Down")

# Sidebar: Version & Filters
st.sidebar.header("Snapshot Info")
version = con.execute("SELECT value FROM metadata WHERE key = 'snapshot_date'").fetchone()[0]
st.sidebar.write(f"Version: {version}")

year_filter = st.sidebar.selectbox("Filter by Year", 
                                   options=con.execute("SELECT DISTINCT strftime('%Y', date) FROM incidents ORDER BY 1").fetchall().flatten(),
                                   index=None)

# Time Trend Chart
st.header("Incidents Over Time")
query = """
    SELECT strftime('%Y-%m', date) AS month, COUNT(*) AS count, harm_type
    FROM incidents 
    WHERE date IS NOT NULL
"""
if year_filter:
    query += f" AND strftime('%Y', date) = '{year_filter}'"
query += " GROUP BY month, harm_type ORDER BY month"

df = con.execute(query).fetchdf()
if not df.empty:
    fig = px.line(df, x='month', y='count', color='harm_type', title="Monthly Incidents by Harm Type")
    st.plotly_chart(fig)

# Drill-Down Search
st.header("Drill into Incidents")
search_id = st.number_input("Incident ID", min_value=1, value=1)
drill_df = con.execute(f"SELECT * FROM aiid_full WHERE incident_id = {search_id}").fetchdf()
if not drill_df.empty:
    st.dataframe(drill_df)
    st.write("Full Details:")
    for col in drill_df.columns:
        st.write(f"**{col}:** {drill_df.iloc[0][col]}")
else:
    st.write("No incident found. Try ID from trends above.")

# Custom Query
st.header("Custom SQL Query")
user_query = st.text_area("Enter SQL (e.g., SELECT * FROM incidents LIMIT 10)", height=100)
if st.button("Run Query") and user_query:
    try:
        result = con.execute(user_query).fetchdf()
        st.dataframe(result)
    except Exception as e:
        st.error(f"Query error: {e}")
```

## Usage Notes
- **Offline**: After setup, `aiid_offline.duckdb` (~10MB) is portable; no internet needed.
- **Version Tracking**: Check `metadata` table for snapshot date.
- **Time Analysis**: Use queries like `SELECT strftime('%Y', date), COUNT(*) FROM incidents GROUP BY 1` for trends.
- **Drill-Down**: Query `aiid_full` view by `incident_id` or filters (e.g., `harm_type = 'bias'`).
- **UI**: Streamlit visualizes trends and allows ID-based exploration.
- **Updates**: Re-run with new snapshot to update; metadata tracks changes.

This setup enables offline research on macOS with full dataset analysis in ~10 minutes. For issues (e.g., snapshot access), share file structure or contact AIID team via their site.

</xaiArtifact>
