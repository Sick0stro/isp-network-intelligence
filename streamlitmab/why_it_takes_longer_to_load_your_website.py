import streamlit as st
import subprocess
import networkx as nx
import matplotlib.pyplot as plt
import platform
import re

# --- Utility function to run shell commands with enhanced debugging ---
def run_command(cmd, debug=False):
    if debug:
        st.write(f"DEBUG: Executing command: {cmd}")
    try:
        # Run the command and capture stdout and stderr
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if debug:
            st.write("DEBUG: Return code:", result.returncode)
            st.write("DEBUG: STDOUT:", result.stdout)
            st.write("DEBUG: STDERR:", result.stderr)
        if result.returncode != 0:
            error_output = result.stderr.strip()
            # In some cases, there might be no error output.
            return "Error occurred - no output captured" if error_output == "" else f"Error: {error_output}"
        return result.stdout.strip() if result.stdout else result.stderr.strip()
    except Exception as e:
        return f"Exception: {e}"

# --- Function to run a ping test ---
def ping_test(target, debug=False):
    count = "4" if platform.system() == "Windows" else "5"
    command = f"ping -n {count} {target}" if platform.system() == "Windows" else f"ping -c {count} {target}"
    return run_command(command, debug)

# --- Function to parse the ping output for average latency ---
def parse_ping(output):
    # Windows ping output example: "Average = 20ms"
    if platform.system() == "Windows":
        match = re.search(r"Average = (\d+ms)", output)
        if match:
            return {"Average": match.group(1)}
    else:
        # Linux/Mac ping output example: "rtt min/avg/max/mdev = 20.123/20.456/21.789/1.234 ms"
        match = re.search(r"min/avg/max/mdev = ([\d\.]+)/([\d\.]+)/([\d\.]+)/", output)
        if match:
            return {"min": match.group(1) + " ms", "avg": match.group(2) + " ms", "max": match.group(3) + " ms"}
    return None

# --- Streamlit App UI ---
st.title("Website Load Time Visualization")
st.markdown("""
**Question:** Why does it take longer to load a local website than one in another country?  
This interactive app runs real-world network tests on default domains and visualizes the website load process.
""")

st.sidebar.header("Input Domains and Debug Options")
# Default domains
default_local = "www.almadar.ly"
default_intl  = "www.telekom.com"
local_domain  = st.sidebar.text_input("Enter Local Domain", default_local)
intl_domain   = st.sidebar.text_input("Enter International Domain", default_intl)
debug_mode    = st.sidebar.checkbox("Debug Mode", False)

if st.button("Run Tests"):
    scan_results = {}  # Dictionary to store raw outputs for potential later use

    ### Testing Local Website ###
    st.header("Testing Local Website")
    
    # DNS Lookup
    st.subheader("DNS Lookup")
    dns_cmd_local = f"nslookup {local_domain}"
    dns_lookup_local = run_command(dns_cmd_local, debug_mode)
    st.code(dns_lookup_local, language="bash")
    scan_results["dns_local"] = dns_lookup_local

    # Ping Test with expander
    with st.expander("Ping Test (Layer 3 - Network)"):
        with st.spinner("Running Ping Test..."):
            ping_output_local = ping_test(local_domain, debug_mode)
        parsed_ping_local = parse_ping(ping_output_local)
        if parsed_ping_local:
            st.table(parsed_ping_local)
        else:
            st.text_area("Ping Test Output", ping_output_local, height=200)
        scan_results["ping_local"] = ping_output_local

    # Traceroute (Tracert on Windows)
    st.subheader("Traceroute")
    traceroute_cmd_local = f"tracert {local_domain}" if platform.system() == "Windows" else f"traceroute {local_domain}"
    traceroute_local = run_command(traceroute_cmd_local, debug_mode)
    st.code(traceroute_local, language="bash")
    scan_results["traceroute_local"] = traceroute_local

    st.markdown("---")

    ### Testing International Website ###
    st.header("Testing International Website")
    
    # DNS Lookup
    st.subheader("DNS Lookup")
    dns_cmd_intl = f"nslookup {intl_domain}"
    dns_lookup_intl = run_command(dns_cmd_intl, debug_mode)
    st.code(dns_lookup_intl, language="bash")
    scan_results["dns_intl"] = dns_lookup_intl

    # Ping Test with expander
    with st.expander("Ping Test (Layer 3 - Network)"):
        with st.spinner("Running Ping Test..."):
            ping_output_intl = ping_test(intl_domain, debug_mode)
        parsed_ping_intl = parse_ping(ping_output_intl)
        if parsed_ping_intl:
            st.table(parsed_ping_intl)
        else:
            st.text_area("Ping Test Output", ping_output_intl, height=200)
        scan_results["ping_intl"] = ping_output_intl

    # Traceroute (Tracert on Windows)
    st.subheader("Traceroute")
    traceroute_cmd_intl = f"tracert {intl_domain}" if platform.system() == "Windows" else f"traceroute {intl_domain}"
    traceroute_intl = run_command(traceroute_cmd_intl, debug_mode)
    st.code(traceroute_intl, language="bash")
    scan_results["traceroute_intl"] = traceroute_intl

    st.markdown("---")
    st.header("Visualizing the Load Path (Local Website)")
    
    # Define the stages for visualization along with relevant details.
    stages = [
        ("User Request", "🌐", "User initiates the request."),
        ("DNS Lookup", "🔍", f"nslookup on {local_domain}"),
        ("Local ISP", "📡", f"Ping from {local_domain}"),
        ("Routing", "🌐➡️🌐", f"Traceroute command: {traceroute_cmd_local}"),
        ("Server Response", "🖥️", "Server processing (not directly measured)"),
        ("Data Return", "🔄", "Total round-trip time from Ping")
    ]
    
    # Create a directed graph to visualize the flow.
    G = nx.DiGraph()
    for stage, icon, data_info in stages:
        G.add_node(stage, label=f"{icon} {stage}\n({data_info})")
    for i in range(len(stages) - 1):
        G.add_edge(stages[i][0], stages[i+1][0])
    
    pos = nx.spring_layout(G, seed=42)
    plt.figure(figsize=(10, 6))
    nx.draw_networkx_nodes(G, pos, node_color="lightblue", node_size=2500)
    nx.draw_networkx_edges(G, pos, arrowstyle="->", arrowsize=20, edge_color="gray")
    labels = nx.get_node_attributes(G, "label")
    nx.draw_networkx_labels(G, pos, labels, font_size=9, font_color="darkblue")
    plt.title("Load Path Visualization (Local Website)")
    plt.axis("off")
    st.pyplot(plt)

    st.markdown("""
    **Legend of Tools:**
    - **DNS Lookup:** `nslookup <domain>`  
    - **Ping Test:** `ping -n 4 <domain>` (on Windows)  
    - **Traceroute:** `tracert <domain>` (on Windows)
    """)
