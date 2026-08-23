import os
import time
import requests
import re

# Source URL for ASN list
ASN_LIST_URL = "https://bgp.potaroo.net/cidr/autnums.html"
BGPVIEW_API = "https://api.bgpview.io/asn/"
DUMP_FOLDER = "dumpasn"  # Main folder for storing ASN data

def get_all_asns():
    """Fetch all ASNs from Potaroo BGP Report."""
    try:
        response = requests.get(ASN_LIST_URL, timeout=15)
        response.raise_for_status()
        text_data = response.text

        # Extract ASNs using regex
        asn_list = re.findall(r'AS(\d+)', text_data)
        return list(set(asn_list))  # Remove duplicates
    except requests.RequestException as e:
        print(f"❌ Failed to fetch ASN list: {e}")
        return []

def create_directory(asn):
    """Create a directory inside 'dumpasn' for the ASN if it doesn't exist."""
    folder_path = os.path.join(DUMP_FOLDER, f"ASN_{asn}")
    os.makedirs(folder_path, exist_ok=True)
    return folder_path

def fetch_asn_data(asn):
    """Fetch ASN details from BGPView API and save as JSON."""
    url = f"{BGPVIEW_API}{asn}"
    folder_path = create_directory(asn)

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        file_path = os.path.join(folder_path, f"{asn}.json")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(response.text)

        print(f"✅ Data saved for ASN {asn} -> {file_path}")
    except requests.RequestException as e:
        print(f"❌ Failed to fetch data for ASN {asn}: {e}")
    except Exception as e:
        print(f"❌ Unexpected error with ASN {asn}: {e}")

    time.sleep(1)  # Avoid rate limits

if __name__ == "__main__":
    os.makedirs(DUMP_FOLDER, exist_ok=True)  # Create the main dump folder

    asns = get_all_asns()

    if asns:
        print(f"✅ Found {len(asns)} ASNs. Starting download automatically...")

        for asn in asns:
            fetch_asn_data(asn)

        print("🎉 Download completed! All data saved in 'dumpasn' folder.")
    else:
        print("⚠️ No ASNs found. Exiting.")
