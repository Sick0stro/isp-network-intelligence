import warnings
# Suppress warning about missing ScriptRunContext when running in bare mode
warnings.filterwarnings("ignore", message=".*missing ScriptRunContext!")

import streamlit as st
import subprocess
import pandas as pd
import numpy as np
import geoip2.database
import plotly.express as px
import tempfile
import re
import time
import os
import logging
import ipaddress
from typing import Optional, Dict

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

# --------------------------
# Configuration Constants
# --------------------------
MAX_HOPS = 30
TIMEOUT_THRESHOLD = 2000  # ms
PRIVATE_IP_RANGES = [
    ipaddress.ip_network('10.0.0.0/8'),
    ipaddress.ip_network('172.16.0.0/12'),
    ipaddress.ip_network('192.168.0.0/16')
]

# --------------------------
# Traceroute Core Functions
# --------------------------
def is_private_ip(ip: str) -> bool:
    """Check if an IP address is in private ranges"""
    try:
        ip_obj = ipaddress.ip_address(ip)
        return any(ip_obj in network for network in PRIVATE_IP_RANGES)
    except ValueError:
        return False

def run_traceroute(domain: str) -> Optional[subprocess.Popen]:
    """Execute traceroute command with safety checks"""
    try:
        if not domain:
            raise ValueError("Empty domain specified")
            
        logging.info(f"Initiating traceroute to {domain}")
        return subprocess.Popen(
            ["tracert", "-d", "-w", str(TIMEOUT_THRESHOLD), "-h", str(MAX_HOPS), domain],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True
        )
    except Exception as e:
        logging.error(f"Traceroute initialization failed: {str(e)}")
        st.error(f"Traceroute error: {str(e)}")
        return None

def parse_traceroute(output: str) -> pd.DataFrame:
    """Robust traceroute output parser with error handling"""
    hops = []
    pattern = re.compile(
        r'\s*(\d+)\s+(?:\*\s+)*'  # Hop number
        r'(?:([\d.]+)\s+ms\s+)?'   # Latency 1
        r'(?:([\d.]+)\s+ms\s+)?'   # Latency 2
        r'(?:([\d.]+)\s+ms\s+)?'   # Latency 3
        r'(?:\{([\d.]+)\}\s+)?'    # Hostname (Windows format)\n'
        r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP address
    )

    for line in output.split('\n'):
        try:
            match = pattern.search(line)
            if not match:
                continue

            groups = match.groups()
            hop = {
                'hop_number': int(groups[0]),
                'latency_1': float(groups[1]) if groups[1] else None,
                'latency_2': float(groups[2]) if groups[2] else None,
                'latency_3': float(groups[3]) if groups[3] else None,
                'hostname': groups[4] or '',
                'ip_address': groups[5]
            }
            
            # Calculate average latency
            latencies = [l for l in [hop['latency_1'], hop['latency_2'], hop['latency_3']] if l is not None]
            hop['avg_latency'] = sum(latencies)/len(latencies) if latencies else None
            
            hops.append(hop)
        except Exception as e:
            logging.warning(f"Failed to parse line: {line.strip()} - {str(e)}")

    return pd.DataFrame(hops)

# --------------------------
# GeoIP Handling
# --------------------------
class GeoIPManager:
    """Managed GeoIP database handling with validation"""
    def __init__(self):
        self.databases = {}
        self.temp_files = []

    def load_databases(self, city_db, country_db, asn_db) -> bool:
        """Load databases with validation"""
        try:
            self._cleanup()
            
            # Save uploaded files to temp locations and load databases
            for name, content in [('city', city_db), ('country', country_db), ('asn', asn_db)]:
                if not content:
                    raise ValueError(f"Missing {name} database")
                
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mmdb")
                temp_file.write(content.getvalue())
                temp_file.close()
                self.temp_files.append(temp_file.name)
                self.databases[name] = geoip2.database.Reader(temp_file.name)
                
            return True
        except Exception as e:
            logging.error(f"GeoIP initialization failed: {str(e)}")
            self._cleanup()
            return False

    def enrich_ip(self, ip: str) -> Dict:
        """Get GeoIP information with comprehensive error handling"""
        result = {
            'city': None,
            'country_code': None,
            'latitude': None,
            'longitude': None,
            'asn': None,
            'asn_org': None
        }

        try:
            if not ip or is_private_ip(ip):
                return result

            # City data
            if 'city' in self.databases:
                city_resp = self.databases['city'].city(ip)
                result.update({
                    'city': city_resp.city.name or None,
                    'country_code': city_resp.country.iso_code or None,
                    'latitude': city_resp.location.latitude,
                    'longitude': city_resp.location.longitude
                })
            # Fallback to Country data if City lookup fails
            if result['city'] is None and 'country' in self.databases:
                country_resp = self.databases['country'].country(ip)
                result.update({
                    'country_code': country_resp.country.iso_code or None
                })

            # ASN data
            if 'asn' in self.databases:
                asn_resp = self.databases['asn'].asn(ip)
                result.update({
                    'asn': asn_resp.autonomous_system_number,
                    'asn_org': asn_resp.autonomous_system_organization
                })

        except geoip2.errors.AddressNotFoundError:
            pass  # Expected for some IPs
        except Exception as e:
            logging.warning(f"GeoIP lookup failed for {ip}: {str(e)}")

        return result

    def _cleanup(self):
        """Cleanup temporary files and database readers"""
        for reader in self.databases.values():
            reader.close()
        self.databases.clear()
        
        for path in self.temp_files:
            try:
                os.unlink(path)
            except Exception as e:
                logging.warning(f"Failed to delete temp file {path}: {str(e)}")
        self.temp_files.clear()

