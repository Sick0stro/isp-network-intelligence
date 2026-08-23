import warnings
import streamlit as st
import subprocess
import pandas as pd
import geoip2.database
import plotly.express as px
import tempfile
import re
import time
import os
import logging
import ipaddress
import platform
from typing import Optional, Dict

# Configure logging and suppress warnings
warnings.filterwarnings("ignore", message=".*missing ScriptRunContext!")
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Constants
MAX_HOPS = 30
TIMEOUT_THRESHOLD = 2000  # in milliseconds
PRIVATE_IP_RANGES = [
    ipaddress.ip_network('10.0.0.0/8'),
    ipaddress.ip_network('172.16.0.0/12'),
    ipaddress.ip_network('192.168.0.0/16')
]

def is_private_ip(ip: str) -> bool:
    """Check if an IP address is within private ranges."""
    try:
        ip_obj = ipaddress.ip_address(ip)
        return any(ip_obj in network for network in PRIVATE_IP_RANGES)
    except ValueError:
        return False

def run_traceroute(domain: str) -> Optional[subprocess.Popen]:
    """Execute traceroute command safely, adapting command for the OS."""
    try:
        if not domain:
            raise ValueError("Domain cannot be empty")
            
        logging.info(f"Starting traceroute to {domain}")
        system_platform = platform.system()
        if system_platform == "Windows":
            cmd = ["tracert", "-d", "-w", str(TIMEOUT_THRESHOLD), "-h", str(MAX_HOPS), domain]
        else:
            # For Unix-like systems, convert timeout from ms to seconds.
            timeout_sec = str(TIMEOUT_THRESHOLD / 1000)
            cmd = ["traceroute", "-n", "-w", timeout_sec, "-m", str(MAX_HOPS), domain]
            
        return subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=False  # Using shell=False for improved security
        )
    except Exception as e:
        logging.error(f"Traceroute failed: {str(e)}")
        st.error(f"Traceroute error: {str(e)}")
        return None

def parse_traceroute(output: str) -> pd.DataFrame:
    """Parse traceroute output and return a DataFrame.
    
    Supports both Windows (tracert) and Unix-like (traceroute) output.
    """
    hops = []
    system_platform = platform.system()
    
    if system_platform == "Windows":
        pattern = re.compile(
            r'\s*(\d+)\s+(?:\*\s+)*'
            r'(?:([\d.]+)\s+ms\s+)?'
            r'(?:([\d.]+)\s+ms\s+)?'
            r'(?:([\d.]+)\s+ms\s+)?'
            r'(?:\{([\d.]+)\}\s+)?'
            r'(\d{1,3}(?:\.\d{1,3}){3})'
        )
    else:
        # This regex handles typical Linux/Mac traceroute output
        pattern = re.compile(
            r'^\s*(\d+)\s+([\d.]+|[\*\s]+)\s+'
            r'((?:\d+\.\d+|\d+)\s+ms|\*)\s+'
            r'((?:\d+\.\d+|\d+)\s+ms|\*)\s+'
            r'((?:\d+\.\d+|\d+)\s+ms|\*)'
        )
    
    for line in output.splitlines():
        try:
            match = pattern.search(line)
            if not match:
                continue

            if system_platform == "Windows":
                groups = match.groups()
                hop_number = int(groups[0])
                latency_1 = float(groups[1]) if groups[1] else None
                latency_2 = float(groups[2]) if groups[2] else None
                latency_3 = float(groups[3]) if groups[3] else None
                hostname = groups[4] or ''
                ip_address = groups[5]
            else:
                # Linux/Mac traceroute parsing
                hop_number = int(match.group(1))
                ip_address = match.group(2).strip()
                # If ip_address is '*' or not a valid IP, set to None
                if ip_address == '*' or not re.match(r'\d{1,3}(?:\.\d{1,3}){3}', ip_address):
                    ip_address = None

                def parse_latency(lat_str: str) -> Optional[float]:
                    lat_str = lat_str.strip()
                    if lat_str == "*" or "ms" not in lat_str:
                        return None
                    return float(lat_str.replace(" ms", ""))
                    
                latency_1 = parse_latency(match.group(3))
                latency_2 = parse_latency(match.group(4))
                latency_3 = parse_latency(match.group(5))
                hostname = ""  # Linux traceroute output does not provide hostname in this format

            # Compute average latency from available values
            latencies = [l for l in [latency_1, latency_2, latency_3] if l is not None]
            avg_latency = sum(latencies) / len(latencies) if latencies else None

            hop = {
                'hop_number': hop_number,
                'latency_1': latency_1,
                'latency_2': latency_2,
                'latency_3': latency_3,
                'avg_latency': avg_latency,
                'hostname': hostname,
                'ip_address': ip_address
            }
            
            hops.append(hop)
        except Exception as e:
            logging.warning(f"Failed to parse line: {line.strip()} - {str(e)}")

    return pd.DataFrame(hops)

