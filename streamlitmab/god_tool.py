import streamlit as st
import socket
import subprocess
import platform
import concurrent.futures
import time
import json

st.set_page_config(page_title="🌐 WAN OSI Layer Network Scanner", layout="wide")

# ----------------- HELPER FUNCTIONS -----------------
def run_command(command):
    """Run shell commands and return output"""
    try:
        result = subprocess.run(command, capture_output=True, text=True, shell=True)
        return result.stdout if result.stdout else "No output"
    except Exception as e:
        return f"Error: {e}"

# 1️⃣ DNS Lookup (Layer 3 - Network)
def dns_lookup(domain):
    try:
        return socket.gethostbyname(domain)
    except socket.gaierror:
        return None

# 2️⃣ Traceroute & MTR (Layer 3 - Network)
def traceroute(target):
    if platform.system() == "Windows":
        return run_command(f"tracert {target}")
    else:
        return run_command(f"mtr -r -c 10 {target}")  # MTR for better network insights

# 3️⃣ Ping Test (Layer 3 - Network)
def ping_test(target):
    count = "4" if platform.system() == "Windows" else "5"
    command = f"ping -n {count} {target}" if platform.system() == "Windows" else f"ping -c {count} {target}"
    return run_command(command)

# 4️⃣ iPerf3 Bandwidth Test (Layer 4 - Transport)
def iperf_test(server="iperf3.net"):
    return run_command(f"iperf3 -c {server} -t 5")

# 5️⃣ Nmap Scan (Layer 3-4)
def nmap_scan(ip):
    return run_command(f"nmap -Pn -A {ip}")

# 6️⃣ SNMP Monitoring (Layer 2-7 - Application)
def snmp_status(ip, community="public"):
    return run_command(f"snmpwalk -v2c -c {community} {ip} 1.3.6.1.2.1.1")

# ----------------- PARSER FUNCTIONS -----------------
def parse_traceroute(output):
    """Parse traceroute output (Windows version) into a list of dicts."""
    lines = output.splitlines()
    results = []
    for line in lines:
        line = line.strip()
        if line and line[0].isdigit():
            parts = line.split()
            hop = parts[0]
            address = parts[-1]
            # Find tokens containing 'ms' as RTT values.
            rtt_values = [p for p in parts[1:-1] if "ms" in p]
            rtts = []
            for r in rtt_values:
                try:
                    rtts.append(float(r.replace("ms", "").replace("<", "")))
                except:
                    pass
            avg_rtt = round(sum(rtts) / len(rtts), 2) if rtts else None
            results.append({"Hop": hop, "Avg RTT (ms)": avg_rtt, "Address": address})
    return results

def parse_ping(output):
    """Parse ping output (Windows version) into a list of dicts."""
    lines = output.splitlines()
    results = []
    for line in lines:
        if "Reply from" in line:
            try:
                parts = line.split()
                ip = parts[2].rstrip(":")
                time_part = [p for p in parts if p.startswith("time=")]
                rtt = None
                if time_part:
                    rtt = float(time_part[0].split("=")[1].replace("ms", ""))
                results.append({"IP": ip, "RTT (ms)": rtt})
            except Exception:
                continue
    return results

# ----------------- EXPORT REPORT FUNCTION -----------------
def generate_report(results, filename="network_report.json"):
    with open(filename, "w") as f:
        json.dump(results, f, indent=4)
    return filename

# ----------------- STREAMLIT UI -----------------
st.title("🌐 **WAN OSI Layer Network Scanner**")

st.sidebar.title("🛠️ WAN Scan Settings")
domain = st.sidebar.text_input("Enter domain or IP to analyze", "example.com")
start_scan = st.sidebar.button("Start Full WAN Scan")

# Dictionary to hold all scan results for export.
scan_results = {}

if start_scan:
    if not domain:
        st.error("❌ Please provide a domain or IP address.")
    else:
        with st.spinner("Resolving domain..."):
            ip_address = dns_lookup(domain)
            time.sleep(0.5)
        if not ip_address:
            st.error("❌ Domain resolution failed!")
        else:
            st.success(f"✅ Domain resolved to {ip_address}")
            scan_results["domain"] = domain
            scan_results["resolved_ip"] = ip_address

            # Traceroute & MTR Section
            with st.expander("Traceroute & MTR (Layer 3 - Network)"):
                with st.spinner("Running Traceroute & MTR..."):
                    traceroute_output = traceroute(ip_address)
                parsed_traceroute = parse_traceroute(traceroute_output)
                if parsed_traceroute:
                    st.table(parsed_traceroute)
                else:
                    st.text_area("Traceroute/MTR Output", traceroute_output, height=200)
                scan_results["traceroute"] = traceroute_output

            # Ping Test Section
            with st.expander("Ping Test (Layer 3 - Network)"):
                with st.spinner("Running Ping Test..."):
                    ping_output = ping_test(ip_address)
                parsed_ping = parse_ping(ping_output)
                if parsed_ping:
                    st.table(parsed_ping)
                else:
                    st.text_area("Ping Test Output", ping_output, height=200)
                scan_results["ping"] = ping_output

            # iPerf3 Speed Test Section
            with st.expander("Network Speed Test (iPerf3)"):
                with st.spinner("Running iPerf3 Speed Test..."):
                    iperf_output = iperf_test()
                st.text_area("iPerf3 Output", iperf_output, height=200)
                scan_results["iperf"] = iperf_output

            # Nmap Scan Section
            with st.expander("Nmap Scan (Layer 3-4)"):
                with st.spinner("Running Nmap Scan..."):
                    nmap_output = nmap_scan(ip_address)
                st.text_area("Nmap Scan Output", nmap_output, height=300)
                scan_results["nmap"] = nmap_output

            # SNMP Monitoring Section
            with st.expander("SNMP Device Monitoring (Layer 2-7)"):
                with st.spinner("Running SNMP Monitoring..."):
                    snmp_output = snmp_status(ip_address)
                st.text_area("SNMP Output", snmp_output, height=200)
                scan_results["snmp"] = snmp_output

            # Export Report Section
            with st.expander("💾 Export Full Report"):
                if st.button("Export Report as JSON"):
                    filename = generate_report(scan_results)
                    st.success(f"✅ Report saved as {filename}")
                    with open(filename, "rb") as f:
                        st.download_button(
                            label="Download JSON Report",
                            data=f,
                            file_name=filename,
                            mime="application/json"
                        )

st.markdown("🚀 **WAN OSI Layer Analysis Complete**")
