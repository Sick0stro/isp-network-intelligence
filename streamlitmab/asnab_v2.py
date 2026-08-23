import streamlit as st
import requests
import pandas as pd
from pyvis.network import Network
import streamlit.components.v1 as components
import logging
from io import StringIO
import time

# Configure logging
log_stream = StringIO()
logging.basicConfig(
    stream=log_stream,
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

API_URL = "https://api.bgpview.io/asn/{}"
CACHE_TTL = 3600  # 1 hour cache
MAX_RETRIES = 3
RETRY_DELAY = 1

class ASNAnalyzer:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'ASN-Analyzer/1.0'})

    @st.cache_data(ttl=CACHE_TTL, show_spinner=False)
    def fetch_asn_data(_self, asn):  # Fixed cache parameter
        """Fetch ASN data with retries and validation"""
        for attempt in range(MAX_RETRIES):
            try:
                logger.debug(f"Fetching data for AS{asn} (attempt {attempt+1})")
                response = _self.session.get(API_URL.format(asn), timeout=10)
                response.raise_for_status()
                
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Invalid API response format")
                
                if data.get('status') != 'ok':
                    logger.warning(f"API returned non-ok status: {data.get('status')}")
                    return {}
                
                return data.get('data', {})
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed: {str(e)}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                continue
            except Exception as e:
                logger.error(f"Unexpected error: {str(e)}")
                return {}
        return {}

    def validate_asn(self, asn):
        """Validate and normalize ASN input"""
        try:
            logger.debug(f"Validating ASN input: {asn}")
            asn_clean = str(asn).strip().upper().lstrip('AS')
            if not asn_clean.isdigit():
                raise ValueError(f"Invalid ASN format: {asn}")
            return asn_clean
        except Exception as e:
            logger.error(f"Validation error: {str(e)}")
            raise

    def normalize_relationships(self, relationships, rel_type):
        """Normalize relationship data with comprehensive validation"""
        logger.debug(f"Normalizing {rel_type} relationships")
        
        if not isinstance(relationships, list):
            logger.warning(f"Invalid {rel_type} format: {type(relationships)}")
            return pd.DataFrame(columns=['ASN', 'Name'])
        
        normalized = []
        for rel in relationships:
            try:
                asn = str(rel.get('asn') or rel.get('ASN') or '')
                name = str(rel.get('name') or 'Unknown').strip()
                
                if not asn.isdigit():
                    logger.warning(f"Skipping invalid ASN: {asn}")
                    continue
                
                normalized.append({'ASN': asn, 'Name': name})
            except Exception as e:
                logger.warning(f"Error processing relationship: {str(e)}")
        
        df = pd.DataFrame(normalized)
        logger.debug(f"Normalized {rel_type} data:\n{df.to_string()}")
        return df

    def analyze_relationships(self, asn_a, asn_b):
        """Main analysis workflow"""
        logger.info(f"Starting analysis for AS{asn_a} and AS{asn_b}")
        
        data_a = self.fetch_asn_data(asn_a)
        data_b = self.fetch_asn_data(asn_b)
        
        if not data_a or not data_b:
            logger.error("Missing data for one or both ASNs")
            return None

        results = {}
        for rel_type in ['upstreams', 'downstreams', 'peers']:
            df_a = self.normalize_relationships(data_a.get(rel_type, []), rel_type)
            df_b = self.normalize_relationships(data_b.get(rel_type, []), rel_type)
            
            common = pd.DataFrame()
            try:
                if not df_a.empty and not df_b.empty:
                    common = pd.merge(
                        df_a, df_b, 
                        on='ASN', 
                        suffixes=(f'_{asn_a}', f'_{asn_b}')
                    )
            except Exception as e:
                logger.error(f"Merge failed for {rel_type}: {str(e)}")
            
            results[rel_type] = {
                'asn_a': df_a,
                'asn_b': df_b,
                'common': common
            }
        
        return results

    def create_network_graph(self, asn_a, asn_b, results):
        """Create interactive network visualization"""
        try:
            logger.info("Building network graph")
            net = Network(
                height="750px",
                width="100%",
                directed=True,
                notebook=True,
                cdn_resources="remote"
            )
            
            # Add main ASNs
            net.add_node(asn_a, label=f"AS{asn_a}\n(Input)", color='#FF6B6B', size=35)
            net.add_node(asn_b, label=f"AS{asn_b}\n(Input)", color='#4ECDC4', size=35)
            
            # Configure relationship styles
            relationship_styles = {
                'upstreams': {'color': '#FFD93D', 'direction': 'to'},
                'downstreams': {'color': '#6C5CE7', 'direction': 'from'},
                'peers': {'color': '#00B894', 'direction': 'both'}
            }
            
            # Process each relationship type
            for rel_type, config in relationship_styles.items():
                data = results.get(rel_type, {})
                
                # Process ASN A relationships
                self._process_relationships(
                    net=net,
                    df=data['asn_a'],
                    source_asn=asn_a,
                    rel_type=rel_type,
                    color=config['color'],
                    direction=config['direction']
                )
                
                # Process ASN B relationships
                self._process_relationships(
                    net=net,
                    df=data['asn_b'],
                    source_asn=asn_b,
                    rel_type=rel_type,
                    color=config['color'],
                    direction=config['direction']
                )
            
            # Physics configuration
            net.toggle_physics(True)
            net.show_buttons(filter_=['physics'])
            
            # Save and return
            net.save_graph("network.html")
            return components.html(open("network.html", "r").read(), height=800)
            
        except Exception as e:
            logger.error(f"Network graph failed: {str(e)}", exc_info=True)
            return None

    def _process_relationships(self, net, df, source_asn, rel_type, color, direction):
        """Helper method to process relationships"""
        if df.empty:
            logger.debug(f"No {rel_type} found for AS{source_asn}")
            return
        
        for _, row in df.iterrows():
            try:
                target_asn = str(row['ASN'])
                label = f"AS{target_asn}\n{row['Name']}"
                
                # Add node
                net.add_node(
                    target_asn,
                    label=label,
                    color=color,
                    size=25
                )
                
                # Add edge
                if direction == 'to':
                    net.add_edge(target_asn, source_asn)
                elif direction == 'from':
                    net.add_edge(source_asn, target_asn)
                elif direction == 'both':
                    net.add_edge(source_asn, target_asn)
                    net.add_edge(target_asn, source_asn)
                    
            except Exception as e:
                logger.error(f"Error processing {rel_type} node: {str(e)}")

