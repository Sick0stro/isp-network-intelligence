import re
import json

def extract_cellular_data(input_file, output_file):
    with open(input_file, 'r', encoding='utf-8', errors='ignore') as infile:
        data = infile.read()

    # Regular expressions to find JSON entries related to cellular network information and geocoding
    pattern_cell_info = r'\{[^{}]*"cells":\[[^\]]*\][^{}]*\}'
    pattern_subscriptions = r'\{"event":"subscriptionsChanged"[^{}]*\}'
    pattern_sim_state = r'\{"event":"simStateChanged"[^{}]*\}'
    pattern_geocode = r'\{"event":"geocoder"[^{}]*\}'
    pattern_location_change = r'\{[^{}]*"event":"change"[^{}]*\}'

    # Combined pattern to match any of the relevant entries
    combined_pattern = f'({pattern_cell_info})|({pattern_subscriptions})|({pattern_sim_state})|({pattern_geocode})|({pattern_location_change})'

    # Find all matches in the data
    matches = re.findall(combined_pattern, data, re.DOTALL)

    extracted_data = []

    for idx, match_group in enumerate(matches):
        # match_group is a tuple where each element corresponds to a group in the combined pattern
        match = next((item for item in match_group if item), None)  # Find the non-empty match in the group

        try:
            # Clean up the JSON string
            json_str = match.strip()
            # Remove any unwanted control characters
            json_str = re.sub(r'[\x00-\x1F\x7F-\x9F]', '', json_str)
            # Replace any non-standard quotation marks with standard ones
            json_str = json_str.replace("ä", '"').replace("ü", '}').replace("Ä", '{').replace("Ü", '}')
            # Ensure quotes are properly formatted
            json_str = re.sub(r"'", '"', json_str)

            # Attempt to parse JSON
            parsed_json = json.loads(json_str)

            # Filter for relevant information based on 'event' or presence of 'cells'
            if 'cells' in parsed_json:
                parsed_json = {
                    "subId": parsed_json.get("subId"),
                    "slotId": parsed_json.get("slotId"),
                    "default": parsed_json.get("default"),
                    "cells": [
                        {
                            "type": cell.get("type"),
                            "lac": cell.get("lac"),
                            "ci": cell.get("ci"),
                            "mcc": cell.get("mcc"),
                            "mnc": cell.get("mnc"),
                            "psc": cell.get("psc"),
                            "uarfcn": cell.get("uarfcn"),
                            "dbm": cell.get("dbm"),
                            "ecno": cell.get("ecno")
                        }
                        for cell in parsed_json.get("cells", [])
                    ],
                    "event": parsed_json.get("event")
                }
            elif parsed_json.get('event') == 'subscriptionsChanged':
                parsed_json = {
                    "event": parsed_json.get("event"),
                    "activeModemCount": parsed_json.get("activeModemCount"),
                    "defaultDataSubscriptionId": parsed_json.get("defaultDataSubscriptionId"),
                    "defaultSubscriptionId": parsed_json.get("defaultSubscriptionId"),
                    "defaultVoiceSubscriptionId": parsed_json.get("defaultVoiceSubscriptionId"),
                    "defaultSmsSubscriptionId": parsed_json.get("defaultSmsSubscriptionId"),
                    "subscriptions": parsed_json.get("subscriptions"),
                    "listener": parsed_json.get("listener")
                }
            elif parsed_json.get('event') == 'simStateChanged':
                parsed_json = {
                    "event": parsed_json.get("event"),
                    "state": parsed_json.get("state")
                }
            elif parsed_json.get('event') == 'geocoder':
                parsed_json = {
                    "event": parsed_json.get("event"),
                    "address": parsed_json.get("address"),
                    "countryCode": parsed_json.get("countryCode"),
                    "countryName": parsed_json.get("countryName"),
                    "locality": parsed_json.get("locality"),
                    "sub-locality": parsed_json.get("sub-locality"),
                    "featureName": parsed_json.get("featureName"),
                    "admin": parsed_json.get("admin"),
                    "search-timestamp": parsed_json.get("search-timestamp"),
                    "search-latitude": parsed_json.get("search-latitude"),
                    "search-longitude": parsed_json.get("search-longitude"),
                    "latitude": parsed_json.get("latitude"),
                    "longitude": parsed_json.get("longitude")
                }
            elif parsed_json.get('event') == 'change' and 'latitude' in parsed_json and 'longitude' in parsed_json:
                parsed_json = {
                    "event": parsed_json.get("event"),
                    "latitude": parsed_json.get("latitude"),
                    "longitude": parsed_json.get("longitude"),
                    "time": parsed_json.get("time"),
                    "provider": parsed_json.get("provider"),
                    "accuracy": parsed_json.get("accuracy"),
                    "altitude": parsed_json.get("altitude"),
                    "bearing": parsed_json.get("bearing"),
                    "speed": parsed_json.get("speed"),
                    "time-string": parsed_json.get("time-string")
                }
            extracted_data.append(parsed_json)
        except json.JSONDecodeError as e:
            print(f"Failed to parse JSON object at index {idx}: {e}")
            continue

    if extracted_data:
        # Write the extracted data to the output file in JSON format
        with open(output_file, 'w', encoding='utf-8') as outfile:
            json.dump(extracted_data, outfile, ensure_ascii=False, indent=4)
        print(f"Extracted data has been saved to {output_file}")
    else:
        print("No valid data was extracted.")

input_file = r'M:\NEW_ISP\network_guro\test.log'  # Your log file path
output_file = 'testextracted_cellular_data.json'  # Output JSON file path

extract_cellular_data(input_file, output_file)
