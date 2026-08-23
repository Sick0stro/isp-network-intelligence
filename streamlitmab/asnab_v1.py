import streamlit as st
import requests
import pandas as pd
import time
import io
import zipfile
import plotly.graph_objects as go

# --- Helper Functions ---

def get_with_retries(url, timeout=15, retries=3):
    """
    Attempts to GET the given URL up to 'retries' times.
    """
    for attempt in range(retries):
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            if attempt < retries - 1:
                time.sleep(1)  # Brief pause before retrying
            else:
                raise e

@st.cache_data(show_spinner=False)
def fetch_asn_all_data(asn):
    """
    Fetch all available data for a given ASN from the BGPView API.
    Retrieves data from: Summary, Prefixes, Peers, Upstreams, Downstreams, and Ixs.
    """
    endpoints = {
        "Summary": "",
        "Prefixes": "/prefixes",
        "Peers": "/peers",
        "Upstreams": "/upstreams",
        "Downstreams": "/downstreams",
        "Ixs": "/ixs"
    }
    base_url = f"https://api.bgpview.io/asn/{asn}"
    results = {}
    
    for section, endpoint in endpoints.items():
        url = base_url + endpoint
        try:
            response = get_with_retries(url, timeout=15, retries=3)
            json_data = response.json()
            results[section] = json_data.get("data", None)
        except Exception as e:
            st.error(f"Error fetching {section} for ASN {asn}: {e}")
            results[section] = None
    return results

def process_section(section, data):
    """
    Convert raw API data into a Pandas DataFrame.
    
    - Summary: Converts dictionary to a one-row DataFrame.
    - Prefixes, Peers, Upstreams, Downstreams: Merges IPv4 and IPv6 entries.
    - Ixs: Converts list to DataFrame.
    """
    if data is None:
        return None
    if section == "Summary":
        return pd.DataFrame([data])
    elif section == "Prefixes":
        ipv4 = data.get("ipv4_prefixes", [])
        ipv6 = data.get("ipv6_prefixes", [])
        return pd.DataFrame(ipv4 + ipv6)
    elif section == "Peers":
        ipv4 = data.get("ipv4_peers", [])
        ipv6 = data.get("ipv6_peers", [])
        return pd.DataFrame(ipv4 + ipv6)
    elif section == "Upstreams":
        ipv4 = data.get("ipv4_upstreams", [])
        ipv6 = data.get("ipv6_upstreams", [])
        return pd.DataFrame(ipv4 + ipv6)
    elif section == "Downstreams":
        ipv4 = data.get("ipv4_downstreams", [])
        ipv6 = data.get("ipv6_downstreams", [])
        return pd.DataFrame(ipv4 + ipv6)
    elif section == "Ixs":
        return pd.DataFrame(data)
    else:
        return None

def create_zip_download(data, asn):
    """
    Create a zip file in memory containing CSVs for each data section.
    """
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for section, json_data in data.items():
            df = process_section(section, json_data)
            if df is not None and not df.empty:
                csv_string = df.to_csv(index=False)
                filename = f"{asn}_{section}.csv"
                zf.writestr(filename, csv_string)
    zip_buffer.seek(0)
    return zip_buffer

def combined_summary(data_a, data_b, asn_a, asn_b):
    """
    Build combined overview DataFrames that merge key summary data and endpoint counts
    for both ASNs.
    """
    # Build combined summary from the Summary endpoint.
    summary_a = data_a.get("Summary", {})
    summary_b = data_b.get("Summary", {})
    summary_fields = ["asn", "name", "country_code", "allocated"]
    combined_summary_list = []
    for asn_data, asn_label in zip([summary_a, summary_b], [asn_a, asn_b]):
        if asn_data:
            row = {field: asn_data.get(field, "N/A") for field in summary_fields}
            row["ASN_Input"] = asn_label
            combined_summary_list.append(row)
    combined_summary_df = pd.DataFrame(combined_summary_list)
    
    def count_endpoints(data, ipv4_key, ipv6_key):
        if data:
            return len(data.get(ipv4_key, [])) + len(data.get(ipv6_key, []))
        return 0
    
    endpoints = {
        "Prefixes": ("ipv4_prefixes", "ipv6_prefixes"),
        "Peers": ("ipv4_peers", "ipv6_peers"),
        "Upstreams": ("ipv4_upstreams", "ipv6_upstreams"),
        "Downstreams": ("ipv4_downstreams", "ipv6_downstreams")
    }
    
    counts = {"Endpoint": [], f"Count_{asn_a}": [], f"Count_{asn_b}": []}
    for ep, keys in endpoints.items():
        counts["Endpoint"].append(ep)
        counts[f"Count_{asn_a}"].append(count_endpoints(data_a.get(ep), keys[0], keys[1]))
        counts[f"Count_{asn_b}"].append(count_endpoints(data_b.get(ep), keys[0], keys[1]))
    
    counts["Endpoint"].append("Ixs")
    counts[f"Count_{asn_a}"].append(len(data_a.get("Ixs", [])) if data_a.get("Ixs") else 0)
    counts[f"Count_{asn_b}"].append(len(data_b.get("Ixs", [])) if data_b.get("Ixs") else 0)
    
    combined_counts_df = pd.DataFrame(counts)
    
    return combined_summary_df, combined_counts_df

