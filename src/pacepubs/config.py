"""
config.py

Shared YAML configuration loading.
"""

import yaml


def load_yaml_config(path):
    """Load and return a YAML file as a dict."""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_search_terms_config(path="configs/search_terms.yml"):
    return load_yaml_config(path)


def load_mission_config(path="configs/mission_config.yml"):
    return load_yaml_config(path)

def load_categories_config(path="configs/categories.yml"):
    return load_yaml_config(path)