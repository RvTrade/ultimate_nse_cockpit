import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.express as px
import requests
from nsepython import nse_eq
from datetime import datetime

st.set_page_config(page_title="Ultimate NSE Cockpit", layout="wide")

# -----------------------------------------
# Logging
# -----------------------------------------
def log_to_csv(stock, status, message):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = pd.DataFrame([[now, stock, status, message]],
                             columns=["Timestamp", "Stock", "Status", "Message"])
    log_entry.to_csv("trade_log.csv", mode="a", header=False, index=False)

# -----------------------------------------
# NSE LTP Fetcher
# -----------------------------------------
def get_ltp(symbol):
    try:
        data = nse_eq(symbol)
        return float(data["priceInfo"]["lastPrice"])
    except Exception as e:
        log_to_csv(symbol, "error", str(e))
        return None

# -----------------------------------------
# Stock Analysis
# -----------------------------------------
def stock_analysis(symbol):
    st.subheader(f"📊 {symbol} Analysis")

    try:
        ltp = get_ltp(symbol)
        if ltp:
            st.metric("Live Price (NSE)", f"₹ {ltp:,.2f}")
        else:
            st.warning("Could not fetch live price. Please try again later.")

        stock = yf.Ticker(symbol + ".NS")
        hist = stock.history(period="6mo")

        if not hist.empty:
            fig = px.line(hist, x=hist.index, y="Close", title=f"{symbol} Price Trend")
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(hist.tail())

            ma20 = hist["Close"].rolling(20).mean().iloc[-1]
            ma50 = hist["Close"].rolling(50).mean().iloc[-1]

            st.write(f"📉 20-day MA: ₹ {ma20:.2f}")
            st.write(f"📈 50-day MA: ₹ {ma50:.2f}")

            if ma20 > ma50:
                st.success("Bullish trend detected ✅")
            else:
                st.error("Bearish trend detected ⚠️")

        else:
            st.error("No Yahoo Finance data found for this stock.")

    except Exception as e:
        log_to_csv(symbol, "error", str(e))
        st.error(f"Error while analyzing {symbol}: {e}")

# -----------------------------------------
# Sidebar
# -----------------------------------------
st.sidebar.title("📌 NSE Cockpit")
option = st.sidebar.radio("Select Market:", ["India (NSE)", "Global (Yahoo Finance)"])

if option == "India (NSE)":
    stock = st.sidebar.text_input("Enter NSE Symbol (e.g., RELIANCE, TCS, INFY)", "RELIANCE")
    if st.sidebar.button("Analyze"):
        stock_analysis(stock)

elif option == "Global (Yahoo Finance)":
    stock = st.sidebar.text_input("Enter Global Symbol (e.g., AAPL, TSLA, MSFT)", "AAPL")
    if st.sidebar.button("Analyze"):
        try:
            stock = yf.Ticker(stock)
            hist = stock.history(period="6mo")

            st.subheader("🌍 Global Market Analysis")
            fig = px.line(hist, x=hist.index, y="Close", title="Price Trend")
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(hist.tail())

        except Exception as e:
            log_to_csv(stock, "error", str(e))
            st.error(f"Error fetching global stock: {e}")

# -----------------------------------------
# Footer
# -----------------------------------------
st.markdown("---")
st.caption("⚡ Ultimate NSE Cockpit – Live Indian & Global Stock Analysis Dashboard")