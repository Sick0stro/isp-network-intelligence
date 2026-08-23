import requests
import json
import csv
from rich import print
from rich.json import JSON

# Define API URL and fetch data
url = "https://www.globalbackbone.tisparkle.com/api/get_initial_data"
response = requests.get(url)
data = response.json()

# Pretty-print the JSON using rich (for terminal display)
print(JSON.from_data(data))

# Save the pretty JSON to a file
pretty_json = json.dumps(data, indent=4, sort_keys=True)
with open("globalbackbone_data_pretty.json", "w") as outfile:
    outfile.write(pretty_json)
print("\nData has been saved to 'globalbackbone_data_pretty.json'.")

# Write CSV for assets_categories if available
assets_categories = data.get("assets_categories", [])
if assets_categories:
    with open("globalbackbone_assets_categories.csv", "w", newline="") as csvfile:
        # Use the keys of the first dictionary as column names
        fieldnames = assets_categories[0].keys()
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for row in assets_categories:
            writer.writerow(row)
    print("CSV data has been saved to 'globalbackbone_assets_categories.csv'.")

# Write CSV for cities if available
cities = data.get("cities", [])
if cities:
    # Create a union of keys from all city objects to cover possible missing keys
    fieldnames = set()
    for city in cities:
        fieldnames.update(city.keys())
    fieldnames = sorted(list(fieldnames))
    
    with open("globalbackbone_cities.csv", "w", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for city in cities:
            # For nested lists like "assets", convert them to JSON strings
            if "assets" in city and isinstance(city["assets"], list):
                city["assets"] = json.dumps(city["assets"])
            writer.writerow(city)
    print("CSV data has been saved to 'globalbackbone_cities.csv'.")
