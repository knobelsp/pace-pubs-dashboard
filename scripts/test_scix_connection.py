print("SCRIPT STARTED")

# %% Imports
import os
import requests
from dotenv import load_dotenv

# %% Load environment variables from .env
load_dotenv()

token = os.getenv("SCIX_API_TOKEN")

if token is None:
    raise ValueError("SCIX_API_TOKEN not found - check your .env file")

print(f"Token loaded: {token[:6]}... (showing first 6 characters only)")

# %% Minimal test query against the SciX/ADS Search API
url = "https://api.adsabs.harvard.edu/v1/search/query"

headers = {
    "Authorization": f"Bearer {token}"
}

params = {
    "q": "PACE satellite ocean color",
    "fl": "title,author,year,citation_count,doctype,bibcode",
    "rows": 5
}

response = requests.get(url, headers=headers, params=params)

print(f"Status code: {response.status_code}")

if response.status_code == 200:
    data = response.json()
    docs = data["response"]["docs"]
    print(f"Found {data['response']['numFound']} total matches, showing {len(docs)}:\n")
    for doc in docs:
        print(f"- {doc.get('title', ['(no title)'])[0]} ({doc.get('year')}) "
              f"[{doc.get('doctype')}] citations={doc.get('citation_count')}")
else:
    print("Error response:")
    print(response.text)