class AppInterface:
    def __init__(self):
        self.analyzer = ASNAnalyzer()
        self.debug_mode = False
    
    def run(self):
        st.title("🌐 Enterprise ASN Relationship Analyzer")
        self._setup_sidebar()
        self._main_interface()
    
    def _setup_sidebar(self):
        with st.sidebar:
            st.header("Configuration")
            self.debug_mode = st.checkbox("Show Debug Logs")
            st.markdown("---")
            st.markdown("**ASN Examples:**")
            st.code("Google: 15169\nFacebook: 32934\nCloudflare: 13335")
    
    def _main_interface(self):
        col1, col2 = st.columns(2)
        with col1:
            asn_a = st.text_input("First ASN:", value="15169")
        with col2:
            asn_b = st.text_input("Second ASN:", value="32934")
        
        if st.button("Analyze Relationships", type="primary"):
            log_stream.truncate(0)
            log_stream.seek(0)
            
            try:
                asn_a_clean = self.analyzer.validate_asn(asn_a)
                asn_b_clean = self.analyzer.validate_asn(asn_b)
            except ValueError as e:
                st.error(str(e))
                return
            
            with st.spinner("Analyzing relationships..."):
                results = self.analyzer.analyze_relationships(asn_a_clean, asn_b_clean)
            
            if not results:
                st.error("Analysis failed - check debug logs")
                return
            
            self._display_results(asn_a_clean, asn_b_clean, results)
            self._display_debug_info()
    
    def _display_results(self, asn_a, asn_b, results):
        st.header("Network Visualization")
        graph_html = self.analyzer.create_network_graph(asn_a, asn_b, results)
        if graph_html:
            components.html(graph_html, height=800)
        else:
            st.warning("Could not generate network visualization")
        
        st.header("Relationship Analysis")
        for rel_type in ['upstreams', 'downstreams', 'peers']:
            with st.expander(f"{rel_type.capitalize()} Analysis"):
                self._display_relationship_table(
                    asn_a, asn_b, 
                    results[rel_type], 
                    rel_type
                )
    
    def _display_relationship_table(self, asn_a, asn_b, data, rel_type):
        col1, col2 = st.columns(2)
        with col1:
            st.subheader(f"AS{asn_a}")
            if data['asn_a'].empty:
                st.info(f"No {rel_type} found")
            else:
                st.dataframe(
                    data['asn_a'].rename(columns={'Name': 'Organization'}),
                    use_container_width=True,
                    hide_index=True
                )
        
        with col2:
            st.subheader(f"AS{asn_b}")
            if data['asn_b'].empty:
                st.info(f"No {rel_type} found")
            else:
                st.dataframe(
                    data['asn_b'].rename(columns={'Name': 'Organization'}),
                    use_container_width=True,
                    hide_index=True
                )
        
        st.subheader("Common Relationships")
        if data['common'].empty:
            st.info(f"No common {rel_type} found")
        else:
            st.dataframe(
                data['common'].rename(columns={
                    f'Name_{asn_a}': f'AS{asn_a} Name',
                    f'Name_{asn_b}': f'AS{asn_b} Name'
                }),
                use_container_width=True,
                hide_index=True
            )
    
    def _display_debug_info(self):
        if self.debug_mode:
            with st.expander("Debug Information"):
                st.subheader("Raw API Responses")
                st.code(log_stream.getvalue())

if __name__ == "__main__":
    app = AppInterface()
    app.run()