# --------------------------
# Visualization
# --------------------------
def create_network_map(df: pd.DataFrame) -> Optional[px.scatter_mapbox]:
    """Safe map creation with NA handling"""
    try:
        if df.empty or 'latitude' not in df.columns:
            return None

        # Prepare data
        plot_df = df.copy()
        plot_df = plot_df.dropna(subset=['latitude', 'longitude'])
        
        # Convert NA values to strings for hover data
        str_columns = ['city', 'country_code', 'asn_org']
        plot_df[str_columns] = plot_df[str_columns].fillna('N/A').astype(str)
        
        # Create visualization
        fig = px.scatter_mapbox(
            plot_df,
            lat='latitude',
            lon='longitude',
            hover_name='ip_address',
            hover_data=['asn_org', 'city', 'country_code', 'avg_latency'],
            color='asn_org',
            color_discrete_sequence=px.colors.qualitative.Plotly,
            zoom=1,
            height=600
        )
        fig.update_layout(
            mapbox_style="open-street-map",
            margin={"r":0,"t":0,"l":0,"b":0}
        )
        return fig
    except Exception as e:
        logging.error(f"Map creation failed: {str(e)}")
        return None

# --------------------------
# Streamlit UI
# --------------------------
def main():
    st.title("Network Path Analyzer")
    geo_manager = GeoIPManager()

    # Sidebar Controls
    with st.sidebar:
        st.header("Configuration")
        domain = st.text_input("Target Domain:", "google.com")
        st.markdown("### Upload GeoIP Databases")
        city_db = st.file_uploader("GeoLite2 City Database", type="mmdb")
        country_db = st.file_uploader("GeoLite2 Country Database", type="mmdb")
        asn_db = st.file_uploader("GeoLite2 ASN Database", type="mmdb")
        
    # Main Interface
    if st.button("Analyze Network Path"):
        if not all([city_db, country_db, asn_db]):
            st.warning("Please upload all required GeoIP databases (City, Country, ASN)")
            return

        # Load databases
        if not geo_manager.load_databases(city_db, country_db, asn_db):
            st.error("Invalid GeoIP database configuration")
            return

        # Execute traceroute
        with st.spinner("Running network analysis..."):
            process = run_traceroute(domain)
            if not process:
                return

            # Real-time output handling
            raw_output = ""
            output_display = st.empty()
            
            while True:
                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                if line:
                    raw_output += line
                    output_display.code(raw_output[-1000:])  # Show last 1000 characters
                    time.sleep(0.1)

            # Process results
            try:
                df = parse_traceroute(raw_output)
                if df.empty:
                    st.error("No valid traceroute data collected")
                    return

                # Enrich with GeoIP data
                df = df.join(pd.json_normalize(df['ip_address'].apply(geo_manager.enrich_ip)))
                
                # Cleanup data types
                numeric_cols = ['latitude', 'longitude', 'avg_latency']
                df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')
                
                # Display results
                st.header("Analysis Results")
                
                # Network Map
                map_fig = create_network_map(df)
                if map_fig:
                    st.plotly_chart(map_fig, use_container_width=True)
                else:
                    st.warning("No geolocation data available for mapping")

                # Data Table
                with st.expander("Raw Data with GeoIP Information"):
                    st.dataframe(
                        df.drop(columns=['latency_1', 'latency_2', 'latency_3']),
                        column_config={
                            "latitude": st.column_config.NumberColumn(format="%.4f"),
                            "longitude": st.column_config.NumberColumn(format="%.4f"),
                            "avg_latency": st.column_config.NumberColumn(
                                format="%.1f ms",
                                help="Average latency across 3 probes"
                            )
                        }
                    )

            except Exception as e:
                logging.error(f"Analysis failed: {str(e)}", exc_info=True)
                st.error(f"Analysis error: {str(e)}")

if __name__ == "__main__":
    main()
