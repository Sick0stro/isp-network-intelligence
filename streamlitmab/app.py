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
import csv
from collections import deque, defaultdict
from typing import Optional, Dict, List, Tuple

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
# Utility Functions
# --------------------------
def is_private_ip(ip: str) -> bool:
    """Check if an IP address is in private ranges."""
    try:
        ip_obj = ipaddress.ip_address(ip)
        return any(ip_obj in network for network in PRIVATE_IP_RANGES)
    except ValueError as e:
        logging.error(f"Invalid IP format: {ip} - {e}")
        return False

# --------------------------
# Traceroute Functions
# --------------------------
def run_traceroute(domain: str) -> Optional[subprocess.Popen]:
    """Execute traceroute command with safety checks."""
    try:
        if not domain.strip():
            raise ValueError("Domain must not be empty.")
        logging.info(f"Initiating traceroute to {domain}")
        return subprocess.Popen(
            ["tracert", "-d", "-w", str(TIMEOUT_THRESHOLD), "-h", str(MAX_HOPS), domain],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True
        )
    except Exception as e:
        logging.error(f"Traceroute initialization failed: {e}")
        st.error(f"Traceroute error: {e}")
        return None

def parse_traceroute(output: str) -> pd.DataFrame:
    """Parse traceroute output robustly into a DataFrame."""
    hops = []
    pattern = re.compile(
        r'\s*(\d+)\s+(?:\*\s+)*'          # Hop number
        r'(?:([\d.]+)\s+ms\s+)?'           # Latency 1
        r'(?:([\d.]+)\s+ms\s+)?'           # Latency 2
        r'(?:([\d.]+)\s+ms\s+)?'           # Latency 3
        r'(?:\{([\d.]+)\}\s+)?'            # Hostname (Windows format)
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
            latencies = [l for l in [hop['latency_1'], hop['latency_2'], hop['latency_3']] if l is not None]
            hop['avg_latency'] = sum(latencies)/len(latencies) if latencies else None
            hops.append(hop)
        except Exception as e:
            logging.warning(f"Failed to parse line: {line.strip()} - {e}")
    df = pd.DataFrame(hops)
    if df.empty:
        logging.error("Parsed traceroute DataFrame is empty.")
    return df

# --------------------------
# GeoIP Handling
# --------------------------
class GeoIPManager:
    """Manage GeoIP databases with validation and temporary file cleanup."""
    def __init__(self):
        self.databases = {}
        self.temp_files = []

    def load_databases(self, city_db, country_db, asn_db) -> bool:
        """Load databases from provided file-like objects."""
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
            logging.error(f"GeoIP initialization failed: {e}")
            self._cleanup()
            return False

    def enrich_ip(self, ip: str) -> Dict:
        """Return a dictionary of GeoIP info for an IP address."""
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
                    'city': city_resp.city.name or None,
                    'country_code': city_resp.country.iso_code or None,
                    'latitude': city_resp.location.latitude,
                    'longitude': city_resp.location.longitude
                })
            if result['city'] is None and 'country' in self.databases:
                country_resp = self.databases['country'].country(ip)
                result.update({'country_code': country_resp.country.iso_code or None})
            if 'asn' in self.databases:
                asn_resp = self.databases['asn'].asn(ip)
                result.update({
                    'asn': asn_resp.autonomous_system_number,
                    'asn_org': asn_resp.autonomous_system_organization
                })
        except geoip2.errors.AddressNotFoundError:
            logging.debug(f"GeoIP data not found for {ip}.")
        except Exception as e:
            logging.warning(f"GeoIP lookup failed for {ip}: {e}")
        return result

    def _cleanup(self):
        """Close databases and remove temporary files."""
        for reader in self.databases.values():
            try:
                reader.close()
            except Exception as e:
                logging.warning(f"Error closing DB reader: {e}")
        self.databases.clear()
        for path in self.temp_files:
            try:
                os.unlink(path)
            except Exception as e:
                logging.warning(f"Failed to delete temp file {path}: {e}")
        self.temp_files.clear()

