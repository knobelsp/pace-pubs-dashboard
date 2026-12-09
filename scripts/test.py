import json
with open("docs/data.json") as f:
    data = json.load(f)
print(f"Total: {data['total_publications']}, h-index: {data['overall_h_index']}")
print(json.dumps(data["publications"][0], indent=2))

from pacepubs.bibtex_io import load_bib
from pacepubs.candidates_io import load_candidates_json

print("Accepted:", len(load_bib("data/pace_publications.bib")))
print("Rejected:", len(load_candidates_json("data/candidates_rejected.json")))