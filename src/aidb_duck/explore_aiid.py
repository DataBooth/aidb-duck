"""Streamlit application for exploring the AIID database."""

import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from datetime import datetime
from loguru import logger
import sys
from typing import Optional, Dict, Any


class AIIDExplorer:
    """AIID Database Explorer with Streamlit interface."""
    
    def __init__(self, db_path: Path = Path("data/aiid_offline.duckdb")):
        self.db_path = Path(db_path)
        self.setup_logging()
        
    def setup_logging(self):
        """Configure logging for the Streamlit app."""
        logger.remove()
        logger.add(
            sys.stderr,
            format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | {message}",
            level="INFO"
        )
    
    @st.cache_resource
    def get_database_connection(_self):
        """Get cached database connection."""
        if not _self.db_path.exists():
            st.error(f"Database file not found: {_self.db_path}")
            st.info("Please run the setup script first to create the database.")
            st.stop()
        
        return duckdb.connect(str(_self.db_path))
    
    @st.cache_data
    def get_metadata(_self) -> Dict[str, str]:
        """Get database metadata."""
        con = _self.get_database_connection()
        try:
            result = con.execute("SELECT key, value FROM metadata").fetchall()
            return {key: value for key, value in result}
        except Exception as e:
            logger.error(f"Failed to get metadata: {e}")
            return {}
    
    @st.cache_data
    def get_yearly_trends(_self, year_filter: Optional[str] = None) -> pd.DataFrame:
        """Get yearly incident trends."""
        con = _self.get_database_connection()
        
        query = """
            SELECT 
                strftime('%Y', date) AS year,
                COUNT(*) AS count,
                COUNT(DISTINCT harm_type) as unique_harm_types,
                ROUND(AVG(CAST(severity AS FLOAT)), 2) AS avg_severity
            FROM incidents 
            WHERE date IS NOT NULL
        """
        
        params = []
        if year_filter:
            query += " AND strftime('%Y', date) = ?"
            params.append(year_filter)
            
        query += " GROUP BY year ORDER BY year"
        
        try:
            return con.execute(query, params).fetchdf()
        except Exception as e:
            logger.error(f"Failed to get yearly trends: {e}")
            return pd.DataFrame()
    
    @st.cache_data
    def get_monthly_trends(_self, year: str) -> pd.DataFrame:
        """Get monthly trends for a specific year."""
        con = _self.get_database_connection()
        
        query = """
            SELECT 
                strftime('%Y-%m', date) AS month,
                COUNT(*) AS count,
                harm_type
            FROM incidents 
            WHERE date IS NOT NULL AND strftime('%Y', date) = ?
            GROUP BY month, harm_type 
            ORDER BY month
        """
        
        try:
            return con.execute(query, [year]).fetchdf()
        except Exception as e:
            logger.error(f"Failed to get monthly trends: {e}")
            return pd.DataFrame()
    
    @st.cache_data
    def get_harm_type_distribution(_self, start_year: str = "2020") -> pd.DataFrame:
        """Get harm type distribution."""
        con = _self.get_database_connection()
        
        query = """
            SELECT 
                harm_type, 
                COUNT(*) AS count,
                ROUND(AVG(CAST(severity AS FLOAT)), 2) AS avg_severity
            FROM incidents 
            WHERE date >= ? AND harm_type IS NOT NULL
            GROUP BY harm_type 
            ORDER BY count DESC
        """
        
        try:
            return con.execute(query, [f"{start_year}-01-01"]).fetchdf()
        except Exception as e:
            logger.error(f"Failed to get harm type distribution: {e}")
            return pd.DataFrame()
    
    @st.cache_data
    def search_incidents(_self, search_term: str = "", incident_id: Optional[int] = None) -> pd.DataFrame:
        """Search incidents by term or ID."""
        con = _self.get_database_connection()
        
        if incident_id:
            query = "SELECT * FROM aiid_full WHERE incident_id = ?"
            params = [incident_id]
        else:
            query = """
                SELECT * FROM aiid_full 
                WHERE LOWER(title) LIKE LOWER(?) 
                   OR LOWER(description) LIKE LOWER(?)
                   OR LOWER(harm_type) LIKE LOWER(?)
                ORDER BY incident_id DESC
                LIMIT 50
            """
            search_pattern = f"%{search_term}%"
            params = [search_pattern, search_pattern, search_pattern]
        
        try:
            return con.execute(query, params).fetchdf()
        except Exception as e:
            logger.error(f"Failed to search incidents: {e}")
            return pd.DataFrame()
    
    def render_sidebar(self):
        """Render the sidebar with navigation and filters."""
        st.sidebar.title("🔍 AIID Explorer")
        
        # Database info
        metadata = self.get_metadata()
        if metadata:
            st.sidebar.info(f"""
            **Database Info:**
            - Snapshot: {metadata.get('snapshot_date', 'Unknown')}
            - Total Incidents: {metadata.get('total_incidents', 'Unknown'):,} 
            - Created: {metadata.get('created_at', 'Unknown')[:10]}
            """)
        
        # Navigation
        page = st.sidebar.selectbox(
            "Choose Analysis:",
            ["📊 Trends Overview", "🔎 Search Incidents", "📈 Harm Types", "🗂️ Custom Query"]
        )
        
        return page
    
    def render_trends_page(self):
        """Render the trends analysis page."""
        st.header("📊 Incident Trends Over Time")
        
        # Year filter
        yearly_data = self.get_yearly_trends()
        if yearly_data.empty:
            st.warning("No trend data available.")
            return
        
        available_years = yearly_data['year'].tolist()
        
        col1, col2 = st.columns(2)
        with col1:
            selected_year = st.selectbox(
                "Focus on specific year:",
                ["All Years"] + available_years,
                key="year_filter"
            )
        
        with col2:
            chart_type = st.selectbox(
                "Chart type:",
                ["Line Chart", "Bar Chart"],
                key="chart_type"
            )
        
        # Yearly overview
        st.subheader("Yearly Overview")
        
        if chart_type == "Line Chart":
            fig = px.line(yearly_data, x='year', y='count', 
                         title="Incidents per Year",
                         markers=True)
        else:
            fig = px.bar(yearly_data, x='year', y='count',
                        title="Incidents per Year")
        
        fig.update_layout(xaxis_title="Year", yaxis_title="Number of Incidents")
        st.plotly_chart(fig, use_container_width=True)
        
        # Display data table
        with st.expander("📋 View Raw Data"):
            st.dataframe(yearly_data, use_container_width=True)
        
        # Monthly breakdown if year is selected
        if selected_year != "All Years":
            st.subheader(f"Monthly Breakdown for {selected_year}")
            monthly_data = self.get_monthly_trends(selected_year)
            
            if not monthly_data.empty:
                fig_monthly = px.line(monthly_data, x='month', y='count', 
                                    color='harm_type',
                                    title=f"Monthly Incidents by Harm Type ({selected_year})")
                fig_monthly.update_layout(xaxis_title="Month", yaxis_title="Number of Incidents")
                st.plotly_chart(fig_monthly, use_container_width=True)
            else:
                st.info(f"No monthly data available for {selected_year}")
    
    def render_search_page(self):
        """Render the incident search page."""
        st.header("🔎 Search Incidents")
        
        search_method = st.radio("Search by:", ["Incident ID", "Keywords"], horizontal=True)
        
        if search_method == "Incident ID":
            incident_id = st.number_input("Enter Incident ID:", min_value=1, value=1, step=1)
            
            if st.button("Search by ID"):
                results = self.search_incidents(incident_id=incident_id)
                
                if not results.empty:
                    st.success(f"Found incident #{incident_id}")
                    
                    # Display key information
                    incident = results.iloc[0]
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Incident ID", incident['incident_id'])
                        st.metric("Date", str(incident['date'])[:10] if pd.notna(incident['date']) else 'Unknown')
                        
                    with col2:
                        st.metric("Harm Type", incident['harm_type'] or 'Unknown')
                        st.metric("Severity", incident['severity'] or 'Unknown')
                    
                    st.subheader("📄 Details")
                    st.write(f"**Title:** {incident['title'] or 'No title'}")
                    st.write(f"**Description:** {incident['description'] or 'No description'}")
                    
                    if incident['entity_name']:
                        st.write(f"**Entity:** {incident['entity_name']}")
                    
                    # Full details in expander
                    with st.expander("🗃️ Complete Record"):
                        st.json(results.iloc[0].to_dict())
                        
                else:
                    st.error(f"No incident found with ID #{incident_id}")
        
        else:  # Keywords search
            search_term = st.text_input("Enter search keywords:", placeholder="e.g. bias, discrimination, AI model")
            
            if st.button("Search Keywords") and search_term:
                results = self.search_incidents(search_term=search_term)
                
                if not results.empty:
                    st.success(f"Found {len(results)} incidents matching '{search_term}'")
                    
                    # Display results
                    for idx, row in results.iterrows():
                        with st.expander(f"#{row['incident_id']} - {row['title'] or 'No title'} ({row['date']})", expanded=False):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write(f"**Harm Type:** {row['harm_type'] or 'Unknown'}")
                                st.write(f"**Severity:** {row['severity'] or 'Unknown'}")
                            with col2:
                                st.write(f"**Entity:** {row['entity_name'] or 'Unknown'}")
                                st.write(f"**Sector:** {row['sector'] or 'Unknown'}")
                            
                            st.write(f"**Description:** {row['description'] or 'No description'}")
                            
                else:
                    st.warning(f"No incidents found matching '{search_term}'")
    
    def render_harm_types_page(self):
        """Render the harm types analysis page."""
        st.header("📈 Harm Types Analysis")
        
        # Year filter for harm types
        start_year = st.selectbox("Analyse from year:", 
                                 ["2020", "2021", "2022", "2023", "2024"], 
                                 index=3)
        
        harm_data = self.get_harm_type_distribution(start_year)
        
        if harm_data.empty:
            st.warning("No harm type data available.")
            return
        
        # Bar chart
        fig_bar = px.bar(harm_data.head(10), x='harm_type', y='count',
                        title=f"Top 10 Harm Types (from {start_year})",
                        color='avg_severity',
                        color_continuous_scale='Reds')
        fig_bar.update_layout(xaxis_title="Harm Type", yaxis_title="Number of Incidents")
        fig_bar.update_xaxes(tickangle=45)
        st.plotly_chart(fig_bar, use_container_width=True)
        
        # Pie chart for top 5
        fig_pie = px.pie(harm_data.head(5), values='count', names='harm_type',
                        title=f"Distribution of Top 5 Harm Types (from {start_year})")
        st.plotly_chart(fig_pie, use_container_width=True)
        
        # Data table
        with st.expander("📊 Complete Harm Types Data"):
            st.dataframe(harm_data, use_container_width=True)
    
    def render_custom_query_page(self):
        """Render custom SQL query page."""
        st.header("🗂️ Custom SQL Query")
        
        st.info("""
        **Available tables:** `incidents`, `reports`, `entities`, `aiid_full` (unified view), `metadata`
        
        **Example queries:**
        - `SELECT * FROM metadata`
        - `SELECT harm_type, COUNT(*) FROM incidents GROUP BY harm_type ORDER BY COUNT(*) DESC LIMIT 10`
        - `SELECT * FROM aiid_full WHERE date >= '2024-01-01' LIMIT 10`
        """)
        
        query = st.text_area(
            "Enter your SQL query:",
            height=100,
            placeholder="SELECT * FROM incidents LIMIT 10"
        )
        
        if st.button("Execute Query"):
            if query.strip():
                try:
                    con = self.get_database_connection()
                    result = con.execute(query).fetchdf()
                    
                    st.success(f"Query executed successfully! Returned {len(result)} rows.")
                    st.dataframe(result, use_container_width=True)
                    
                    # Download option
                    if not result.empty:
                        csv = result.to_csv(index=False)
                        st.download_button(
                            label="📥 Download Results as CSV",
                            data=csv,
                            file_name=f"aiid_query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                            mime="text/csv"
                        )
                        
                except Exception as e:
                    st.error(f"Query error: {e}")
            else:
                st.warning("Please enter a SQL query.")
    
    def run(self):
        """Run the Streamlit application."""
        st.set_page_config(
            page_title="AIID Explorer",
            page_icon="🤖",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Render sidebar and get selected page
        page = self.render_sidebar()
        
        # Route to appropriate page
        if page == "📊 Trends Overview":
            self.render_trends_page()
        elif page == "🔎 Search Incidents":
            self.render_search_page()
        elif page == "📈 Harm Types":
            self.render_harm_types_page()
        elif page == "🗂️ Custom Query":
            self.render_custom_query_page()
        
        # Footer
        st.sidebar.markdown("---")
        st.sidebar.markdown("**Built with:** Streamlit + DuckDB")
        st.sidebar.markdown("**Data:** [AI Incident Database](https://incidentdatabase.ai/)")


def main():
    """Main function to run the Streamlit app."""
    app = AIIDExplorer()
    app.run()


if __name__ == "__main__":
    main()