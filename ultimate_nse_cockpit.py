# ultimate_nse_cockpit.py

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import time
from datetime import datetime
import requests
from nsepython import *
import plotly.express as px
import os

st.set_page_config(layout="wide", page_title="NSE Trading Cockpit")

# --- Telegram Bot Setup ---
TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN"  # Replace with your Telegram bot token
CHAT_ID = "YOUR_CHAT_ID"  # Replace with your Telegram chat ID
def send_telegram_alert(message):
    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                      data={"chat_id": CHAT_ID, "text": message})
    except:
        pass

# --- Logging ---
def log_to_csv(stock,status,message):
    log_file="data_fetch_log.csv"
    now=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    df=pd.DataFrame({"timestamp":[now],"stock":[stock],"status":[status],"message":[message]})
    if os.path.exists(log_file):
        df.to_csv(log_file, mode="a", header=False, index=False)
    else:
        df.to_csv(log_file, mode="w", header=True, index=False)

# --- Tabs ---
tabs = st.tabs(["🇮🇳 NSE Stocks & Options","🌎 Global Stocks","🔮 Predictive Dashboard","📝 Logs & Alerts"])

# ----------------- TAB 1: NSE STOCKS & OPTIONS -----------------
with tabs[0]:
    st.header("NSE Stocks & Live Option Suggestions + Heatmaps")
    watchlist_input = st.text_input("Enter NSE Stocks (comma-separated)","RELIANCE,TCS,INFY,HDFCBANK,ICICIBANK")
    watchlist=[x.strip() for x in watchlist_input.split(",") if x.strip()]
    refresh_interval = st.number_input("Refresh interval (seconds)",30,600,60)
    st.info(f"Dashboard auto-refresh every {refresh_interval} seconds.")
    predictive_scores=[]

    for stock in watchlist:
        st.subheader(stock)
        try:
            ltp_data = ltpNse(stock)
            price = ltp_data["lastPrice"]

            exp_dates = expiry_list(stock)
            nearest_exp = exp_dates[0]
            oc = option_chain(stock, nearest_exp)
            ce_df = pd.DataFrame(oc['CE'])
            pe_df = pd.DataFrame(oc['PE'])

            df = yf.download(stock+".NS", period="6mo", interval="1d", progress=False)
            df["MA20"] = df["Adj Close"].rolling(20).mean()
            df["MA50"] = df["Adj Close"].rolling(50).mean()
            delta=df["Adj Close"].diff()
            gain=delta.clip(lower=0)
            loss=-1*delta.clip(upper=0)
            avg_gain=gain.rolling(14).mean()
            avg_loss=loss.rolling(14).mean()
            rs=avg_gain/(avg_loss+1e-6)
            df["RSI"]=100-(100/(1+rs))
            latest=df.iloc[-1]

            score=0
            reasons=[]
            if latest["RSI"]<30: score+=2; reasons.append("RSI<30")
            elif latest["RSI"]>70: score-=2; reasons.append("RSI>70")
            if latest["MA20"]>latest["MA50"]: score+=1; reasons.append("MA20>MA50")
            else: score-=1; reasons.append("MA20<MA50")

            if score>=2: suggestion="BUY"; option_type="CE"
            elif score<=-2: suggestion="SELL"; option_type="PE"
            else: suggestion="HOLD"; option_type=None

            prob = (score+3)/6*100
            confidence = "High" if prob>70 else "Medium" if prob>50 else "Low"
            predictive_scores.append({"Stock":stock,"Signal":suggestion,"Probability (%)":round(prob,1),"Confidence":confidence})

            st.write(f"Signal: **{suggestion}** | Price: {price} | Probability: {round(prob,1)}% ({confidence})")
            st.write("Reasons:", ", ".join(reasons) if reasons else "None")

            if suggestion!="HOLD":
                strike_price=int(price*1.02) if suggestion=="BUY" else int(price*0.98)
                if option_type=="CE":
                    option_info=ce_df[ce_df['strikePrice']==strike_price]
                else:
                    option_info=pe_df[pe_df['strikePrice']==strike_price]
                if not option_info.empty:
                    option_info=option_info.iloc[0]
                    st.write(f"Suggested Option: {option_type} | Strike: {strike_price} | LTP: {option_info['lastPrice']} | OI: {option_info['openInterest']}")
                    send_telegram_alert(f"{suggestion} {stock} {option_type}@{strike_price} | Price:{price} | Prob:{round(prob,1)}%")

            st.subheader("📊 Option Chain Heatmap")
            if not ce_df.empty:
                ce_plot = ce_df[['strikePrice','openInterest','lastPrice']].sort_values('strikePrice')
                fig_ce = px.density_heatmap(ce_plot, x='strikePrice', y='lastPrice',
                                            z='openInterest', color_continuous_scale='Greens',
                                            labels={'strikePrice':'Strike Price','lastPrice':'Option LTP','openInterest':'Open Interest'},
                                            title="Call Options Heatmap (CE)")
                st.plotly_chart(fig_ce,use_container_width=True)
            if not pe_df.empty:
                pe_plot = pe_df[['strikePrice','openInterest','lastPrice']].sort_values('strikePrice')
                fig_pe = px.density_heatmap(pe_plot, x='strikePrice', y='lastPrice',
                                            z='openInterest', color_continuous_scale='Reds',
                                            labels={'strikePrice':'Strike Price','lastPrice':'Option LTP','openInterest':'Open Interest'},
                                            title="Put Options Heatmap (PE)")
                st.plotly_chart(fig_pe,use_container_width=True)

        except Exception as e:
            st.error(f"{stock} Error: {e}")
            log_to_csv(stock,"error",str(e))

# ----------------- TAB 2: GLOBAL STOCKS -----------------
with tabs[1]:
    st.header("Global Stocks (US/NASDAQ/NYSE) – Future Expansion")
    st.info("This tab will support global stocks in next version.")

# ----------------- TAB 3: PREDICTIVE DASHBOARD -----------------
with tabs[2]:
    st.header("Predictive Scores")
    if predictive_scores:
        pred_df=pd.DataFrame(predictive_scores)
        st.dataframe(pred_df)
        fig=px.bar(pred_df, x="Stock", y="Probability (%)", color="Confidence",
                   color_discrete_map={"High":"green","Medium":"yellow","Low":"red"})
        st.plotly_chart(fig,use_container_width=True)
        st.download_button("Download Predictive Scores", pred_df.to_csv(index=False).encode("utf-8"),"predictive_scores.csv","text/csv")
    else:
        st.info("No predictive scores yet.")

# ----------------- TAB 4: LOGS & ALERTS -----------------
with tabs[3]:
    st.header("Logs & Alerts")
    log_file="data_fetch_log.csv"
    if os.path.exists(log_file):
        logs=pd.read_csv(log_file)
        st.dataframe(logs.tail(10))
        st.download_button("Download Logs",logs.to_csv(index=False).encode("utf-8"),"logs.csv","text/csv")
    else:
        st.info("No logs yet.")

# ----------------- AUTO REFRESH -----------------
time.sleep(refresh_interval)
st.experimental_rerun()
