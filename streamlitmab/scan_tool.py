import streamlit as st
import socket
import subprocess
import platform
import concurrent.futures
import time
import shutil

st.set_page_config(page_title="Ultimate Network Diagnostic Pipeline", layout="wide")

# ----------------- REQUIREMENTS CHECK -----------------
def check_requirements():
    """Check if all required tools are installed and return a list of missing tools."""
    missing = []
    if platform.system() == "Windows":
        # On Windows, built-in commands (tracert, ping, netstat) are available.
        required_tools = {
            "tracert": "Built-in on Windows.",
            "nmap": "Download from: https://nmap.org/download.html",
            "iperf3": "Download from: https://iperf.fr/iperf-download.php",
            "snmpwalk": "Install Net-SNMP for Windows: https://www.net-snmp.org/",
        }
    else:
        required_tools = {
            "traceroute": "Install with: sudo apt install traceroute",
            "tcpdump": "Install with: sudo apt install tcpdump",
            "nmap": "Install with: sudo apt install nmap",
            "iperf3": "Install with: sudo apt install iperf3",
            "snmpwalk": "Install with: sudo apt install snmp snmp-mibs-downloader",
        }
    for tool, instruction in required_tools.items():
        if shutil.which(tool) is None:
            missing.append((tool, instruction))
    return missing

missing_tools = check_requirements()
if missing_tools:
    st.error("Missing required tools:")
    for tool, instruction in missing_tools:
        st.write(f"- **{tool}**: {instruction}")
    st.stop()  # Stop execution until the required tools are installed.

# ----------------- HELPER FUNCTIONS -----------------
def run_command(command):
    """Run shell commands and return output."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, shell=True)
        return result.stdout if result.stdout else "No output"
    except Exception as e:
        return f"Error: {e}"

# 1️⃣ DNS Lookup (Layer 3)
def dns_lookup(domain):
    try:
        return socket.gethostbyname(domain)
    except socket.gaierror:
        return None

# 2️⃣ Traceroute (Layer 3)
def traceroute(target):
    if platform.system() == "Windows":
        cmd = f"tracert {target}"
    else:
        cmd = f"traceroute -n {target}"
    return run_command(cmd)

# 3️⃣ Ping Test (Layer 3)
def ping_test(target):
    count = "4" if platform.system() == "Windows" else "5"
    if platform.system() == "Windows":
        cmd = f"ping -n {count} {target}"
    else:
        cmd = f"ping -c {count} {target}"
    return run_command(cmd)

# 4️⃣ Port Scanner (Layer 4)
def scan_ports(ip, ports):
    open_ports = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        futures = {executor.submit(check_port, ip, port): port for port in ports}
        for future in concurrent.futures.as_completed(futures):
            port = futures[future]
            if future.result():
                open_ports.append(port)
    return open_ports

def check_port(ip, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return not sock.connect_ex((ip, port))

# 5️⃣ Packet Capture (Wireshark/tcpdump - Layer 2-4)
def capture_packets(interface="eth0", duration=10):
    if platform.system() == "Windows":
        return "Packet capture not supported on Windows. Please use the Wireshark GUI instead."
    cmd = f"sudo tcpdump -i {interface} -c 100 -w capture.pcap"
    return run_command(cmd)

# 6️⃣ Netstat (Layer 4-5)
def netstat():
    if platform.system() == "Windows":
        cmd = "netstat -an"
    else:
        cmd = "ss -tunap"
    return run_command(cmd)

# 7️⃣ iperf3 Test (Layer 4)
def iperf_test(server="iperf3.net"):
    cmd = f"iperf3 -c {server} -t 5"
    return run_command(cmd)

# 8️⃣ Nmap Scan (Layer 3-4)
def nmap_scan(ip):
    cmd = f"nmap -Pn -A {ip}"
    return run_command(cmd)

# 9️⃣ SNMP Monitoring (Layer 2-7)
def snmp_status(ip, community="public"):
    cmd = f"snmpwalk -v2c -c {community} {ip} 1.3.6.1.2.1.1"
    return run_command(cmd)

# ----------------- STREAMLIT UI -----------------
st.title("🚀 Ultimate Network Diagnostic Pipeline")
st.markdown("This tool runs a series of tests—each stage feeding its output into the next—to diagnose network issues across the OSI layers.")

# Input: Domain or IP (only input needed)
domain = st.text_input("Enter Domain or IP:", "example.com")

# Placeholders for pipeline output:
output_dns = st.empty()
output_traceroute = st.empty()
output_ping = st.empty()
output_ports = st.empty()
output_packet = st.empty()
output_netstat = st.empty()
output_iperf = st.empty()
output_nmap = st.empty()
output_snmp = st.empty()

if st.button("Start Full Scan"):
    progress = st.progress(0)
    
    # Stage 1: DNS Lookup
    with st.spinner("Resolving domain..."):
        ip_address = dns_lookup(domain)
        time.sleep(0.5)
    progress.progress(10)
    if not ip_address:
        output_dns.error("❌ Domain resolution failed!")
    else:
        output_dns.success(f"✅ Domain resolved to: {ip_address}")

        # Stage 2: Traceroute
        with st.spinner("Running Traceroute..."):
            traceroute_output = traceroute(ip_address)
            time.sleep(0.5)
        progress.progress(25)
        output_traceroute.text_area("Traceroute Output", traceroute_output, height=200)

        # Stage 3: Ping Test
        with st.spinner("Running Ping Test..."):
            ping_output = ping_test(ip_address)
            time.sleep(0.5)
        progress.progress(40)
        output_ping.text_area("Ping Test Output", ping_output, height=200)

        # Stage 4: Port Scanning (scanning ports 1-5201)
        with st.spinner("Scanning Ports..."):
            ports = list(range(1, 5201))
            open_ports = scan_ports(ip_address, ports)
            time.sleep(0.5)
        progress.progress(55)
        if open_ports:
            output_ports.success(f"✅ Open Ports: {open_ports}")
        else:
            output_ports.warning("⚠️ No open ports detected!")

        # Stage 5: Packet Capture
        with st.spinner("Capturing Packets (Wireshark/tcpdump)..."):
            packet_capture_output = capture_packets()
            time.sleep(0.5)
        progress.progress(65)
        output_packet.text_area("Packet Capture Output", packet_capture_output, height=200)

        # Stage 6: Netstat (Local Active Connections)
        with st.spinner("Checking Active Connections (Netstat)..."):
            netstat_output = netstat()
            time.sleep(0.5)
        progress.progress(70)
        output_netstat.text_area("Netstat Output", netstat_output, height=200)

        # Stage 7: iperf3 Test
        with st.spinner("Running iperf3 Test..."):
            iperf_output = iperf_test()
            time.sleep(0.5)
        progress.progress(80)
        output_iperf.text_area("iperf3 Output", iperf_output, height=200)

        # Stage 8: Nmap Scan
        with st.spinner("Running Nmap Scan... (This may take a while)"):
            nmap_output = nmap_scan(ip_address)
            time.sleep(0.5)
        progress.progress(90)
        output_nmap.text_area("Nmap Scan Output", nmap_output, height=300)

        # Stage 9: SNMP Monitoring
        with st.spinner("Running SNMP Monitoring..."):
            snmp_output = snmp_status(ip_address)
            time.sleep(0.5)
        progress.progress(100)
        output_snmp.text_area("SNMP Output", snmp_output, height=200)

st.markdown("🚀 **Scan Complete: Review the outputs above for detailed diagnostics.**")
