# 🌬️ Real-World Air Quality Dashboard

A comprehensive Python application that fetches real-world air quality data using the OpenAQ API and provides a modern, professional web-based dashboard for monitoring and analysis.

## ✨ Features

### 🔄 **Real-Time Data Collection**
- Fetches live PM2.5 and PM10 levels every 15 minutes
- Automatic retry logic with timeout handling
- Real-time AQI calculations using US EPA standards

### 📊 **Historical Data Analysis**
- Downloads 5-year historical datasets for trend analysis
- Compares current levels to long-term averages
- Statistical analysis and data summaries

### 🎯 **Professional Dashboard**
- **Live AQI Gauge**: Real-time air quality display with color coding
- **Trend Comparison**: Interactive charts comparing current vs 5-year averages
- **System Status**: Monitoring of data collection and database statistics
- **Responsive Design**: Works on desktop, tablet, and mobile devices

### 💾 **Data Management**
- Local SQLite database for efficient storage
- CSV export functionality with date filtering
- Automatic data archiving and cleanup

### 🔧 **Robust Architecture**
- Modular, well-commented codebase
- Comprehensive error handling and logging
- API connection timeout management
- Background data collection with status monitoring

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- Internet connection for API access

### Installation

1. **Clone or download the project:**
```bash
cd openaq_dashboard
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Run the application:**
```bash
python main.py
```

4. **Access the dashboard:**
   - Open your browser to: http://localhost:8501
   - The dashboard will start automatically

## 📱 Using the Dashboard

### 🔧 **Configuration Panel (Sidebar)**
1. **Set Your City**: Enter your city name and country code
2. **Test Connection**: Verify API connectivity
3. **Load Historical Data**: Download 5-year historical dataset (one-time setup)
4. **Start Real-Time Collection**: Begin automatic data fetching every 15 minutes

### 🌡️ **Live Dashboard Tab**
- **AQI Gauge**: Large, color-coded display of current air quality
- **Metrics**: PM2.5 and PM10 concentration values
- **Health Information**: Category description and recommendations
- **Last Update**: Timestamp of most recent data

### 📈 **Trends & Analysis Tab**
- **Comparison Charts**: Current year vs 5-year average trends
- **Statistical Metrics**: Average values and percentage differences
- **Parameter Tabs**: Separate analysis for PM2.5 and PM10

### 🔧 **System Status Tab**
- **Database Statistics**: Record counts and storage usage
- **Collection Status**: Real-time monitoring of data fetching
- **Error Tracking**: Connection issues and retry attempts

### 📤 **Data Export**
- **CSV Export**: Download complete dataset with timestamps
- **Date Filtering**: Export specific date ranges
- **Automatic Naming**: Files include city and timestamp

## 🏗️ Architecture

### **Core Components**

#### 📡 **OpenAQ API Client** (`openaq_client.py`)
- Handles all API communication with retry logic
- Supports real-time and historical data fetching
- Implements proper rate limiting and error handling

#### 💾 **Database Manager** (`database.py`)
- SQLite database operations with connection pooling
- Efficient indexing for fast queries
- Data export and statistical analysis functions

#### 🧮 **AQI Calculator** (`aqi_calculator.py`)
- US EPA standard AQI calculations
- PM2.5 and PM10 breakpoint handling
- Health category classification and recommendations

#### 🔄 **Data Collector** (`data_collector.py`)
- Background data collection service
- Status monitoring and callback system
- Historical data batch processing

#### 🎨 **Streamlit Dashboard** (`streamlit_app.py`)
- Modern web interface with Plotly charts
- Real-time updates and auto-refresh
- Responsive design with custom CSS

### **Data Flow**
1. **API Client** fetches data from OpenAQ
2. **Database Manager** stores measurements locally
3. **AQI Calculator** computes air quality indices
4. **Data Collector** orchestrates the process
5. **Dashboard** displays real-time visualizations

## 🔧 Configuration

### **Default Settings** (`config.py`)
- **Fetch Interval**: 15 minutes
- **Historical Period**: 5 years
- **Default City**: New York, US
- **Database Path**: `data/air_quality.db`
- **Export Path**: `exports/air_quality_data.csv`

### **Customization**
Edit `src/config.py` to modify:
- API timeout and retry settings
- Data collection intervals
- AQI calculation breakpoints
- Dashboard refresh rates

## 📊 Data Sources

### **OpenAQ API**
- **Provider**: OpenAQ Foundation
- **Coverage**: Global air quality data
- **Parameters**: PM2.5, PM10, NO2, SO2, O3, CO
- **Update Frequency**: Varies by location (typically hourly)
- **Data Quality**: Government and research-grade monitors

### **Supported Cities**
The application works with any city that has data in the OpenAQ database. Popular cities include:
- New York, US
- London, GB
- Delhi, IN
- Beijing, CN
- Los Angeles, US
- Mexico City, MX

## 🛠️ Development

### **Project Structure**
```
openaq_dashboard/
├── src/
│   ├── config.py              # Configuration settings
│   ├── models.py              # Data models and structures
│   ├── openaq_client.py       # API client with retry logic
│   ├── database.py            # SQLite database manager
│   ├── aqi_calculator.py      # AQI calculation engine
│   ├── data_collector.py      # Data collection service
│   └── streamlit_app.py       # Web dashboard interface
├── data/                      # Database and logs
├── exports/                   # CSV export files
├── requirements.txt           # Python dependencies
├── main.py                   # Application entry point
└── README.md                 # This file
```

### **Adding New Features**
1. **New Parameters**: Add to `SUPPORTED_PARAMETERS` in `config.py`
2. **Custom AQI**: Modify breakpoints in `aqi_calculator.py`
3. **Dashboard Widgets**: Extend `streamlit_app.py`
4. **Data Sources**: Create new client in `openaq_client.py`

### **Testing**
```bash
# Test API connection
python -c "from src.openaq_client import OpenAQClient; print(OpenAQClient().test_connection())"

# Test database operations
python -c "from src.database import DatabaseManager; print(DatabaseManager().get_database_stats())"

# Test AQI calculations
python -c "from src.aqi_calculator import AQICalculator; print(AQICalculator().calculate_parameter_aqi('pm25', 35.0))"
```

## 🔍 Troubleshooting

### **Common Issues**

#### **API Connection Errors**
- Check internet connectivity
- Verify city name spelling
- Try different country codes
- Check OpenAQ API status

#### **No Historical Data**
- Ensure city has 5+ years of data in OpenAQ
- Try major metropolitan areas
- Check date ranges in database

#### **Dashboard Not Loading**
- Verify Streamlit installation: `pip install streamlit`
- Check port 8501 availability
- Review console error messages

#### **Database Issues**
- Check write permissions in `data/` directory
- Verify SQLite installation
- Clear database file if corrupted

### **Performance Optimization**
- **Large Datasets**: Increase batch sizes in `config.py`
- **Slow Queries**: Add database indexes
- **Memory Usage**: Implement data pagination
- **API Limits**: Adjust retry delays

## 📄 License

This project is open source and available under the MIT License.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit pull requests or open issues for bugs and feature requests.

## 📞 Support

For questions or support, please check the troubleshooting section or open an issue in the project repository.

---

**🌬️ Built with Python, Streamlit, and OpenAQ API for real-world air quality monitoring**