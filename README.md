# isp-network-intelligence

**Measuring an ISP before building one — a BGP, traceroute, and cellular measurement workspace for a Libyan ISP venture.**

## Overview

Before committing capital to an ISP venture in Libya, this workspace was built to answer one question with data instead of assumptions: *how does traffic actually move through Libyan networks, and where does it break?*

It combines four layers of network intelligence gathered over a multi-month campaign:

1. **Active traceroute measurement** — good-day vs bad-day capture runs from multiple machines and locations
2. **BGP/ASN automation** — crawlers for peering relationships, upstreams/downstreams, and backbone topology from public routing data sources
3. **A Network Path Analyzer app** — interactive Streamlit tool that traces routes live, geolocates every hop, and infers AS-level paths with hidden-peering detection
4. **Cellular coverage mapping** — GSM tower datasets mapped to KML overlays and OpenCellID-based visualizations

## The Problem

In Libya's connectivity market, "the internet is slow" is a daily complaint — but nobody could say *which hop* was slow, *whose* transit was failing, or *what* a properly engineered alternative would look like. ISPs make million-dollar transit and peering decisions on folklore. This project set out to replace folklore with measurements.

## The Solution

### Network Path Analyzer (`streamlitmab/`)

The core application. Paste a target, and it:

- Runs `traceroute` natively per-OS and parses every hop into structured data
- Enriches each IP with city/country/ASN via MaxMind GeoLite2 databases
- Renders the full path as an interactive Plotly globe/map
- Maintains a local ASN relationship store (upstreams/downstreams CSVs) and runs **smart-path inference**: BFS over known relationships with bidirectional edge validation, plus a **hidden direct-link detector** that checks whether two ASNs share unadvertised peering candidates

The path-inference design born here — relationship store + hidden-peering detection + smart-path search — was later rebuilt and hardened as [tracerpro](https://github.com/Sick0stro/tracerpro), which validated it against observed routes and exposed exactly where provider-hierarchy inference breaks down on settlement-free peering.

### Measurement campaign (`dataset_good_bad_day/`, root CSVs)

Traceroute captures from distinct machines/locations during good and bad internet days — including captures from inside the affected network vs outside — forming the raw material for hop-level fault analysis. The traceroute→CSV pipeline (`automation/tracer_to_csv.py`, `traceroute_analysis.py`) normalizes outputs and enriches them with GeoIP data.

### ASN/backbone automation (`automation/`)

Crawlers for public routing data: peer relationships per ASN (`asnpeer.py`), BGP topology dumps (`bgp.py`), bulk ASN prefix extraction (`dumpasn.py`), plus domain/IP intelligence lookups. Output feeds the analyzer's relationship store; two key Libyan ASNs' full relationship graphs ship as JSON samples at the repo root.

### Cellular layer (`cell_network_analyzer/`, root KML)

GSM tower data → KML for Google Earth / Cesium overlay, cell-tower CSVs with metadata, and an OpenCellID-backed visualization script. A real-time monitor (`streamlitmab/network_monitor.py`) adds IsolationForest-based anomaly scoring over network telemetry.

## Impact

No published metrics — this was private venture research, never productized. Its measurable legacy is methodological: the measurement campaign and path-inference engine that started here became the foundation of tracerpro's 117k-ASN dataset and its validation findings.

## My Role

Sole builder: tooling, crawlers, analyzer app, measurement protocol, and dataset collection.

## Technology

Python · Streamlit · Plotly (mapbox/globe) · geoip2 / MaxMind GeoLite2 · pandas · requests · scikit-learn (IsolationForest) · XML/KML processing · bgpview-style public routing APIs

## Engineering Highlights

- Cross-platform traceroute execution with subprocess isolation and timeout handling
- Temp-file lifecycle management for GeoLite2 database uploads in a stateless web-app context
- BFS path search over a locally cached ASN graph with relationship-type awareness (provider/peer) and candidate-overlap hidden-link detection
- Resumable, file-per-ASN crawl layout that later scaled to tens of thousands of ASNs in tracerpro
- Good/bad-day experimental design: same targets, different conditions, multiple vantage points

## Challenges

- GeoIP enrichment at interactive latency forced caching layers between the UI and the mmdb files
- Public relationship exports are incomplete by nature — the analyzer had to be designed around *absent* data, which is precisely what made the hidden-peering detector necessary
- Traceroute output parsing across OS variants and flaky hops (timeouts mid-path)

## Current Status

**Archived / superseded** — active development moved to [tracerpro](https://github.com/Sick0stro/tracerpro), which contains the hardened engine, validation benchmarks against observed routes, and documented findings on peering-vs-transit inference.

## What This Demonstrates

- Building measurement infrastructure before making infrastructure decisions
- Designing around incomplete public data instead of assuming clean datasets
- The full arc from ad-hoc scripts → structured campaign → purpose-built analysis app → extractable research engine

---

*GeoLite2 databases are licensed by MaxMind and are not included in this repository. Datasets are provided as collected during the 2025 campaign.*
