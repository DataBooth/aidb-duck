# 🤖 AIID DuckDB Analysis Tool

An offline analysis tool for the AI Incident Database (AIID) using DuckDB, designed for researchers studying AI-related harms and trends over time.

## ✨ Features

- **Offline Analysis**: Portable DuckDB database with full AIID dataset snapshots
- **Interactive Web Interface**: Streamlit app with visualisations and search capabilities  
- **Time-based Trends**: Analyse incidents by year, month, and harm type
- **Flexible Querying**: Custom SQL queries with export functionality
- **Cross-platform**: Works on macOS, Windows, and Linux
- **Modern Python Stack**: Built with uv, httpx, pathlib, and loguru

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- [just](https://github.com/casey/just) (command runner) - optional but recommended

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd aidb-duck
   ```

2. **Install dependencies:**
   ```bash
   just install
   # or manually: uv sync
   ```

3. **Setup the database:**
   ```bash
   just setup
   # or manually: uv run python -m src.aidb_duck.setup_aiid_duckdb
   ```

4. **Launch the explorer:**
   ```bash
   just explore
   # or manually: uv run streamlit run src/aidb_duck/explore_aiid.py
   ```

The Streamlit app will be available at http://localhost:8501

## 📊 Usage

### Web Interface

The Streamlit app provides four main sections:

1. **📊 Trends Overview**: Yearly and monthly incident trends with interactive charts
2. **🔎 Search Incidents**: Search by incident ID or keywords
3. **📈 Harm Types**: Analysis of different types of AI-related harms
4. **🗂️ Custom Query**: Run custom SQL queries on the database

### Command Line

Use the `just` commands for quick operations:

```bash
# Check database status
just status

# Run a custom query
just query "SELECT COUNT(*) FROM incidents WHERE date >= '2024-01-01'"

# Export data to CSV
just export-csv exports/

# Show all available commands
just help
```

### Direct Database Access

Query the DuckDB database directly:

```bash
# Using DuckDB CLI (if installed)
duckdb data/aiid_offline.duckdb

# Example queries
SELECT * FROM metadata;
SELECT strftime('%Y', date) AS year, COUNT(*) FROM incidents GROUP BY year;
SELECT * FROM aiid_full WHERE incident_id = 123;
```

## 🏗️ Project Structure

```
aidb-duck/
├── src/aidb_duck/              # Main package
│   ├── __init__.py
│   ├── setup_aiid_duckdb.py   # Database setup script
│   └── explore_aiid.py        # Streamlit web app
├── data/                      # Data directory (created automatically)
│   ├── aiid_offline.duckdb   # Main database file
│   ├── *.csv                 # Raw CSV files
│   └── *.log                 # Log files
├── justfile                  # Task automation
├── pyproject.toml           # uv project configuration
├── README.md
└── .gitignore
```

## 🗃️ Database Schema

The DuckDB database contains:

- **`incidents`**: Main incident records (id, title, date, harm_type, severity, etc.)
- **`reports`**: Associated reports (submitter, report_date)
- **`entities`**: Organisations/people involved
- **`aiid_full`**: Unified view joining all tables
- **`metadata`**: Snapshot version and creation info

## 📈 Data Source

This tool uses snapshots from the [AI Incident Database](https://incidentdatabase.ai/), which documents AI-related incidents and harms. Snapshots are typically available weekly and contain:

- 1,200+ documented incidents
- Categorised by harm type (bias, safety, privacy, etc.)
- Associated reports and entities
- Structured metadata

## 🛠️ Development

### Adding Dependencies

```bash
# Add a new dependency
uv add package-name

# Add a development dependency
uv add --dev package-name
```

### Code Quality

```bash
# Install development tools
uv add --dev ruff

# Format code
just format

# Lint code  
just lint
```

### Testing

```bash
# Test database setup
just test-queries

# Check dependencies
just check-deps
```

## 🔄 Updating Data

To get the latest AIID snapshot:

```bash
# Force re-download of latest data
just setup-force
```

The tool automatically attempts to download the most recent snapshot from:
1. GitHub releases (primary source)
2. Kaggle dataset (backup)

## 🧹 Maintenance

```bash
# Clean generated files (keeps raw data)
just clean

# Remove all data files
just clean-all

# Export database to CSV files
just export-csv my_exports/
```

## 🚨 Troubleshooting

### Database Not Found
If you see "Database not found" errors:
```bash
just setup
```

### Download Issues
If snapshot download fails:
```bash
# Try forcing a fresh download
just setup-force

# Check your internet connection and try again
```

### Dependencies
Check system dependencies:
```bash
just check-deps
```

## 📝 License

This project follows the same open-source principles as the AIID dataset. The database snapshots are provided by the AI Incident Database team.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes using Australian English for documentation
4. Write clear, concise commit messages
5. Submit a pull request

## 📚 Resources

- [AI Incident Database](https://incidentdatabase.ai/)
- [DuckDB Documentation](https://duckdb.org/docs/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [uv Documentation](https://docs.astral.sh/uv/)

---

**Built with ❤️ using modern Python tools for AI safety research**