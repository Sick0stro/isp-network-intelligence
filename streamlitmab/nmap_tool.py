import streamlit as st
import subprocess
import time

st.title("Nmap Command Tester and Output Saver")

st.markdown("""
**Disclaimer:**  
Make sure you have explicit permission to scan the target. Some Nmap commands may be intrusive and could trigger security alerts.
""")

# Input for target IP/domain
target = st.text_input("Enter target IP or domain:", value="example.com")

# List of Nmap commands from the cheat sheet
commands = [
    {"name": "Basic Scan", "command": "nmap {target}"},
    {"name": "Ping Scan", "command": "nmap -sn {target}"},
    {"name": "Fast Scan", "command": "nmap -F {target}"},
    {"name": "Full Port Scan", "command": "nmap -p- {target}"},
    {"name": "Service Version Detection", "command": "nmap -sV {target}"},
    {"name": "OS Detection", "command": "nmap -O {target}"},
    {"name": "Aggressive Scan", "command": "nmap -A {target}"},
    {"name": "SYN Scan", "command": "nmap -sS {target}"},
    {"name": "TCP Connect Scan", "command": "nmap -sT {target}"},
    {"name": "UDP Scan", "command": "nmap -sU {target}"},
    {"name": "Traceroute", "command": "nmap --traceroute {target}"},
    {"name": "Vulnerability Scan", "command": "nmap --script=vuln {target}"},
    {"name": "Decoy Scan", "command": "nmap -D RND:10 {target}"},
    {"name": "MAC Spoofing Scan", "command": "nmap --spoof-mac 00:11:22:33:44:55 {target}"},
    {"name": "Exploit Scan", "command": "nmap --script exploit {target}"},
    {"name": "Malware Scan", "command": "nmap --script malware {target}"}
]

if st.button("Run All Nmap Scans"):
    results = {}
    st.write("Starting scans...")
    for cmd in commands:
        with st.spinner(f"Running {cmd['name']}..."):
            command_str = cmd["command"].format(target=target)
            try:
                proc = subprocess.run(command_str, shell=True, capture_output=True, text=True, timeout=300)
                output = proc.stdout if proc.stdout.strip() else proc.stderr
                results[cmd["name"]] = output

                # Save the output to a file named after the command
                file_name = cmd["name"].replace(" ", "_") + ".txt"
                with open(file_name, "w") as f:
                    f.write(output)

                st.success(f"{cmd['name']} completed!")
                st.code(output, language="bash")
            except subprocess.TimeoutExpired:
                error_msg = f"Timeout expired for {cmd['name']}."
                results[cmd["name"]] = error_msg
                st.error(error_msg)
            except Exception as e:
                error_msg = f"Error running {cmd['name']}: {e}"
                results[cmd["name"]] = error_msg
                st.error(error_msg)
            # Sleep briefly between commands to reduce load
            time.sleep(1)
    st.write("All scans completed!")
