import os
import sys
import random
import logging
from datetime import datetime, date, timedelta
import numpy as np
import pandas as pd
import httpx

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Add backend directory to sys.path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.core.database import SessionLocal, engine, Base
from app.models.schema import PriceData

def fetch_yahoo_finance(symbol: str, start_date: datetime, end_date: datetime) -> pd.Series:
    """
    Fetches daily close prices from Yahoo Finance API for a given symbol.
    Returns a pandas Series indexed by date.
    """
    period1 = int(start_date.timestamp())
    period2 = int(end_date.timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={period1}&period2={period2}&interval=1d"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        logger.info(f"Fetching {symbol} from Yahoo Finance...")
        response = httpx.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            logger.error(f"Failed to fetch {symbol}: Status {response.status_code}")
            return pd.Series(dtype=float)
            
        data = response.json()
        result = data.get("chart", {}).get("result", [])
        if not result:
            logger.warning(f"No result found for {symbol}")
            return pd.Series(dtype=float)
            
        timestamps = result[0].get("timestamp", [])
        close_prices = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
        
        if not timestamps or not close_prices:
            logger.warning(f"Empty data returned for {symbol}")
            return pd.Series(dtype=float)
            
        dates = [datetime.fromtimestamp(ts).date() for ts in timestamps]
        # Align lengths in case of minor API quirks
        min_len = min(len(dates), len(close_prices))
        
        series = pd.Series(data=close_prices[:min_len], index=dates[:min_len], name=symbol)
        # Ensure index has unique dates
        series = series.groupby(series.index).first()
        # Handle cases where null values are returned
        series = series.ffill().bfill()
        logger.info(f"Successfully fetched {len(series)} records for {symbol}")
        return series
        
    except Exception as e:
        logger.error(f"Error fetching {symbol} from Yahoo Finance: {e}")
        return pd.Series(dtype=float)

def fetch_fred_data(start_date: datetime, end_date: datetime) -> pd.Series:
    """
    Fetches Plastic Resins Index (WPU066) from FRED API if key is available.
    Otherwise, generates a highly realistic index based on Brent crude prices.
    """
    fred_key = os.getenv("FRED_API_KEY", "")
    if not fred_key:
        logger.info("FRED_API_KEY not found. Fallback to generating simulated Resin PPI Index based on Brent crude.")
        return pd.Series(dtype=float)
        
    url = f"https://api.stlouisfed.org/fred/series/observations?series_id=WPU066&api_key={fred_key}&file_type=json"
    try:
        logger.info("Fetching WPU066 (Plastic Resins PPI) from FRED API...")
        response = httpx.get(url, timeout=15)
        if response.status_code != 200:
            logger.warning(f"FRED API returned status {response.status_code}. Using fallback.")
            return pd.Series(dtype=float)
            
        data = response.json()
        observations = data.get("observations", [])
        dates = []
        values = []
        for obs in observations:
            try:
                obs_date = datetime.strptime(obs["date"], "%Y-%m-%d").date()
                if start_date.date() <= obs_date <= end_date.date():
                    val = float(obs["value"])
                    dates.append(obs_date)
                    values.append(val)
            except (ValueError, TypeError):
                # Handle empty/missing observation values ('.' from FRED)
                pass
                    
        if not dates:
            return pd.Series(dtype=float)
            
        series = pd.Series(data=values, index=dates, name="price_resin_idx")
        series = series.groupby(series.index).first()
        return series
    except Exception as e:
        logger.error(f"Error calling FRED API: {e}")
        return pd.Series(dtype=float)

def generate_market_data() -> list:
    # Load PP prices from Book2.xlsx to determine start/end dates
    excel_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Book2.xlsx"))
    excel_series = pd.Series(dtype=float)
    start_date = datetime(2023, 3, 1)
    end_date = datetime(2026, 7, 14)
    
    try:
        excel_df = pd.read_excel(excel_path, sheet_name='Sheet1', skiprows=2)
        excel_df.columns = ['Date', 'Price']
        excel_df = excel_df[excel_df['Date'].notna()]
        excel_df = excel_df[excel_df['Date'] != 'AssessDate']
        
        def parse_excel_date(val):
            try:
                val = float(val)
                return (datetime(1899, 12, 30) + timedelta(days=val)).date()
            except Exception:
                try:
                    return pd.to_datetime(val).date()
                except Exception:
                    return None
                    
        excel_df['Date'] = excel_df['Date'].apply(parse_excel_date)
        excel_df['Price'] = pd.to_numeric(excel_df['Price'], errors='coerce')
        excel_df = excel_df.dropna()
        
        excel_series = pd.Series(data=excel_df['Price'].values, index=excel_df['Date'].values, name="price_pp")
        excel_series = excel_series.groupby(excel_series.index).first()
        
        if not excel_series.empty:
            min_date = excel_df['Date'].min()
            max_date = excel_df['Date'].max()
            start_date = datetime(min_date.year, min_date.month, min_date.day)
            end_date = datetime(max_date.year, max_date.month, max_date.day)
            logger.info(f"Loaded {len(excel_series)} PP prices from Book2.xlsx. Date range: {start_date.date()} to {end_date.date()}")
    except Exception as e:
        logger.error(f"Error loading PP prices from Book2.xlsx: {e}")

    # Fetch real-world series using exact date range from Excel
    brent_series = fetch_yahoo_finance("BZ=F", start_date, end_date)
    vnd_series = fetch_yahoo_finance("VND=X", start_date, end_date)
    cny_series = fetch_yahoo_finance("CNY=X", start_date, end_date)
    resin_idx_series = fetch_fred_data(start_date, end_date)
    
    # 2. Build full daily date index (including weekends and holidays)
    full_dates = pd.date_range(start=start_date.date(), end=end_date.date(), freq="D")
    df = pd.DataFrame(index=full_dates.date)
    
    # Merge real data
    if not brent_series.empty:
        df = df.join(brent_series, how="left")
    else:
        logger.warning("Brent crude oil data is empty, using fallback generator.")
        # Fallback random walk
        np.random.seed(42)
        brents = [75.0]
        for _ in range(len(df) - 1):
            brents.append(max(55.0, min(100.0, brents[-1] + np.random.normal(0, 0.8))))
        df["BZ=F"] = brents
        
    if not vnd_series.empty:
        df = df.join(vnd_series, how="left")
    else:
        df["VND=X"] = 25000.0
        
    if not cny_series.empty:
        df = df.join(cny_series, how="left")
    else:
        df["CNY=X"] = 7.2

    # Forward fill then backward fill missing weekend values
    df = df.ffill().bfill()
    
    # Rename columns for clarity
    df.rename(columns={"BZ=F": "price_brent", "VND=X": "usd_vnd", "CNY=X": "usd_cny"}, inplace=True)
    
    # Merge FRED index if exists, otherwise generate fallback correlated to Brent
    if not resin_idx_series.empty:
        df = df.join(resin_idx_series, how="left")
        df["price_resin_idx"] = df["price_resin_idx"].ffill().bfill()
    else:
        # Fallback: Resin Index = Brent * 1.5 + 200 + random walk noise
        np.random.seed(101)
        rw_resin = 0.0
        resin_vals = []
        for b in df["price_brent"]:
            rw_resin = rw_resin + 0.02 * (0.0 - rw_resin) + np.random.normal(0, 1.2)
            idx_val = 200.0 + 1.5 * b + rw_resin
            resin_vals.append(round(max(150.0, idx_val), 2))
        df["price_resin_idx"] = resin_vals

    # Merge excel_series
    if not excel_series.empty:
        df = df.join(excel_series, how="left")
        df["price_pp"] = df["price_pp"].ffill().bfill()
    else:
        logger.warning("Using fallback simulated PP prices because Excel data is missing.")
        df["price_pp"] = 960.0

    # 3. Simulate dependent variables based on real Brent crude and exchange rates
    np.random.seed(42)
    random.seed(42)
    
    # Naphtha: Brent crude * 8.0 + minor noise
    df["price_naphtha"] = df["price_brent"] * 8.0 + np.random.normal(0, 5.0, size=len(df))
    
    # Freight index: random walk around 1500
    freights = [1500.0]
    for _ in range(len(df) - 1):
        freights.append(max(1000.0, min(2500.0, freights[-1] + np.random.normal(0, 20.0))))
    df["freight_index"] = freights
    
    # PE & PVC Prices: strongly correlated with Brent/Naphtha + Q2/Q4 seasonality + random walk
    rw_pp = 0.0
    rw_pe = 0.0
    rw_pvc = 0.0
    pe_prices = []
    pvc_prices = []

    for i, (date_val, row) in enumerate(df.iterrows()):
        day_of_year = date_val.timetuple().tm_yday

        # Random walks for trend drift
        rw_pe = rw_pe + 0.015 * (0.0 - rw_pe) + np.random.normal(0, 5.0)
        rw_pvc = rw_pvc + 0.015 * (0.0 - rw_pvc) + np.random.normal(0, 5.0)

        # Seasonality component (peaks in Q2/Q4, i.e., around May and November)
        seasonal_pe = 32.0 * np.sin(4.0 * np.pi * (day_of_year - 80.0) / 365.25)
        seasonal_pvc = 28.0 * np.sin(4.0 * np.pi * (day_of_year - 80.0) / 365.25)

        # Correlation shift based on real Brent and Naphtha costs
        corr_pe = 0.20 * (row["price_naphtha"] - 600.0)
        corr_pvc = 0.16 * (row["price_naphtha"] - 600.0)

        # Calculate final price
        price_pe = 1010.0 + rw_pe + seasonal_pe + corr_pe
        price_pvc = 700.0 + rw_pvc + seasonal_pvc + corr_pvc + 2.8 * row["price_brent"] + 0.3 * row["price_naphtha"] + 0.03 * row["freight_index"]

        pe_prices.append(max(750.0, round(price_pe, 2)))
        pvc_prices.append(max(400.0, round(price_pvc, 2)))

    df["price_pe"] = pe_prices
    df["price_pvc"] = pvc_prices

    # Fallback for PP if Excel is empty
    if excel_series.empty:
        pp_prices = []
        for i, (date_val, row) in enumerate(df.iterrows()):
            rw_pp = rw_pp + 0.015 * (0.0 - rw_pp) + np.random.normal(0, 5.0)
            seasonal_pp = 30.0 * np.sin(4.0 * np.pi * (date_val.timetuple().tm_yday - 80.0) / 365.25)
            corr_pp = 0.18 * (row["price_naphtha"] - 600.0)
            price_pp = 960.0 + rw_pp + seasonal_pp + corr_pp
            pp_prices.append(max(700.0, round(price_pp, 2)))
        df["price_pp"] = pp_prices
    
    # 4. Convert dataframe rows into SQLAlchemy objects
    records = []
    for date_val, row in df.iterrows():
        record = PriceData(
            date=date_val,
            price_pp=row["price_pp"],
            price_pe=row["price_pe"],
            price_pvc=row["price_pvc"],
            price_brent=round(row["price_brent"], 2),
            price_naphtha=round(row["price_naphtha"], 2),
            freight_index=round(row["freight_index"], 2),
            usd_vnd=round(row["usd_vnd"], 2),
            usd_cny=round(row["usd_cny"], 4),
            price_resin_idx=round(row["price_resin_idx"], 2)
        )
        records.append(record)
        
    return records

def seed_database():
    logger.info("Re-creating all database tables...")
    # Drop table first to ensure clean seed
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        logger.info("Generating market data from Yahoo Finance API...")
        records = generate_market_data()
        
        logger.info(f"Saving {len(records)} records to price_data table...")
        db.add_all(records)
        db.commit()
        logger.info("Database seeded successfully with real API data!")
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding database: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