class GeoIPManager:
    """Manage GeoIP database loading and queries."""
    def __init__(self) -> None:
        self.databases: Dict[str, geoip2.database.Reader] = {}
        self.temp_files = []

    def load_databases(self, city_db, country_db, asn_db) -> bool:
        """Load GeoIP databases with validation."""
        try:
            self._cleanup()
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
            logging.error(f"GeoIP init failed: {str(e)}")
            self._cleanup()
            return False

    def enrich_ip(self, ip: str) -> Dict:
        """Get GeoIP info for an IP address."""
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

            if 'city' in self.databases:
                city_resp = self.databases['city'].city(ip)
                result.update({
                    'city': city_resp.city.name,
                    'country_code': city_resp.country.iso_code,
                    'latitude': city_resp.location.latitude,
                    'longitude': city_resp.location.longitude
                })

            if 'country' in self.databases and not result['country_code']:
                country_resp = self.databases['country'].country(ip)
                result['country_code'] = country_resp.country.iso_code

            if 'asn' in self.databases:
                asn_resp = self.databases['asn'].asn(ip)
                result.update({
                    'asn': asn_resp.autonomous_system_number,
                    'asn_org': asn_resp.autonomous_system_organization
                })

        except (geoip2.errors.AddressNotFoundError, AttributeError):
            pass
        except Exception as e:
            logging.warning(f"GeoIP error for {ip}: {str(e)}")
        return result

    def _cleanup(self) -> None:
        """Cleanup GeoIP resources."""
        for reader in self.databases.values():
            reader.close()
        self.databases.clear()
        for path in self.temp_files:
            try:
                os.unlink(path)
            except Exception:
                pass
        self.temp_files.clear()

def create_network_map(df: pd.DataFrame) -> Optional[px.scatter_mapbox]:
    """Create an interactive network map using Plotly."""
    try:
        plot_df = df.dropna(subset=['latitude', 'longitude']).copy()
        if plot_df.empty:
            return None

        plot_df['country_code'] = plot_df['country_code'].fillna('N/A')
        plot_df['asn_org'] = plot_df['asn_org'].fillna('Unknown')
        plot_df['city'] = plot_df['city'].fillna('Unknown')

        fig = px.scatter_mapbox(
            plot_df,
            lat='latitude',
            lon='longitude',
            hover_name='ip_address',
            hover_data=['asn_org', 'city', 'country_code', 'avg_latency'],
            color='asn_org',
            zoom=1,
            height=600,
            color_discrete_sequence=px.colors.qualitative.Plotly
        )
        fig.update_layout(mapbox_style="open-street-map", margin={"r": 0, "t": 0, "l": 0, "b": 0})
        return fig
    except Exception as e:
        logging.error(f"Map error: {str(e)}")
        return None

def main():
    st.title("Network Path Analyzer")
    geo_manager = GeoIPManager()

    with st.sidebar:
        st.header("Configuration")
        domain = st.text_input("Target Domain:", "google.com")
        st.markdown("### GeoIP Databases")
        city_db = st.file_uploader("City Database", type="mmdb")
        country_db = st.file_uploader("Country Database", type="mmdb")
        asn_db = st.file_uploader("ASN Database", type="mmdb")

    if st.button("Start Analysis"):
        if not all([city_db, country_db, asn_db]):
            st.warning("Please upload all required GeoIP databases")
            return

        if not geo_manager.load_databases(city_db, country_db, asn_db):
            st.error("Invalid GeoIP databases")
            return

        with st.spinner("Running traceroute..."):
            process = run_traceroute(domain)
            if not process:
                return

            raw_output = ""
            output_display = st.empty()
            
            # Read traceroute output line by line
            while True:
                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                if line:
                    raw_output += line
                    output_display.code(raw_output[-1000:])
                    time.sleep(0.1)

        try:
            df = parse_traceroute(raw_output)
            if df.empty:
                st.error("No traceroute data")
                return

            # Enrich traceroute data with GeoIP information
            geo_data = df['ip_address'].apply(geo_manager.enrich_ip)
            df = df.join(pd.json_normalize(geo_data))
            numeric_cols = ['latitude', 'longitude', 'avg_latency']
            df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')

            st.header("Results")
            map_fig = create_network_map(df)
            if map_fig:
                st.plotly_chart(map_fig, use_container_width=True)
            else:
                st.warning("No geolocation data available")

            with st.expander("Raw Data"):
                st.dataframe(
                    df.drop(columns=['latency_1', 'latency_2', 'latency_3']),
                    column_config={
                        "latitude": st.column_config.NumberColumn(format="%.4f"),
                        "longitude": st.column_config.NumberColumn(format="%.4f"),
                        "avg_latency": st.column_config.NumberColumn(
                            format="%.1f ms",
                            help="Average of 3 probes"
                        )
                    }
                )

            with st.expander("Network Summary"):
                summary_df = df[[ 'asn', 'asn_org', 'country_code']].dropna(subset=['asn'])
                if not summary_df.empty:

                    st.subheader("Autonomous Systems Data")
                    st.dataframe(
                        summary_df,
                        column_config={
                            "asn": "AS Number",
                            "asn_org": "Organization",
                            "country_code": "Country"
                        },
                        hide_index=True
                    )
                else:
                    st.warning("No ASN data found")

        except Exception as e:
            logging.error(f"Analysis failed: {str(e)}")
            st.error(f"Analysis error: {str(e)}")
        finally:
            # Ensure GeoIP resources are cleaned up
            geo_manager._cleanup()

if __name__ == "__main__":
    main()
