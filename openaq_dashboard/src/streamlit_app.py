"""
Streamlit GUI application for the Real-World Air Quality Dashboard.
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import os
import logging
from streamlit_autorefresh import st_autorefresh

# Import our modules
from data_collector import DataCollector
from database import DatabaseManager
from aqi_calculator import AQICalculator
from config import (
    DEFAULT_CITY, DEFAULT_COUNTRY, REFRESH_INTERVAL_SECONDS,
    PRIMARY_PARAMETERS, CSV_EXPORT_PATH
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Real-World Air Quality Dashboard",
    page_icon="🌬️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 10px;
        border-left: 5px solid #1f77b4;
    }
    .aqi-good { color: #00E400; }
    .aqi-moderate { color: #FFFF00; }
    .aqi-unhealthy-sensitive { color: #FF7E00; }
    .aqi-unhealthy { color: #FF0000; }
    .aqi-very-unhealthy { color: #8F3F97; }
    .aqi-hazardous { color: #7E0023; }
    .status-indicator {
        display: inline-block;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        margin-right: 8px;
    }
    .status-online { background-color: #00E400; }
    .status-offline { background-color: #FF0000; }
    .status-warning { background-color: #FFFF00; }
</style>
""", unsafe_allow_html=True)

class StreamlitDashboard:
    """Main Streamlit dashboard application."""
    
    def __init__(self):
        """Initialize the dashboard."""
        self.initialize_session_state()
        self.database = DatabaseManager()
        self.aqi_calculator = AQICalculator()
        
    def initialize_session_state(self):
        """Initialize Streamlit session state variables."""
        if 'data_collector' not in st.session_state:
            st.session_state.data_collector = None
        
        if 'city' not in st.session_state:
            st.session_state.city = DEFAULT_CITY
        
        if 'country' not in st.session_state:
            st.session_state.country = DEFAULT_COUNTRY
        
        if 'collection_status' not in st.session_state:
            st.session_state.collection_status = "Stopped"
        
        if 'last_update' not in st.session_state:
            st.session_state.last_update = None
        
        if 'historical_data_loaded' not in st.session_state:
            st.session_state.historical_data_loaded = False
    
    def render_header(self):
        """Render the main header."""
        st.markdown('<h1 class="main-header">🌬️ Real-World Air Quality Dashboard</h1>', 
                   unsafe_allow_html=True)
        
        # Status indicator
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.session_state.data_collector and st.session_state.data_collector.is_collecting:
                st.markdown(
                    '<div style="text-align: center;">'
                    '<span class="status-indicator status-online"></span>'
                    '<strong>Live Data Collection Active</strong>'
                    '</div>',
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    '<div style="text-align: center;">'
                    '<span class="status-indicator status-offline"></span>'
                    '<strong>Data Collection Stopped</strong>'
                    '</div>',
                    unsafe_allow_html=True
                )
    
    def render_sidebar(self):
        """Render the sidebar with controls."""
        st.sidebar.header("🔧 Configuration")
        
        # City and country selection
        city = st.sidebar.text_input("City", value=st.session_state.city)
        country = st.sidebar.text_input("Country Code (optional)", value=st.session_state.country)
        
        # Update session state if changed
        if city != st.session_state.city or country != st.session_state.country:
            st.session_state.city = city
            st.session_state.country = country
            st.session_state.data_collector = None  # Reset collector
            st.session_state.historical_data_loaded = False
        
        st.sidebar.markdown("---")
        
        # Data collection controls
        st.sidebar.header("📊 Data Collection")
        
        # Initialize data collector if needed
        if st.session_state.data_collector is None and city:
            st.session_state.data_collector = DataCollector(city, country if country else None)
        
        if st.session_state.data_collector:
            # Connection test
            if st.sidebar.button("🔍 Test API Connection"):
                with st.sidebar:
                    with st.spinner("Testing connection..."):
                        success, message = st.session_state.data_collector.test_connection()
                        if success:
                            st.success(message)
                        else:
                            st.error(message)
            
            # Historical data loading
            st.sidebar.subheader("📈 Historical Data")
            
            if not st.session_state.historical_data_loaded:
                if st.sidebar.button("📥 Load 5-Year Historical Data"):
                    self.load_historical_data()
            else:
                st.sidebar.success("✅ Historical data loaded")
            
            # Real-time collection controls
            st.sidebar.subheader("🔄 Real-Time Collection")
            
            col1, col2 = st.sidebar.columns(2)
            
            with col1:
                if st.button("▶️ Start"):
                    if not st.session_state.data_collector.is_collecting:
                        st.session_state.data_collector.start_real_time_collection()
                        st.session_state.collection_status = "Running"
                        st.success("Started data collection!")
                    else:
                        st.warning("Already collecting data")
            
            with col2:
                if st.button("⏹️ Stop"):
                    if st.session_state.data_collector.is_collecting:
                        st.session_state.data_collector.stop_real_time_collection()
                        st.session_state.collection_status = "Stopped"
                        st.success("Stopped data collection!")
                    else:
                        st.warning("Collection not running")
            
            # Manual data fetch
            if st.sidebar.button("🔄 Fetch Latest Data"):
                with st.sidebar:
                    with st.spinner("Fetching latest data..."):
                        success = st.session_state.data_collector.fetch_latest_data()
                        if success:
                            st.success("Latest data fetched!")
                            st.session_state.last_update = datetime.now()
                        else:
                            st.error("Failed to fetch data")
        
        st.sidebar.markdown("---")
        
        # Export controls
        st.sidebar.header("📤 Data Export")
        
        if st.sidebar.button("💾 Export Data to CSV"):
            self.export_data()
        
        # Auto-refresh toggle
        st.sidebar.markdown("---")
        st.sidebar.header("⚙️ Settings")
        
        auto_refresh = st.sidebar.checkbox("🔄 Auto-refresh (15 min)", value=True)
        
        if auto_refresh:
            # Auto-refresh every 15 minutes
            st_autorefresh(interval=REFRESH_INTERVAL_SECONDS * 1000, key="data_refresh")
    
    def load_historical_data(self):
        """Load historical data with progress tracking."""
        if not st.session_state.data_collector:
            st.error("Please configure city first")
            return
        
        # Create progress containers
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        def progress_callback(progress: int, message: str):
            if progress >= 0:
                progress_bar.progress(progress / 100)
                status_text.text(message)
            else:
                status_text.error(message)
        
        # Load historical data
        with st.spinner("Loading historical data... This may take several minutes."):
            success = st.session_state.data_collector.fetch_historical_data(progress_callback)
            
            if success:
                st.session_state.historical_data_loaded = True
                st.success("✅ Historical data loaded successfully!")
            else:
                st.error("❌ Failed to load historical data")
        
        # Clear progress indicators
        progress_bar.empty()
        status_text.empty()
    
    def export_data(self):
        """Export data to CSV file."""
        if not st.session_state.data_collector:
            st.error("Please configure city first")
            return
        
        # Create exports directory if it doesn't exist
        os.makedirs(os.path.dirname(CSV_EXPORT_PATH), exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"air_quality_{st.session_state.city}_{timestamp}.csv"
        output_path = os.path.join(os.path.dirname(CSV_EXPORT_PATH), filename)
        
        with st.spinner("Exporting data..."):
            success = st.session_state.data_collector.export_data(output_path)
            
            if success:
                st.success(f"✅ Data exported to: {output_path}")
                
                # Provide download link
                if os.path.exists(output_path):
                    with open(output_path, 'rb') as file:
                        st.download_button(
                            label="📥 Download CSV File",
                            data=file.read(),
                            file_name=filename,
                            mime='text/csv'
                        )
            else:
                st.error("❌ Failed to export data")
    
    def render_live_aqi_gauge(self):
        """Render the live AQI gauge."""
        st.subheader("🌡️ Live AQI Gauge")
        
        if not st.session_state.data_collector:
            st.warning("Please configure city and start data collection")
            return
        
        # Get latest AQI
        latest_aqi = st.session_state.data_collector.get_latest_aqi()
        
        if not latest_aqi:
            st.warning("No AQI data available. Please fetch some data first.")
            return
        
        # Create gauge chart
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=latest_aqi['overall_aqi'],
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': f"AQI for {st.session_state.city}"},
            delta={'reference': 50, 'increasing': {'color': "red"}, 'decreasing': {'color': "green"}},
            gauge={
                'axis': {'range': [None, 500]},
                'bar': {'color': latest_aqi['color']},
                'steps': [
                    {'range': [0, 50], 'color': "#00E400"},
                    {'range': [50, 100], 'color': "#FFFF00"},
                    {'range': [100, 150], 'color': "#FF7E00"},
                    {'range': [150, 200], 'color': "#FF0000"},
                    {'range': [200, 300], 'color': "#8F3F97"},
                    {'range': [300, 500], 'color': "#7E0023"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': latest_aqi['overall_aqi']
                }
            }
        ))
        
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
        
        # Display AQI information
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                label="AQI Category",
                value=latest_aqi['category']
            )
        
        with col2:
            if latest_aqi['pm25_value']:
                st.metric(
                    label="PM2.5 (μg/m³)",
                    value=f"{latest_aqi['pm25_value']:.1f}"
                )
        
        with col3:
            if latest_aqi['pm10_value']:
                st.metric(
                    label="PM10 (μg/m³)",
                    value=f"{latest_aqi['pm10_value']:.1f}"
                )
        
        # Health recommendations
        st.info(f"💡 {latest_aqi['description']}")
        
        # Last update time
        update_time = datetime.fromisoformat(latest_aqi['timestamp'])
        st.caption(f"Last updated: {update_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    def render_trend_comparison(self):
        """Render trend comparison chart."""
        st.subheader("📈 Current vs 5-Year Average Trends")
        
        if not st.session_state.data_collector:
            st.warning("Please configure city first")
            return
        
        # Get historical data for comparison
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)  # Last year
        historical_start = end_date - timedelta(days=365 * 5)  # 5 years ago
        
        # Create tabs for different parameters
        tab1, tab2 = st.tabs(["PM2.5 Trends", "PM10 Trends"])
        
        with tab1:
            self.render_parameter_trend("pm25", start_date, end_date, historical_start)
        
        with tab2:
            self.render_parameter_trend("pm10", start_date, end_date, historical_start)
    
    def render_parameter_trend(self, parameter: str, start_date: datetime, 
                             end_date: datetime, historical_start: datetime):
        """Render trend chart for a specific parameter."""
        try:
            # Get recent data (last year)
            recent_df = self.database.get_historical_data(
                st.session_state.city, parameter, start_date, end_date
            )
            
            # Get historical data (5 years)
            historical_df = self.database.get_historical_data(
                st.session_state.city, parameter, historical_start, end_date
            )
            
            if recent_df.empty and historical_df.empty:
                st.warning(f"No {parameter.upper()} data available")
                return
            
            # Create comparison chart
            fig = go.Figure()
            
            if not recent_df.empty:
                # Resample to daily averages
                recent_df.set_index('timestamp', inplace=True)
                recent_daily = recent_df.resample('D')['value'].mean()
                
                fig.add_trace(go.Scatter(
                    x=recent_daily.index,
                    y=recent_daily.values,
                    mode='lines',
                    name=f'Current Year {parameter.upper()}',
                    line=dict(color='blue', width=2)
                ))
            
            if not historical_df.empty:
                # Calculate 5-year average by day of year
                historical_df.set_index('timestamp', inplace=True)
                historical_df['day_of_year'] = historical_df.index.dayofyear
                five_year_avg = historical_df.groupby('day_of_year')['value'].mean()
                
                # Create date range for current year
                current_year = datetime.now().year
                dates = pd.date_range(f'{current_year}-01-01', f'{current_year}-12-31', freq='D')
                day_of_year = dates.dayofyear
                
                # Map averages to dates
                avg_values = [five_year_avg.get(day, np.nan) for day in day_of_year]
                
                fig.add_trace(go.Scatter(
                    x=dates,
                    y=avg_values,
                    mode='lines',
                    name=f'5-Year Average {parameter.upper()}',
                    line=dict(color='red', width=2, dash='dash')
                ))
            
            fig.update_layout(
                title=f'{parameter.upper()} Concentration Trends',
                xaxis_title='Date',
                yaxis_title=f'{parameter.upper()} (μg/m³)',
                hovermode='x unified',
                height=400
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display statistics
            if not recent_df.empty and not historical_df.empty:
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    recent_avg = recent_df['value'].mean()
                    st.metric(
                        label=f"Current Year Avg",
                        value=f"{recent_avg:.1f} μg/m³"
                    )
                
                with col2:
                    historical_avg = historical_df['value'].mean()
                    st.metric(
                        label=f"5-Year Avg",
                        value=f"{historical_avg:.1f} μg/m³"
                    )
                
                with col3:
                    difference = recent_avg - historical_avg
                    st.metric(
                        label="Difference",
                        value=f"{difference:+.1f} μg/m³",
                        delta=f"{(difference/historical_avg)*100:+.1f}%"
                    )
                    
        except Exception as e:
            st.error(f"Error rendering trend chart: {e}")
    
    def render_system_status(self):
        """Render system status information."""
        st.subheader("🔧 System Status")
        
        # Database statistics
        db_stats = self.database.get_database_stats()
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Total Measurements",
                value=db_stats.get('measurement_count', 0)
            )
        
        with col2:
            st.metric(
                label="AQI Calculations",
                value=db_stats.get('aqi_calculation_count', 0)
            )
        
        with col3:
            st.metric(
                label="Database Size",
                value=f"{db_stats.get('database_size_mb', 0):.1f} MB"
            )
        
        with col4:
            st.metric(
                label="Cities Tracked",
                value=db_stats.get('unique_cities', 0)
            )
        
        # Data collector status
        if st.session_state.data_collector:
            status = st.session_state.data_collector.get_status()
            
            st.markdown("### 📊 Data Collection Status")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.json({
                    "City": status['city'],
                    "Country": status['country'],
                    "Collection Active": status['is_collecting'],
                    "Fetch Count": status['fetch_count'],
                    "Error Count": status['error_count']
                })
            
            with col2:
                if status['last_fetch_time']:
                    last_fetch = datetime.fromisoformat(status['last_fetch_time'])
                    st.write(f"**Last Fetch:** {last_fetch.strftime('%Y-%m-%d %H:%M:%S')}")
                
                st.write(f"**Fetch Interval:** {status['fetch_interval_minutes']} minutes")
                st.write(f"**Thread Status:** {'Active' if status['collection_thread_alive'] else 'Inactive'}")
    
    def run(self):
        """Run the main dashboard application."""
        # Render components
        self.render_header()
        self.render_sidebar()
        
        # Main content area
        tab1, tab2, tab3 = st.tabs(["🌡️ Live Dashboard", "📈 Trends & Analysis", "🔧 System Status"])
        
        with tab1:
            self.render_live_aqi_gauge()
        
        with tab2:
            self.render_trend_comparison()
        
        with tab3:
            self.render_system_status()
        
        # Footer
        st.markdown("---")
        st.markdown(
            "<div style='text-align: center; color: #666;'>"
            "🌬️ Real-World Air Quality Dashboard | Data from OpenAQ API | "
            f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            "</div>",
            unsafe_allow_html=True
        )

def main():
    """Main entry point for the Streamlit app."""
    dashboard = StreamlitDashboard()
    dashboard.run()

if __name__ == "__main__":
    main()