# --------------------------
# Visualization Function
# --------------------------
def create_network_map(df: pd.DataFrame) -> Optional[px.scatter_mapbox]:
    """Return a Plotly map visualization or None if data is insufficient."""
    try:
        if df.empty or 'latitude' not in df.columns:
            return None
        plot_df = df.copy().dropna(subset=['latitude', 'longitude'])
        for col in ['city', 'country_code', 'asn_org']:
            plot_df[col] = plot_df[col].fillna('N/A').astype(str)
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
        fig.update_layout(mapbox_style="open-street-map", margin={"r":0, "t":0, "l":0, "b":0})
        return fig
    except Exception as e:
        logging.error(f"Map creation failed: {e}")
        return None

# --------------------------
# Enhanced ASN Analyzer
# --------------------------
class EnhancedASNAnalyzer:
    def __init__(self, base_dir="data"):
        self.asn_data: Dict[str, Dict] = {}
        self.relationship_cache: Dict[str, Dict[str, List[dict]]] = defaultdict(dict)
        self.country_index: Dict[str, List[str]] = defaultdict(list)
        self.BASE_DIR = base_dir
        self.TRACEROUTE_CSV = os.path.join(base_dir, "traceroutes_geo_enriched.csv")
        os.makedirs(self.BASE_DIR, exist_ok=True)

    def load_asn_data(self, df: pd.DataFrame = None):
        """Load ASN data from a CSV or DataFrame."""
        if os.path.exists(self.TRACEROUTE_CSV):
            self._load_from_csv()
        elif df is not None:
            self._load_from_dataframe(df)
        else:
            raise FileNotFoundError("No ASN data source available.")

    def _load_from_dataframe(self, df: pd.DataFrame):
        logging.info("Loading ASN data from DataFrame.")
        for _, row in df.iterrows():
            asn = str(row.get('asn', '')).strip()
            country = str(row.get('country_code', '')).strip()
            if asn and country:
                self.asn_data[asn] = {
                    'country': country,
                    'org': str(row.get('asn_org', '')).strip(),
                    'ip': str(row.get('ip_address', '')).strip()
                }
                self.country_index[country].append(asn)
        self._save_to_csv(df)

    def _save_to_csv(self, df: pd.DataFrame):
        try:
            df.to_csv(self.TRACEROUTE_CSV, index=False)
            logging.info(f"Saved enriched data to {self.TRACEROUTE_CSV}")
        except Exception as e:
            logging.error(f"Failed to save CSV: {e}")

    def _load_from_csv(self):
        logging.info(f"Loading ASN data from {self.TRACEROUTE_CSV}")
        try:
            with open(self.TRACEROUTE_CSV, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    asn = row['asn'].strip()
                    country = row['country_code'].strip()
                    if asn and country:
                        self.asn_data[asn] = {
                            'country': country,
                            'org': row.get('asn_org', '').strip(),
                            'ip': row.get('ip_address', '').strip()
                        }
                        self.country_index[country].append(asn)
        except Exception as e:
            logging.error(f"Failed to load ASN data: {e}")
            raise

    def get_relationship_details(self, asn: str, rel_type: str) -> List[dict]:
        """Return upstream or downstream relationships for an ASN from CSV files."""
        if asn in self.relationship_cache and rel_type in self.relationship_cache[asn]:
            return self.relationship_cache[asn][rel_type]
        rel_file = os.path.join(self.BASE_DIR, f"ASN_{asn}", f"{rel_type}.csv")
        relationships = []
        try:
            if os.path.exists(rel_file):
                with open(rel_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        rel_asn = row['asn'].strip()
                        if rel_asn not in self.asn_data:
                            self._add_new_asn(rel_asn, row)
                        relationships.append(self._format_relationship(row, rel_type, asn))
                self.relationship_cache[asn][rel_type] = relationships
            else:
                logging.debug(f"Relationship file not found for ASN {asn} ({rel_type}).")
        except Exception as e:
            logging.error(f"Error reading {rel_type} for ASN {asn}: {e}")
        return relationships

    def _add_new_asn(self, asn: str, data: dict):
        self.asn_data[asn] = {
            'country': data.get('country_code', '').strip(),
            'org': data.get('name', '').strip(),
            'ip': ''
        }
        if self.asn_data[asn]['country']:
            self.country_index[self.asn_data[asn]['country']].append(asn)

    def _format_relationship(self, row: dict, rel_type: str, source_asn: str) -> dict:
        return {
            'asn': row['asn'].strip(),
            'name': row.get('name', '').strip(),
            'country': row.get('country_code', '').strip(),
            'type': row.get('type', '').strip(),
            'rel_type': rel_type,
            'source_asn': source_asn
        }

    def find_hidden_direct_link(self, source_asn: str, target_asn: str) -> List[List[str]]:
        """
        Check for a hidden direct link between two ASNs.
        First, check if a direct relationship exists.
        If not, "zoom in" by checking candidate ASNs from the source's relationships.
        """
        try:
            src_up = self.get_relationship_details(source_asn, "upstreams")
            src_down = self.get_relationship_details(source_asn, "downstreams")
            tgt_up = self.get_relationship_details(target_asn, "upstreams")
            tgt_down = self.get_relationship_details(target_asn, "downstreams")
            
            src_direct = set(rel['asn'] for rel in (src_up + src_down))
            tgt_direct = set(rel['asn'] for rel in (tgt_up + tgt_down))
            
            results = []
            debug_msgs = []
            
            # Direct relationship check.
            if target_asn in src_direct or source_asn in tgt_direct:
                msg = f"Direct relationship found between ASN {source_asn} and ASN {target_asn}"
                debug_msgs.append(msg)
                logging.debug(msg)
                results.append([source_asn, target_asn])
                return results
            
            # Check for common candidate.
            common_candidates = src_direct.intersection(tgt_direct)
            if common_candidates:
                for candidate in common_candidates:
                    msg = f"Common candidate ASN {candidate} found between {source_asn} and {target_asn}"
                    debug_msgs.append(msg)
                    logging.debug(msg)
                    results.append([source_asn, candidate, target_asn])
                return results
            
            # Zoom in: Check each candidate's relationships.
            for candidate in src_direct:
                candidate_rels = set(
                    rel['asn'] for rel in self.get_relationship_details(candidate, "upstreams") +
                    self.get_relationship_details(candidate, "downstreams")
                )
                if target_asn in candidate_rels:
                    msg = f"Zoom-in: ASN {candidate} links {source_asn} to {target_asn}"
                    debug_msgs.append(msg)
                    logging.debug(msg)
                    results.append([source_asn, candidate, target_asn])
            for m in debug_msgs:
                print(m)
            return results
        except Exception as e:
            logging.error(f"Error in finding hidden link between {source_asn} and {target_asn}: {e}")
            return []

    def find_smart_path(self, source_asn: str, target_asn: str) -> Tuple[List[List[str]], int]:
        """
        Find possible paths using BFS from source ASN to target ASN.
        Returns the list of found paths and a count of intermediate peers.
        """
        try:
            max_paths = 5
            queue = deque([(source_asn, [source_asn])])
            found_paths = []
            visited = set([source_asn])
            peer_counter = 0

            while queue and len(found_paths) < max_paths:
                current_asn, path = queue.popleft()
                if current_asn == target_asn:
                    found_paths.append(path)
                    continue
                upstreams = self.get_relationship_details(current_asn, "upstreams")
                downstreams = self.get_relationship_details(current_asn, "downstreams")
                neighbors = set(rel['asn'] for rel in (upstreams + downstreams))
                for neighbor in neighbors:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        peer_counter += 1
                        new_path = path + [neighbor]
                        if neighbor == target_asn:
                            found_paths.append(new_path)
                        else:
                            queue.append((neighbor, new_path))
            return found_paths, peer_counter
        except Exception as e:
            logging.error(f"Error in smart path search from {source_asn} to {target_asn}: {e}")
            return [], 0

    def explain_path(self, path: List[str]):
        """Print and log a textual explanation of a path."""
        explanation = " → ".join(path)
        logging.info(f"Path Explanation: {explanation}")
        print(f"Path Explanation: {explanation}")

# --------------------------
# Main Streamlit UI (Single Button)
# --------------------------
def main():
    st.title("Network Path Analyzer")
    geo_manager = GeoIPManager()

    with st.sidebar:
        st.header("Configuration")
        domain = st.text_input("Target Domain:", "google.com")
        st.markdown("### Upload GeoIP Databases")
        city_db = st.file_uploader("GeoLite2 City Database", type="mmdb")
        country_db = st.file_uploader("GeoLite2 Country Database", type="mmdb")
        asn_db = st.file_uploader("GeoLite2 ASN Database", type="mmdb")
    
    # Single button triggers the entire pipeline.
    if st.button("Analyze Network Path"):
        if not all([city_db, country_db, asn_db]):
            st.warning("Please upload all required GeoIP databases (City, Country, ASN)")
            return

        if not geo_manager.load_databases(city_db, country_db, asn_db):
            st.error("Invalid GeoIP database configuration")
            return

        with st.spinner("Running network analysis..."):
            process = run_traceroute(domain)
            if not process:
                return
            raw_output = ""
            output_display = st.empty()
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
                    st.error("No valid traceroute data collected")
                    return

                # Enrich traceroute hops with GeoIP data.
                enriched_df = df.join(pd.json_normalize(df['ip_address'].apply(geo_manager.enrich_ip)))
                numeric_cols = ['latitude', 'longitude', 'avg_latency']
                enriched_df[numeric_cols] = enriched_df[numeric_cols].apply(pd.to_numeric, errors='coerce')
                enriched_df['asn'] = enriched_df['asn'].astype(str).str.strip()

                st.header("Analysis Results")
                map_fig = create_network_map(enriched_df)
                if map_fig:
                    st.plotly_chart(map_fig, use_container_width=True)
                else:
                    st.warning("No geolocation data available for mapping")

                with st.expander("Raw Data with GeoIP Information"):
                    st.dataframe(
                        enriched_df.drop(columns=['latency_1', 'latency_2', 'latency_3']),
                        column_config={
                            "latitude": st.column_config.NumberColumn(format="%.4f"),
                            "longitude": st.column_config.NumberColumn(format="%.4f"),
                            "avg_latency": st.column_config.NumberColumn(
                                format="%.1f ms",
                                help="Average latency across 3 probes"
                            )
                        }
                    )

                # --------------------------
                # Linear ASN Analysis (Final Step)
                # --------------------------
                with st.expander("Linear ASN Analysis"):
                    # Filter rows with valid ASN and order by hop.
                    ordered_df = enriched_df[enriched_df['asn'].str.strip() != ""].sort_values("hop_number")
                    ordered_asns = ordered_df['asn'].tolist()
                    if len(ordered_asns) < 2:
                        st.info("Not enough ASN data in the traceroute for linear analysis.")
                    else:
                        st.write("Performing linear ASN analysis on consecutive hops...")
                        analyzer = EnhancedASNAnalyzer()
                        analyzer.load_asn_data(enriched_df)
                        linear_results = []
                        debug_log = []
                        # Only examine consecutive hops.
                        for i in range(len(ordered_asns) - 1):
                            src = ordered_asns[i]
                            tgt = ordered_asns[i + 1]
                            if src == tgt:
                                continue
                            hop_src = ordered_df.iloc[i]['hop_number']
                            hop_tgt = ordered_df.iloc[i+1]['hop_number']
                            msg = f"Analyzing relationship from ASN {src} (hop {hop_src}) to ASN {tgt} (hop {hop_tgt})..."
                            st.write(msg)
                            logging.debug(msg)
                            debug_log.append(msg)
                            hidden_links = analyzer.find_hidden_direct_link(src, tgt)
                            smart_paths, peer_count = analyzer.find_smart_path(src, tgt)
                            linear_results.append({
                                "source": src,
                                "target": tgt,
                                "hidden_links": hidden_links,
                                "smart_paths": smart_paths,
                                "peer_count": peer_count
                            })
                        for res in linear_results:
                            st.write(f"### ASN {res['source']} → ASN {res['target']}")
                            st.write("**Hidden Direct Links:**")
                            st.write(res['hidden_links'] if res['hidden_links'] else "None")
                            st.write("**Smart Paths:**")
                            if res['smart_paths']:
                                for path in res['smart_paths']:
                                    st.write(" → ".join(path))
                            else:
                                st.write("None")
                            st.write(f"**Total peers encountered:** {res['peer_count']}")
                        st.write("#### Debug Log:")
                        for log in debug_log:
                            st.write(log)
            except Exception as e:
                logging.error(f"Analysis failed: {e}", exc_info=True)
                st.error(f"Analysis error: {e}")

if __name__ == "__main__":
    main()
