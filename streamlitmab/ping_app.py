import streamlit as st
import subprocess
import platform
import re
import socket
import plotly.express as px
import pandas as pd
import requests

def run_ping(host):
    """Runs a ping command based on the OS and returns the result."""
    try:
        if platform.system().lower() == "windows":
            result = subprocess.run(["ping", "-n", "4", host], capture_output=True, text=True, check=True)
        else:
            result = subprocess.run(["ping", "-c", "4", host], capture_output=True, text=True, check=True)
        return result.stdout
    except subprocess.CalledProcessError as e:
        return e.output

def is_local_domain(host):
    """Determines if a domain is local by checking its resolved IP."""
    try:
        ip = socket.gethostbyname(host)
        private_ranges = ["10.", "172.16.", "192.168."]
        return any(ip.startswith(prefix) for prefix in private_ranges)
    except:
        return False

def analyze_ping_output(output, is_local):
    """Extracts key metrics from ping output and generates an intelligent analysis."""
    latency_pattern = re.findall(r"time=(\d+)ms", output)
    packet_loss_pattern = re.findall(r"(\d+)% loss", output)
    
    latencies = [int(ms) for ms in latency_pattern]
    avg_latency = sum(latencies) // len(latencies) if latencies else None
    packet_loss = int(packet_loss_pattern[0]) if packet_loss_pattern else 0
    
    benchmark_local = 20
    benchmark_global = 100
    
    analysis = """Here’s what I found about your network connectivity:

**Benchmark Comparison:**
- Local benchmark: {}ms
- Global benchmark: {}ms

""".format(benchmark_local, benchmark_global)
    
    if packet_loss > 50:
        analysis += "🔴 Severe packet loss detected! This suggests major network instability.\n\n"
    elif packet_loss > 10:
        analysis += "🟠 Moderate packet loss observed. This might cause slow browsing or lag.\n\n"
    else:
        analysis += "🟢 No significant packet loss. That's a good sign!\n\n"
    
    if avg_latency is not None:
        if is_local:
            if avg_latency < benchmark_local:
                analysis += f"🚀 Low latency: {avg_latency}ms. Local network is performing well.\n"
            else:
                analysis += f"🐢 High latency: {avg_latency}ms for a local connection. Check your network setup.\n"
        else:
            if avg_latency < benchmark_global:
                analysis += f"⚡ Good international latency: {avg_latency}ms. Your connection is efficient.\n"
            else:
                analysis += f"🐢 High international latency: {avg_latency}ms. This may cause delays in browsing.\n"
    else:
        analysis += "❓ Unable to determine latency. The ping results might be incomplete.\n"
    
    return analysis, latencies, packet_loss

def plot_latency(latencies):
    """Creates a line chart for latency values."""
    df = pd.DataFrame({'Ping #': list(range(1, len(latencies) + 1)), 'Latency (ms)': latencies})
    fig = px.line(df, x='Ping #', y='Latency (ms)', title='Latency Over Time', markers=True)
    return fig

def get_location(ip):
    """Fetches location data for an IP address using ip-api.com."""
    try:
        response = requests.get(f"http://ip-api.com/json/{ip}").json()
        return response.get('city', 'Unknown'), response.get('country', 'Unknown'), response.get('lat'), response.get('lon')
    except:
        return "Unknown", "Unknown", None, None

def plot_map(local_ip, remote_ip):
    """Creates a map visualization connecting the user's IP location to the pinged server's location."""
    local_city, local_country, local_lat, local_lon = get_location(local_ip)
    remote_city, remote_country, remote_lat, remote_lon = get_location(remote_ip)
    
    df = pd.DataFrame({
        "Location": [f"{local_city}, {local_country}", f"{remote_city}, {remote_country}"],
        "Latitude": [local_lat, remote_lat],
        "Longitude": [local_lon, remote_lon]
    })
    
    fig = px.scatter_mapbox(df, lat="Latitude", lon="Longitude", text="Location", zoom=2,
                             mapbox_style="open-street-map")
    fig.add_trace(px.line_mapbox(df, lat="Latitude", lon="Longitude").data[0])
    
    return fig

def generate_table(local_ip, remote_ip, latencies, packet_loss):
    """Generates a data table for network diagnostics."""
    data = {
        "Metric": ["Local IP", "Remote IP", "Packet Loss (%)", "Average Latency (ms)"],
        "Value": [local_ip, remote_ip, packet_loss, sum(latencies)//len(latencies) if latencies else "N/A"]
    }
    return pd.DataFrame(data)

# Streamlit UI
st.set_page_config(page_title="Network Health Dashboard", layout="wide")
st.title("🔍 Is our network connectivity operating as expected?")

st.write("Enter a website or IP below, and I’ll analyze how well your network is performing.")
domain = st.text_input("Enter domain or IP", "google.com")
if st.button("Go!"):
    with st.spinner("Checking your network..."):
        ping_output = run_ping(domain)
        is_local = is_local_domain(domain)
        analysis, latencies, packet_loss = analyze_ping_output(ping_output, is_local)
        
        try:
            local_ip = requests.get("https://api64.ipify.org?format=json", timeout=5).json().get("ip", "Unknown")
        except requests.RequestException:
            local_ip = "Unknown"
        
        remote_ip = socket.gethostbyname(domain)
    
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("📝 Ping Results")
        st.code(ping_output, language="bash")
    with col2:
        st.subheader("📊 Latency Graph")
        if latencies:
            st.plotly_chart(plot_latency(latencies))
        else:
            st.write("No latency data available.")
    
    st.subheader("📊 Network Diagnostics Table")
    st.dataframe(generate_table(local_ip, remote_ip, latencies, packet_loss))
    
    st.subheader("🌍 Network Path Visualization")
    st.plotly_chart(plot_map(local_ip, remote_ip))
    
    st.subheader("🤖 My Analysis")
    st.markdown(analysis)