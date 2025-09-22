"""Setup script for AIID DuckDB database using modern Python libraries."""

import duckdb
import pandas as pd
from pathlib import Path
from datetime import datetime
import httpx
from loguru import logger
import zipfile
import sys
from typing import Dict, List, Optional


class AIIDDatabaseSetup:
    """Handles setup and configuration of the AIID DuckDB database."""
    
    def __init__(self, data_dir: Path = Path("data"), db_name: str = "aiid_offline.duckdb"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.db_file = self.data_dir / db_name
        self.snapshot_date = datetime.now().strftime("%Y-%m-%d")
        
        # Configure logging
        logger.remove()  # Remove default handler
        logger.add(
            sys.stderr,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
            level="INFO"
        )
        logger.add(
            self.data_dir / "aiid_setup.log",
            rotation="10 MB",
            retention="7 days",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level="DEBUG"
        )
        
    def download_aiid_snapshot(self, force_download: bool = False) -> bool:
        """Download the latest AIID snapshot from GitHub or Kaggle."""
        snapshot_zip = self.data_dir / "aiid-snapshot-latest.zip"
        
        if snapshot_zip.exists() and not force_download:
            logger.info(f"Snapshot already exists: {snapshot_zip}")
            return True
            
        # Try GitHub first (more recent snapshots)
        github_urls = [
            f"https://github.com/aiincidentdatabase/mongodb-awesome-backup/releases/download/v{self.snapshot_date}/aiid-snapshot-{self.snapshot_date}.zip",
            "https://github.com/aiincidentdatabase/mongodb-awesome-backup/releases/latest/download/aiid-snapshot-latest.zip"
        ]
        
        for url in github_urls:
            try:
                logger.info(f"Attempting to download from: {url}")
                with httpx.Client(timeout=60.0, follow_redirects=True) as client:
                    response = client.get(url)
                    response.raise_for_status()
                    
                    with open(snapshot_zip, 'wb') as f:
                        f.write(response.content)
                    
                    logger.success(f"Downloaded snapshot: {snapshot_zip}")
                    return True
                    
            except httpx.HTTPStatusError as e:
                logger.warning(f"Failed to download from {url}: {e.response.status_code}")
                continue
            except Exception as e:
                logger.warning(f"Error downloading from {url}: {e}")
                continue
        
        logger.error("Failed to download AIID snapshot from all sources")
        return False
    
    def extract_snapshot(self) -> bool:
        """Extract the downloaded snapshot ZIP file."""
        snapshot_zip = self.data_dir / "aiid-snapshot-latest.zip"
        extract_dir = self.data_dir / "extracted"
        
        if not snapshot_zip.exists():
            logger.error(f"Snapshot file not found: {snapshot_zip}")
            return False
            
        try:
            with zipfile.ZipFile(snapshot_zip, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            logger.success(f"Extracted snapshot to: {extract_dir}")
            
            # Move CSV files to data directory root for easier access
            csv_files = list(extract_dir.rglob("*.csv"))
            for csv_file in csv_files:
                destination = self.data_dir / csv_file.name
                csv_file.rename(destination)
                logger.info(f"Moved {csv_file.name} to {destination}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to extract snapshot: {e}")
            return False
    
    def load_csv_to_duckdb(self) -> bool:
        """Load CSV files into DuckDB database."""
        csv_files = {
            'incidents': 'incidents.csv',
            'reports': 'reports.csv', 
            'entities': 'entities.csv'
        }
        
        try:
            con = duckdb.connect(str(self.db_file))
            logger.info(f"Connected to DuckDB: {self.db_file}")
            
            for table_name, csv_file in csv_files.items():
                csv_path = self.data_dir / csv_file
                
                if not csv_path.exists():
                    logger.warning(f"CSV file not found: {csv_path}")
                    continue
                
                # Create table from CSV with automatic schema detection
                con.execute(f"""
                    CREATE OR REPLACE TABLE {table_name} AS
                    SELECT * FROM read_csv_auto('{csv_path}', dateformat='auto')
                """)
                
                row_count = con.execute(f'SELECT COUNT(*) FROM {table_name}').fetchone()[0]
                logger.info(f"Loaded {csv_file} ({row_count:,} rows) into {table_name} table")
            
            # Create unified view for querying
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
            logger.info("Created unified view: aiid_full")
            
            # Create metadata table for version tracking
            total_incidents = con.execute('SELECT COUNT(*) FROM incidents').fetchone()[0]
            con.execute("""
                CREATE OR REPLACE TABLE metadata AS
                SELECT 'snapshot_date' AS key, ? AS value
                UNION ALL
                SELECT 'total_incidents', CAST(? AS VARCHAR)
                UNION ALL
                SELECT 'created_at', CAST(? AS VARCHAR)
            """, [self.snapshot_date, total_incidents, datetime.now().isoformat()])
            
            logger.info(f"Database metadata - Snapshot: {self.snapshot_date}, Total incidents: {total_incidents:,}")
            
            con.close()
            return True
            
        except Exception as e:
            logger.error(f"Failed to load data into DuckDB: {e}")
            return False
    
    def run_sample_queries(self) -> None:
        """Run sample queries to verify the database setup."""
        try:
            con = duckdb.connect(str(self.db_file))
            
            logger.info("\n=== Sample Analysis Queries ===")
            
            # Yearly trends
            yearly_trend = con.execute("""
                SELECT 
                    strftime('%Y', date) AS year,
                    COUNT(*) AS count,
                    ROUND(AVG(CAST(severity AS FLOAT)), 2) AS avg_severity
                FROM incidents 
                WHERE date IS NOT NULL AND severity IS NOT NULL
                GROUP BY year 
                ORDER BY year
            """).fetchdf()
            
            if not yearly_trend.empty:
                logger.info("Yearly Trends:")
                logger.info(f"\n{yearly_trend.to_string(index=False)}")
            
            # Recent harm types
            recent_harms = con.execute("""
                SELECT harm_type, COUNT(*) AS count
                FROM incidents 
                WHERE date >= '2024-01-01' AND harm_type IS NOT NULL
                GROUP BY harm_type 
                ORDER BY count DESC
                LIMIT 5
            """).fetchdf()
            
            if not recent_harms.empty:
                logger.info("\nTop Harm Types (2024+):")
                logger.info(f"\n{recent_harms.to_string(index=False)}")
            
            con.close()
            
        except Exception as e:
            logger.error(f"Failed to run sample queries: {e}")
    
    def setup_database(self, force_download: bool = False) -> bool:
        """Complete database setup process."""
        logger.info("Starting AIID database setup...")
        
        # Step 1: Download snapshot
        if not self.download_aiid_snapshot(force_download):
            return False
        
        # Step 2: Extract snapshot
        if not self.extract_snapshot():
            return False
        
        # Step 3: Load into DuckDB
        if not self.load_csv_to_duckdb():
            return False
        
        # Step 4: Run sample queries
        self.run_sample_queries()
        
        logger.success(f"Database setup complete! DuckDB file: {self.db_file}")
        logger.info(f"CLI query example: duckdb {self.db_file} 'SELECT * FROM metadata;'")
        
        return True


def main():
    """Main function to run the database setup."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Setup AIID DuckDB database")
    parser.add_argument("--force-download", action="store_true", 
                       help="Force download even if snapshot exists")
    parser.add_argument("--data-dir", type=Path, default=Path("data"),
                       help="Data directory path")
    parser.add_argument("--db-name", default="aiid_offline.duckdb",
                       help="Database file name")
    
    args = parser.parse_args()
    
    setup = AIIDDatabaseSetup(data_dir=args.data_dir, db_name=args.db_name)
    success = setup.setup_database(force_download=args.force_download)
    
    if success:
        logger.success("Setup completed successfully!")
        return 0
    else:
        logger.error("Setup failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())