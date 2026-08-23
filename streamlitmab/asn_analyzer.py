import csv
import os
import logging
import requests
from collections import deque, defaultdict
from itertools import product
from typing import List, Tuple, Dict
import pandas as pd

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class EnhancedASNAnalyzer:
    def __init__(self, base_dir="data"):
        self.asn_data: Dict[str, Dict] = {}
        self.relationship_cache: Dict[str, Dict[str, List[dict]]] = defaultdict(dict)
        self.country_index: Dict[str, List[str]] = defaultdict(list)
        self.BASE_DIR = base_dir
        self.TRACEROUTE_CSV = os.path.join(base_dir, "traceroutes_geo_enriched.csv")
        os.makedirs(self.BASE_DIR, exist_ok=True)

    def load_asn_data(self, df: pd.DataFrame = None):
        """
        Load ASN data from CSV if available, otherwise from the provided DataFrame.
        """
        if os.path.exists(self.TRACEROUTE_CSV):
            self._load_from_csv()
        elif df is not None:
            self._load_from_dataframe(df)
        else:
            raise FileNotFoundError("No ASN data source available")

    def _load_from_dataframe(self, df: pd.DataFrame):
        logger.info("Loading ASN data from DataFrame")
        for _, row in df.iterrows():
            asn = str(row.get('asn', '')).strip()
            country = str(row.get('country_code', '')).strip()
            if asn and country:
                self.asn_data[asn] = {
                    'country': country,
                    'org': str(row.get('asn_org', '')).strip(),
                    'ip': str(row.get('ip_address', '')).strip()
                }
                self.country_index[country].append(asn)
        self._save_to_csv(df)

    def _save_to_csv(self, df: pd.DataFrame):
        df.to_csv(self.TRACEROUTE_CSV, index=False)
        logger.info(f"Saved enriched data to {self.TRACEROUTE_CSV}")

    def _load_from_csv(self):
        logger.info(f"Loading ASN data from {self.TRACEROUTE_CSV}")
        try:
            with open(self.TRACEROUTE_CSV, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    asn = row['asn'].strip()
                    country = row['country_code'].strip()
                    if asn and country:
                        self.asn_data[asn] = {
                            'country': country,
                            'org': row.get('asn_org', '').strip(),
                            'ip': row.get('ip_address', '').strip()
                        }
                        self.country_index[country].append(asn)
        except Exception as e:
            logger.error(f"Failed to load ASN data: {str(e)}")
            raise

    def get_relationship_details(self, asn: str, rel_type: str) -> List[dict]:
        """
        Get upstream or downstream relationships for a given ASN.
        Caches results to avoid redundant file reads.
        """
        if asn in self.relationship_cache and rel_type in self.relationship_cache[asn]:
            return self.relationship_cache[asn][rel_type]

        rel_file = os.path.join(self.BASE_DIR, f"ASN_{asn}", f"{rel_type}.csv")
        relationships = []
        
        try:
            if os.path.exists(rel_file):
                with open(rel_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        rel_asn = row['asn'].strip()
                        if rel_asn not in self.asn_data:
                            self._add_new_asn(rel_asn, row)
                        relationships.append(self._format_relationship(row, rel_type, asn))
                self.relationship_cache[asn][rel_type] = relationships
        except Exception as e:
            logger.error(f"Error reading {rel_type} for AS{asn}: {str(e)}")
        
        return relationships

    def _add_new_asn(self, asn: str, data: dict):
        self.asn_data[asn] = {
            'country': data.get('country_code', '').strip(),
            'org': data.get('name', '').strip(),
            'ip': ''
        }
        if self.asn_data[asn]['country']:
            self.country_index[self.asn_data[asn]['country']].append(asn)

    def _format_relationship(self, row: dict, rel_type: str, source_asn: str) -> dict:
        return {
            'asn': row['asn'].strip(),
            'name': row.get('name', '').strip(),
            'country': row.get('country_code', '').strip(),
            'type': row.get('type', '').strip(),
            'rel_type': rel_type,
            'source_asn': source_asn
        }

    def find_hidden_direct_link(self, source_asn: str, target_asn: str) -> List[List[str]]:
        """
        Check if a hidden direct link exists between source and target ASNs using relationship data.
        """
        src_up = self.get_relationship_details(source_asn, "upstreams")
        src_down = self.get_relationship_details(source_asn, "downstreams")
        tgt_up = self.get_relationship_details(target_asn, "upstreams")
        tgt_down = self.get_relationship_details(target_asn, "downstreams")
        
        src_candidates = defaultdict(set)
        for rel in src_up + src_down:
            src_candidates[rel['asn']].add(rel['rel_type'])
            
        tgt_candidates = defaultdict(set)
        for rel in tgt_up + tgt_down:
            tgt_candidates[rel['asn']].add(rel['rel_type'])
            
        common_candidates = set(src_candidates.keys()) & set(tgt_candidates.keys())
        valid_paths = []
        
        for candidate in common_candidates:
            src_types = src_candidates[candidate]
            tgt_types = tgt_candidates[candidate]
            if {"upstreams", "downstreams"} <= src_types.union(tgt_types):
                valid_paths.append([source_asn, candidate, target_asn])
                
        return valid_paths

    def find_smart_path(self, source_asn: str, target_asn: str) -> Tuple[List[List[str]], int]:
        """
        Find paths from source_asn to target_asn using BFS and return found paths and a peer count.
        """
        max_paths = 5  # Limit to a maximum number of paths found
        queue = deque([(source_asn, [source_asn])])
        found_paths = []
        visited = set([source_asn])
        peer_counter = 0

        while queue and len(found_paths) < max_paths:
            current_asn, path = queue.popleft()
            if current_asn == target_asn:
                found_paths.append(path)
                continue

            # Get neighbors from upstreams and downstreams
            upstreams = self.get_relationship_details(current_asn, "upstreams")
            downstreams = self.get_relationship_details(current_asn, "downstreams")
            neighbors = set(rel['asn'] for rel in (upstreams + downstreams))

            for neighbor in neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    peer_counter += 1
                    new_path = path + [neighbor]
                    if neighbor == target_asn:
                        found_paths.append(new_path)
                    else:
                        queue.append((neighbor, new_path))
        return found_paths, peer_counter

    def explain_path(self, path: List[str]):
        """
        Print out details about the ASN path.
        """
        explanation = " → ".join(path)
        logger.info(f"Path Explanation: {explanation}")
        print(f"Path Explanation: {explanation}")