def advanced_insights(data_a, data_b, asn_a, asn_b):
    """
    Generate advanced insights:
    - A grouped bar chart comparing endpoint counts.
    - A table of differences.
    - Identify common relationships (intersection) for Peers, Upstreams, Downstreams, and Ixs.
    """
    # Calculate counts for endpoints
    endpoints = {
        "Prefixes": ("ipv4_prefixes", "ipv6_prefixes"),
        "Peers": ("ipv4_peers", "ipv6_peers"),
        "Upstreams": ("ipv4_upstreams", "ipv6_upstreams"),
        "Downstreams": ("ipv4_downstreams", "ipv6_downstreams")
    }
    counts_a = {}
    counts_b = {}
    
    # Ixs counts (direct list)
    counts_a["Ixs"] = len(data_a.get("Ixs", [])) if data_a.get("Ixs") else 0
    counts_b["Ixs"] = len(data_b.get("Ixs", [])) if data_b.get("Ixs") else 0
    
    for ep, keys in endpoints.items():
        counts_a[ep] = (len(data_a.get(ep, {}).get(keys[0], [])) +
                        len(data_a.get(ep, {}).get(keys[1], []))) if data_a.get(ep) else 0
        counts_b[ep] = (len(data_b.get(ep, {}).get(keys[0], [])) +
                        len(data_b.get(ep, {}).get(keys[1], []))) if data_b.get(ep) else 0

    # Create grouped bar chart comparing endpoint counts.
    categories = list(counts_a.keys())
    fig = go.Figure(data=[
        go.Bar(name=f"ASN {asn_a}", x=categories, y=[counts_a[ep] for ep in categories]),
        go.Bar(name=f"ASN {asn_b}", x=categories, y=[counts_b[ep] for ep in categories])
    ])
    fig.update_layout(barmode='group', title="Endpoint Counts Comparison",
                      xaxis_title="Endpoint Type", yaxis_title="Count")
    
    # Create a DataFrame to show differences.
    diff_data = {"Endpoint": categories,
                 f"Diff (ASN {asn_a} - ASN {asn_b})": [counts_a[ep] - counts_b[ep] for ep in categories]}
    diff_df = pd.DataFrame(diff_data)
    
    # Identify common relationships for Peers, Upstreams, Downstreams, and Ixs.
    common_results = {}
    for section in ["Peers", "Upstreams", "Downstreams", "Ixs"]:
        df_a = process_section(section, data_a.get(section))
        df_b = process_section(section, data_b.get(section))
        if df_a is not None and df_b is not None and not df_a.empty and not df_b.empty:
            if section in ["Peers", "Upstreams", "Downstreams"]:
                if "asn" in df_a.columns and "asn" in df_b.columns:
                    # Compute intersection of unique ASNs.
                    common_asns = set(df_a["asn"]).intersection(set(df_b["asn"]))
                    if common_asns:
                        common_a = df_a[df_a["asn"].isin(common_asns)]
                        common_b = df_b[df_b["asn"].isin(common_asns)]
                        # Merge the common data for a consolidated view.
                        common = pd.merge(common_a, common_b, on="asn", suffixes=('_a', '_b'))
                        common_results[section] = common
            elif section == "Ixs":
                if "ix_id" in df_a.columns and "ix_id" in df_b.columns:
                    common_ix = set(df_a["ix_id"]).intersection(set(df_b["ix_id"]))
                    if common_ix:
                        common_a = df_a[df_a["ix_id"].isin(common_ix)]
                        common_b = df_b[df_b["ix_id"].isin(common_ix)]
                        common = pd.merge(common_a, common_b, on="ix_id", suffixes=('_a', '_b'))
                        common_results[section] = common

    return fig, diff_df, common_results

