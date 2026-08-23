import csv
import re
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def parse_traceroute(traceroute_output):
    """
    Given the traceroute output as a multiline string, parse each hop line and return a list of dictionaries.
    Each dictionary contains:
      - hop_number
      - hostname
      - ip_address
      - latency_1, latency_2, latency_3
      - average_latency (computed from any numeric latency values)
      - timeout ("Yes" if any latency is "*" or the hop indicates a timeout)
    """
    hop_data = []
    hop_line_pattern = re.compile(
        r'^(\d+)\s+((?:\d+ ms|\*))\s+((?:\d+ ms|\*))\s+((?:\d+ ms|\*))\s+(.+)$'
    )
    
    lines = traceroute_output.strip().splitlines()
    logging.info("Parsing traceroute output with %d lines.", len(lines))
    
    for line in lines:
        line = line.strip()
        if not line:
            continue

        match = hop_line_pattern.match(line)
        if not match:
            logging.debug("Skipping non-hop line: %s", line)
            continue

        hop_number = match.group(1)
        latency1 = match.group(2)
        latency2 = match.group(3)
        latency3 = match.group(4)
        host_field = match.group(5)

        # Process latency fields.
        latencies_raw = [latency1, latency2, latency3]
        numeric_latencies = []
        for lat in latencies_raw:
            if lat == "*":
                continue
            try:
                value = float(lat.replace("ms", "").strip())
                numeric_latencies.append(value)
            except ValueError:
                continue

        if numeric_latencies:
            avg = sum(numeric_latencies) / len(numeric_latencies)
            average_latency = f"{avg:.2f} ms"
        else:
            average_latency = ""

        timeout_flag = any(lat == "*" for lat in latencies_raw) or ("Request timed out" in host_field)

        # Process host_field to extract hostname and ip_address.
        hostname = ""
        ip_address = ""
        if "Request timed out" in host_field:
            hostname = ""
            ip_address = ""
        elif '[' in host_field and ']' in host_field:
            parts = host_field.split('[')
            hostname = parts[0].strip()
            ip_address = parts[1].split(']')[0].strip()
        else:
            ip_match = re.match(r'^(\d{1,3}\.){3}\d{1,3}$', host_field)
            if ip_match:
                ip_address = host_field
            else:
                hostname = host_field

        hop_entry = {
            "hop_number": hop_number,
            "hostname": hostname,
            "ip_address": ip_address,
            "latency_1": latency1,
            "latency_2": latency2,
            "latency_3": latency3,
            "average_latency": average_latency,
            "timeout": "Yes" if timeout_flag else "No"
        }
        logging.debug("Parsed hop %s: %s", hop_number, hop_entry)
        hop_data.append(hop_entry)
    
    logging.info("Finished parsing traceroute output. Total hops parsed: %d", len(hop_data))
    return hop_data

def main():
    input_file = r"M:\NEW_ISP\automation\traceroutes.csv"
    output_file = r"M:\NEW_ISP\automation\traceroute_analysis_results.csv"

    all_results = []

    try:
        with open(input_file, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            logging.info("Opened input file '%s'.", input_file)
            for row in reader:
                domain = row["Domain"].strip()
                traceroute_output = row["Traceroute Output"]
                logging.info("Processing domain: %s", domain)
                hops = parse_traceroute(traceroute_output)
                for hop in hops:
                    hop["domain"] = domain
                    all_results.append(hop)
    except Exception as e:
        logging.error("Error reading input file: %s", e)
        return

    fieldnames = [
        "domain", "hop_number", "hostname", "ip_address",
        "latency_1", "latency_2", "latency_3", "average_latency", "timeout"
    ]
    try:
        with open(output_file, "w", newline='', encoding='utf-8') as outfile:
            writer = csv.DictWriter(outfile, fieldnames=fieldnames)
            writer.writeheader()
            for result in all_results:
                writer.writerow(result)
        logging.info("Parsed traceroute data has been written to '%s'", output_file)
    except Exception as e:
        logging.error("Error writing output file: %s", e)

if __name__ == "__main__":
    main()
