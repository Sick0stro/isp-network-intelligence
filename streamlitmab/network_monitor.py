import streamlit as st
import numpy as np
import plotly.graph_objects as go
import time
from ping3 import ping
from collections import deque
from sklearn.ensemble import IsolationForest

# ---- CONFIGURATION ----
TARGET_HOST = "8.8.8.8"  # Google DNS (Change to your ISP Gateway if needed)
PING_INTERVAL = 1  # Seconds
MAX_DATA_POINTS = 100  # Smooth animation
ALERT_THRESHOLD = 3  # How many spikes before alerting

# ---- Data Storage ----
latency_data = deque(maxlen=MAX_DATA_POINTS)  # Store latency history
packet_loss_data = deque(maxlen=MAX_DATA_POINTS)  # Store packet loss
alerts = []  # Store detected issues

# ---- AI Model for Anomaly Detection ----
ai_model = IsolationForest(contamination=0.1)  # Detects anomalies in latency

# ---- Streamlit UI ----
st.set_page_config(page_title="Network Monitor", layout="wide")
st.title("🌐 Real-Time Network Monitor")
st.subheader(f"Monitoring: {TARGET_HOST}")

# ---- Layout ----
col1, col2 = st.columns([2, 1])  # Main dashboard layout

# ---- Real-Time Monitoring Function ----
def monitor_network():
    while True:
        latency = ping(TARGET_HOST, timeout=1)  # Ping test
        if latency is None:  # Packet loss case
            packet_loss_data.append(1)
            latency_data.append(np.nan)  # Keep graph smooth
        else:
            packet_loss_data.append(0)
            latency_data.append(latency * 1000)  # Convert to ms

        # Train AI on existing data to detect spikes
        if len(latency_data) > 10:  # Avoid training on empty set
            ai_model.fit(np.array(latency_data).reshape(-1, 1))
            predictions = ai_model.predict(np.array(latency_data).reshape(-1, 1))
            if predictions[-1] == -1:  # AI detected issue
                alerts.append(f"⚠️ High Latency Spike Detected: {latency_data[-1]:.2f} ms")

        time.sleep(PING_INTERVAL)
        update_dashboard()

# ---- UI Update Function ----
def update_dashboard():
    with col1:
        # Latency Chart
        st.subheader("📊 Latency Over Time (ms)")
        fig = go.Figure()
        fig.add_trace(go.Scatter(y=list(latency_data), mode="lines", name="Latency", line=dict(color="blue")))
        fig.update_layout(yaxis_title="Latency (ms)", xaxis_title="Time", height=300)
        st.plotly_chart(fig, use_container_width=True)

        # Packet Loss Chart
        st.subheader("📉 Packet Loss Over Time (%)")
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(y=np.cumsum(packet_loss_data), mode="lines", name="Packet Loss", line=dict(color="red")))
        fig2.update_layout(yaxis_title="Packet Loss (%)", xaxis_title="Time", height=300)
        st.plotly_chart(fig2, use_container_width=True)

    with col2:
        st.subheader("🚨 Detected Issues")
        if alerts:
            for alert in alerts[-5:]:  # Show last 5 alerts
                st.warning(alert)
        else:
            st.success("✅ No issues detected")

# ---- Start Monitoring ----
if st.button("Start Monitoring 🚀"):
    st.success("Monitoring started! AI will detect network issues in real time.")
    monitor_network()