# --- Main App ---

def main():
    st.title("Advanced ASN BGP Data Analysis Pipeline")
    st.write(
        """
        This app fetches comprehensive BGP data for two ASNs, organizes the raw data, 
        and then performs deep analysis to reveal valuable insights. Explore the tabs below:
        - **ASN A Data / ASN B Data:** Raw data for each ASN.
        - **Combined Overview:** Summary and endpoint counts.
        - **Advanced Analysis:** In-depth insights including comparison charts and common relationships.
        """
    )
    
    # Input Section
    asn_a = st.text_input("Enter ASN A", "328200")
    asn_b = st.text_input("Enter ASN B", "37558")
    
    if st.button("Fetch Data"):
        with st.spinner("Fetching ASN A data..."):
            data_a = fetch_asn_all_data(asn_a)
        with st.spinner("Fetching ASN B data..."):
            data_b = fetch_asn_all_data(asn_b)
        
        # Store ZIP files in session state (to avoid recalculation on re-run)
        if "zip_file_a" not in st.session_state:
            st.session_state.zip_file_a = create_zip_download(data_a, asn_a)
        if "zip_file_b" not in st.session_state:
            st.session_state.zip_file_b = create_zip_download(data_b, asn_b)
        
        # Create multiple tabs for organization.
        tab_asn_a, tab_asn_b, tab_combined, tab_advanced = st.tabs(
            ["ASN A Data", "ASN B Data", "Combined Overview", "Advanced Analysis"]
        )
        
        # ASN A Data Tab
        with tab_asn_a:
            st.header(f"Data for ASN A: {asn_a}")
            st.download_button(label="Download ASN A Data as ZIP", 
                               data=st.session_state.zip_file_a, 
                               file_name=f"{asn_a}_data.zip", 
                               mime="application/zip", key="download_a")
            for section, data in data_a.items():
                with st.expander(f"{section} Data", expanded=False):
                    df = process_section(section, data)
                    if df is not None and not df.empty:
                        st.dataframe(df)
                    else:
                        st.write("No data available.")
        
        # ASN B Data Tab
        with tab_asn_b:
            st.header(f"Data for ASN B: {asn_b}")
            st.download_button(label="Download ASN B Data as ZIP", 
                               data=st.session_state.zip_file_b, 
                               file_name=f"{asn_b}_data.zip", 
                               mime="application/zip", key="download_b")
            for section, data in data_b.items():
                with st.expander(f"{section} Data", expanded=False):
                    df = process_section(section, data)
                    if df is not None and not df.empty:
                        st.dataframe(df)
                    else:
                        st.write("No data available.")
        
        # Combined Overview Tab
        with tab_combined:
            st.header("Combined Overview")
            st.subheader("Summary Comparison")
            combined_summary_df, combined_counts_df = combined_summary(data_a, data_b, asn_a, asn_b)
            if not combined_summary_df.empty:
                st.dataframe(combined_summary_df)
            else:
                st.write("No summary data available.")
            
            st.subheader("Endpoint Counts")
            st.dataframe(combined_counts_df)
        
        # Advanced Analysis Tab
        with tab_advanced:
            st.header("Advanced Analysis and Deep Insights")
            st.subheader("Endpoint Counts Comparison")
            bar_chart, diff_df, common_results = advanced_insights(data_a, data_b, asn_a, asn_b)
            st.plotly_chart(bar_chart, use_container_width=True)
            
            st.subheader("Endpoint Count Differences")
            st.dataframe(diff_df)
            
            st.subheader("Common Relationships Between ASNs")
            if common_results:
                for section, df in common_results.items():
                    with st.expander(f"Common {section}", expanded=False):
                        if df is not None and not df.empty:
                            st.dataframe(df)
                        else:
                            st.write(f"No common {section} found.")
            else:
                st.write("No common relationships found between the two ASNs.")
            
            st.write(
                """
                **Insights:**  
                - The grouped bar chart shows the differences in the number of prefixes, peers, upstreams, downstreams, and Ixs.  
                - The table of differences quantifies these gaps.  
                - Common relationships (shared peers, upstreams, downstreams, or Ixs) may indicate overlapping network connectivity.
                Use these insights as a starting point for deeper network analysis.
                """
            )

if __name__ == '__main__':
    main()
