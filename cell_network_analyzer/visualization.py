import requests
import time

import os as _os
from pathlib import Path as _Path
_envf = _Path(__file__).resolve().parent / '.env'
if _envf.exists():
    for _ln in _envf.read_text(encoding='utf-8').splitlines():
        _ln = _ln.strip()
        if _ln and not _ln.startswith('#') and '=' in _ln:
            _k, _v = _ln.split('=', 1)
            _os.environ.setdefault(_k.strip(), _v.strip())

# Your API key
os.environ.get("OPENCELLID_API_KEY", "")

# Base URL for the OpenCelliD API
base_url = 'https://www.opencellid.org/cell/getInArea'

# Function to generate smaller bounding boxes
def generate_bboxes(lat_min, lon_min, lat_max, lon_max, step=0.01):
    bboxes = []
    lat = lat_min
    while lat < lat_max:
        lon = lon_min
        while lon < lon_max:
            bboxes.append([lat, lon, lat + step, lon + step])
            lon += step
        lat += step
    return bboxes

# Almehashi land bounding box
lat_min = 32.1333  # Approximate latitude
lon_min = 20.1083  # Approximate longitude
lat_max = 32.1333 + 0.01  # Adjusted latitude
lon_max = 20.1083 + 0.01  # Adjusted longitude

# Generate smaller bounding boxes
bboxes = generate_bboxes(lat_min, lon_min, lat_max, lon_max, step=0.01)

# Collect data from each bounding box
all_data = []

for bbox in bboxes:
    bbox_str = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
    params = {
        'key': api_key,
        'BBOX': bbox_str,
        'mcc': '606',  # Mobile Country Code for Libya
        'radio': 'GSM',  # Replace with your desired radio type
        'format': 'json'  # Specify the output format
    }
    response = requests.get(base_url, params=params)
    if response.status_code == 200:
        try:
            data = response.json()
            print(f"Response for BBOX {bbox_str}:")
            print(data)  # Print the entire response to understand its structure
        except requests.exceptions.JSONDecodeError:
            print(f"Error: Unable to decode JSON response for BBOX {bbox_str}")
    else:
        print(f"Error: Received status code {response.status_code} for BBOX {bbox_str}")
    time.sleep(1)  # Add a delay to avoid hitting the rate limit

# Print the collected data
print(all_data)
