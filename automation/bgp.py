import os
import csv
import requests

def create_directory(asn):
    """Create a folder named 'ASN_<asn>' if it doesn't exist."""
    folder_name = f"ASN_{asn}"
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)
    return folder_name

def fetch_api_data(asn):
    base_api = f"https://api.bgpview.io/asn/{asn}"
    endpoints = {
        "Summary": "",
        "Prefixes": "/prefixes",
        "Peers": "/peers",
        "Upstreams": "/upstreams",
        "Downstreams": "/downstreams",
        "Ixs": "/ixs"
    }
    
    folder_path = create_directory(asn)
    
    for section, endpoint in endpoints.items():
        url = base_api + endpoint
        print(f"Fetching {section} from: {url}")
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()  # Raise an exception for HTTP errors.
            data = response.json()
            
            if section == "Summary":
                summary = data.get("data", {})
                file_path = os.path.join(folder_path, "summary.csv")
                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    fieldnames = [
                        "asn", "name", "description_short", "country_code", 
                        "website", "traffic_estimation", "traffic_ratio", 
                        "email_contacts", "owner_address"
                    ]
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerow({
                        "asn": summary.get("asn"),
                        "name": summary.get("name"),
                        "description_short": summary.get("description_short"),
                        "country_code": summary.get("country_code"),
                        "website": summary.get("website"),
                        "traffic_estimation": summary.get("traffic_estimation"),
                        "traffic_ratio": summary.get("traffic_ratio"),
                        "email_contacts": ";".join(summary.get("email_contacts", [])),
                        "owner_address": ";".join(summary.get("owner_address", []))
                    })
                print(f"✅ {section} written to {file_path}")
            
            elif section == "Prefixes":
                prefixes_data = data.get("data", {})
                ipv4_prefixes = prefixes_data.get("ipv4_prefixes", [])
                ipv6_prefixes = prefixes_data.get("ipv6_prefixes", [])
                records = []
                for prefix in ipv4_prefixes:
                    record = {
                        "type": "IPv4",
                        "prefix": prefix.get("prefix"),
                        "ip": prefix.get("ip"),
                        "cidr": prefix.get("cidr"),
                        "roa_status": prefix.get("roa_status"),
                        "name": prefix.get("name"),
                        "description": prefix.get("description"),
                        "country_code": prefix.get("country_code"),
                        "parent_prefix": prefix.get("parent", {}).get("prefix", "")
                    }
                    records.append(record)
                for prefix in ipv6_prefixes:
                    record = {
                        "type": "IPv6",
                        "prefix": prefix.get("prefix"),
                        "ip": prefix.get("ip"),
                        "cidr": prefix.get("cidr"),
                        "roa_status": prefix.get("roa_status"),
                        "name": prefix.get("name"),
                        "description": prefix.get("description"),
                        "country_code": prefix.get("country_code"),
                        "parent_prefix": prefix.get("parent", {}).get("prefix", "")
                    }
                    records.append(record)
                file_path = os.path.join(folder_path, "prefixes.csv")
                if records:
                    fieldnames = ["type", "prefix", "ip", "cidr", "roa_status", "name", "description", "country_code", "parent_prefix"]
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(records)
                    print(f"✅ {section} written to {file_path}")
                else:
                    print(f"⚠️ No data available for {section}")
            
            elif section == "Peers":
                peers_data = data.get("data", {})
                ipv4_peers = peers_data.get("ipv4_peers", [])
                ipv6_peers = peers_data.get("ipv6_peers", [])
                records = []
                for peer in ipv4_peers:
                    rec = {
                        "type": "IPv4",
                        "asn": peer.get("asn"),
                        "name": peer.get("name"),
                        "description": peer.get("description"),
                        "country_code": peer.get("country_code")
                    }
                    records.append(rec)
                for peer in ipv6_peers:
                    rec = {
                        "type": "IPv6",
                        "asn": peer.get("asn"),
                        "name": peer.get("name"),
                        "description": peer.get("description"),
                        "country_code": peer.get("country_code")
                    }
                    records.append(rec)
                file_path = os.path.join(folder_path, "peers.csv")
                if records:
                    fieldnames = ["type", "asn", "name", "description", "country_code"]
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(records)
                    print(f"✅ {section} written to {file_path}")
                else:
                    print(f"⚠️ No data available for {section}")
            
            elif section == "Upstreams":
                upstreams_data = data.get("data", {})
                ipv4_upstreams = upstreams_data.get("ipv4_upstreams", [])
                ipv6_upstreams = upstreams_data.get("ipv6_upstreams", [])
                records = []
                for up in ipv4_upstreams:
                    rec = {
                        "type": "IPv4",
                        "asn": up.get("asn"),
                        "name": up.get("name"),
                        "description": up.get("description"),
                        "country_code": up.get("country_code")
                    }
                    records.append(rec)
                for up in ipv6_upstreams:
                    rec = {
                        "type": "IPv6",
                        "asn": up.get("asn"),
                        "name": up.get("name"),
                        "description": up.get("description"),
                        "country_code": up.get("country_code")
                    }
                    records.append(rec)
                file_path = os.path.join(folder_path, "upstreams.csv")
                if records:
                    fieldnames = ["type", "asn", "name", "description", "country_code"]
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(records)
                    print(f"✅ {section} written to {file_path}")
                else:
                    print(f"⚠️ No data available for {section}")
            
            elif section == "Downstreams":
                downstreams_data = data.get("data", {})
                ipv4_downstreams = downstreams_data.get("ipv4_downstreams", [])
                ipv6_downstreams = downstreams_data.get("ipv6_downstreams", [])
                records = []
                for down in ipv4_downstreams:
                    rec = {
                        "type": "IPv4",
                        "asn": down.get("asn"),
                        "name": down.get("name"),
                        "description": down.get("description"),
                        "country_code": down.get("country_code")
                    }
                    records.append(rec)
                for down in ipv6_downstreams:
                    rec = {
                        "type": "IPv6",
                        "asn": down.get("asn"),
                        "name": down.get("name"),
                        "description": down.get("description"),
                        "country_code": down.get("country_code")
                    }
                    records.append(rec)
                file_path = os.path.join(folder_path, "downstreams.csv")
                if records:
                    fieldnames = ["type", "asn", "name", "description", "country_code"]
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(records)
                    print(f"✅ {section} written to {file_path}")
                else:
                    print(f"⚠️ No data available for {section}")
            
            elif section == "Ixs":
                ixs_data = data.get("data", [])
                records = []
                for ix in ixs_data:
                    rec = {
                        "ix_id": ix.get("ix_id"),
                        "name": ix.get("name"),
                        "name_full": ix.get("name_full"),
                        "country_code": ix.get("country_code"),
                        "city": ix.get("city"),
                        "ipv4_address": ix.get("ipv4_address"),
                        "ipv6_address": ix.get("ipv6_address"),
                        "speed": ix.get("speed")
                    }
                    records.append(rec)
                file_path = os.path.join(folder_path, "ixs.csv")
                if records:
                    fieldnames = ["ix_id", "name", "name_full", "country_code", "city", "ipv4_address", "ipv6_address", "speed"]
                    with open(file_path, "w", newline="", encoding="utf-8") as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(records)
                    print(f"✅ {section} written to {file_path}")
                else:
                    print(f"⚠️ No data available for {section}")
                    
        except requests.exceptions.RequestException as e:
            print(f"❌ Failed to fetch {section}: {e}")
        except Exception as e:
            print(f"❌ Unexpected error processing {section}: {e}")
        print("=" * 80 + "\n")

if __name__ == "__main__":
    asn = "3320"  # Hardcoded ASN
    fetch_api_data(asn)
