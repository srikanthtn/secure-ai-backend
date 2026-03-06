import requests
import json
import os

key = "scr_d20466388165f97dd34a41d20be4"
profile_url = "https://www.linkedin.com/in/williamhgates"

url = "https://v3.scrapetable.com/linkedin/people"
params = {
    "key": key,
    "profileUrl": profile_url,
    "includeRecentActivity": "true",
    "includePosts": "true"
}

print(f"Fetching from {url}...")
response = requests.get(url, params=params)

if response.status_code == 200:
    data = response.json()
    with open("sample_scrape.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print("Success! Data written to sample_scrape.json")
    
    # Print the top-level keys of the person object
    if "person" in data:
        person = data["person"]
        print("\nTop-level fields for Person:")
        for k, v in person.items():
            if isinstance(v, list):
                print(f" - {k}: List ({len(v)} items)")
            elif isinstance(v, dict):
                print(f" - {k}: Dict")
            else:
                short_val = str(v)[:50] + "..." if len(str(v)) > 50 else str(v)
                print(f" - {k}: {short_val}")
else:
    print(f"Failed: {response.status_code}")
    print(response.text)
