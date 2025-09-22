#!/usr/bin/env python3
"""Create a sample database for testing purposes."""

import duckdb
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import random

def create_sample_database():
    """Create a sample AIID database with fake data for testing."""
    
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    db_file = data_dir / "aiid_offline.duckdb"
    
    # Create fake incident data
    incidents_data = []
    harm_types = ["bias", "safety", "privacy", "misinformation", "discrimination", "algorithmic_bias"]
    sectors = ["healthcare", "finance", "education", "employment", "criminal_justice", "social_media"]
    
    start_date = datetime(2020, 1, 1)
    
    for i in range(1, 101):  # 100 fake incidents
        incident_date = start_date + timedelta(days=random.randint(0, 1500))
        incidents_data.append({
            'incident_id': i,
            'title': f'AI Incident #{i}: {random.choice(harm_types).title()} in {random.choice(sectors).title()}',
            'date': incident_date.strftime('%Y-%m-%d'),
            'harm_type': random.choice(harm_types),
            'sector': random.choice(sectors),
            'severity': random.randint(1, 5),
            'description': f'This is a sample description for incident {i} involving {random.choice(harm_types)} in the {random.choice(sectors)} sector.'
        })
    
    # Create fake reports data
    reports_data = []
    for i in range(1, 101):
        report_date = datetime.strptime(incidents_data[i-1]['date'], '%Y-%m-%d') + timedelta(days=random.randint(1, 30))
        reports_data.append({
            'incident_id': i,
            'submitter': f'Researcher_{random.randint(1, 20)}',
            'report_date': report_date.strftime('%Y-%m-%d')
        })
    
    # Create fake entities data
    entities_data = []
    entities = ['TechCorp', 'AI Systems Inc', 'DataMine Ltd', 'Algorithm Solutions', 'ML Dynamics', 'Neural Networks Co']
    for i in range(1, 101):
        if random.random() > 0.3:  # 70% of incidents have associated entities
            entities_data.append({
                'incident_id': i,
                'entity_name': random.choice(entities)
            })
    
    # Connect to DuckDB and create tables
    con = duckdb.connect(str(db_file))
    
    # Create incidents table
    incidents_df = pd.DataFrame(incidents_data)
    # Convert date column to proper DATE type
    incidents_df['date'] = pd.to_datetime(incidents_df['date'])
    con.execute("CREATE OR REPLACE TABLE incidents AS SELECT * FROM incidents_df")
    
    # Create reports table
    reports_df = pd.DataFrame(reports_data)
    # Convert report_date column to proper DATE type
    reports_df['report_date'] = pd.to_datetime(reports_df['report_date'])
    con.execute("CREATE OR REPLACE TABLE reports AS SELECT * FROM reports_df")
    
    # Create entities table
    entities_df = pd.DataFrame(entities_data)
    con.execute("CREATE OR REPLACE TABLE entities AS SELECT * FROM entities_df")
    
    # Create unified view
    con.execute("""
        CREATE OR REPLACE VIEW aiid_full AS
        SELECT 
            i.incident_id, 
            i.title, 
            i.date, 
            i.harm_type, 
            i.sector, 
            i.severity,
            i.description, 
            r.submitter, 
            r.report_date, 
            e.entity_name
        FROM incidents i
        LEFT JOIN reports r ON i.incident_id = r.incident_id
        LEFT JOIN entities e ON i.incident_id = e.incident_id
    """)
    
    # Create metadata table
    con.execute("""
        CREATE OR REPLACE TABLE metadata AS
        SELECT 'snapshot_date' AS key, ? AS value
        UNION ALL
        SELECT 'total_incidents', CAST(? AS VARCHAR)
        UNION ALL
        SELECT 'created_at', CAST(? AS VARCHAR)
    """, [datetime.now().strftime('%Y-%m-%d'), len(incidents_data), datetime.now().isoformat()])
    
    con.close()
    
    print(f"✅ Created sample database: {db_file}")
    print(f"📊 Contains {len(incidents_data)} sample incidents")
    print(f"🔧 Test with: just status")


if __name__ == "__main__":
    create_sample_database()