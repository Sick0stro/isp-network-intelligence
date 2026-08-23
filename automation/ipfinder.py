import csv
import geoip2.database
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def enrich_with_all_geoip(input_file, output_file, city_db_path, country_db_path, asn_db_path):
    """
    Reads the input CSV file, looks up geo information for each IP address using:
      - GeoLite2-City for city-level details,
      - GeoLite2-Country for country and continent,
      - GeoLite2-ASN for autonomous system info.
    Writes an enriched CSV with additional columns.
    """
    # Open the three GeoLite2 databases
    city_reader = geoip2.database.Reader(city_db_path)
    country_reader = geoip2.database.Reader(country_db_path)
    asn_reader = geoip2.database.Reader(asn_db_path)
    
    with open(input_file, newline='', encoding='utf-8') as infile:
        reader = csv.DictReader(infile)
        # Append new columns for geo-enriched data
        fieldnames = reader.fieldnames + [
            "city", "country_city", "subdivision", "postal_code", "latitude", "longitude",
            "country", "continent",
            "asn", "asn_org"
        ]
        
        with open(output_file, "w", newline='', encoding='utf-8') as outfile:
            writer = csv.DictWriter(outfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for row in reader:
                ip = row.get("ip_address", "").strip()
                if ip:
                    # Lookup using GeoLite2-City
                    try:
                        city_response = city_reader.city(ip)
                        row["city"] = city_response.city.name if city_response.city.name else ""
                        row["country_city"] = city_response.country.name if city_response.country.name else ""
                        if city_response.subdivisions:
                            # Take the first subdivision's English name, if available
                            row["subdivision"] = city_response.subdivisions[0].names.get("en", "")
                        else:
                            row["subdivision"] = ""
                        row["postal_code"] = city_response.postal.code if city_response.postal.code else ""
                        row["latitude"] = city_response.location.latitude if city_response.location.latitude else ""
                        row["longitude"] = city_response.location.longitude if city_response.location.longitude else ""
                    except Exception as e:
                        logging.warning("GeoLite2-City lookup failed for IP %s: %s", ip, e)
                        row["city"] = ""
                        row["country_city"] = ""
                        row["subdivision"] = ""
                        row["postal_code"] = ""
                        row["latitude"] = ""
                        row["longitude"] = ""
                    
                    # Lookup using GeoLite2-Country
                    try:
                        country_response = country_reader.country(ip)
                        row["country"] = country_response.country.name if country_response.country.name else ""
                        row["continent"] = country_response.continent.name if country_response.continent.name else ""
                    except Exception as e:
                        logging.warning("GeoLite2-Country lookup failed for IP %s: %s", ip, e)
                        row["country"] = ""
                        row["continent"] = ""
                    
                    # Lookup using GeoLite2-ASN
                    try:
                        asn_response = asn_reader.asn(ip)
                        row["asn"] = asn_response.autonomous_system_number if asn_response.autonomous_system_number else ""
                        row["asn_org"] = asn_response.autonomous_system_organization if asn_response.autonomous_system_organization else ""
                    except Exception as e:
                        logging.warning("GeoLite2-ASN lookup failed for IP %s: %s", ip, e)
                        row["asn"] = ""
                        row["asn_org"] = ""
                else:
                    # For rows without an IP, set geo fields to blank.
                    row["city"] = ""
                    row["country_city"] = ""
                    row["subdivision"] = ""
                    row["postal_code"] = ""
                    row["latitude"] = ""
                    row["longitude"] = ""
                    row["country"] = ""
                    row["continent"] = ""
                    row["asn"] = ""
                    row["asn_org"] = ""
                
                writer.writerow(row)
                logging.info("Processed IP: %s", ip)
    
    # Close all the database readers.
    city_reader.close()
    country_reader.close()
    asn_reader.close()
    
    logging.info("GeoIP enrichment completed. Results saved to '%s'", output_file)

def main():
    # Update these paths if necessary.
    input_file = r"M:\NEW_ISP\automation\traceroute_analysis_results.csv"  # Input CSV with traceroute results
    output_file = r"M:\NEW_ISP\automation\traceroute_geo_enriched_results.csv"  # Output file with geo info
    city_db_path = r"M:\NEW_ISP\automation\geo_data\GeoLite2-City.mmdb"
    country_db_path = r"M:\NEW_ISP\automation\geo_data\GeoLite2-Country.mmdb"
    asn_db_path = r"M:\NEW_ISP\automation\geo_data\GeoLite2-ASN.mmdb"
    
    enrich_with_all_geoip(input_file, output_file, city_db_path, country_db_path, asn_db_path)

if __name__ == "__main__":
    main()
