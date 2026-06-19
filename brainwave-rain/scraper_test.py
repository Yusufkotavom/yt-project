import requests
import re
import json

def scrape_epidemic_search(term):
    url = f"https://www.epidemicsound.com/sound-effects/search/?term={term.replace(' ', '%20')}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    print(f"Fetching: {url}")
    response = requests.get(url, headers=headers)
    
    if response.status_code != 200:
        print(f"Failed to fetch page. Status: {response.status_code}")
        return

    # Look for track UUIDs in the HTML
    # Pattern: /sound-effects/tracks/[uuid]
    uuids = re.findall(r'/sound-effects/tracks/([a-f0-9\-]{36})', response.text)
    uuids = list(set(uuids)) # Unique
    
    if not uuids:
        print("No UUIDs found in raw HTML. The page might be heavily obfuscated or requires JS.")
        # Try looking for a JSON state object
        json_blobs = re.findall(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', response.text)
        if json_blobs:
            try:
                data = json.loads(json_blobs[0])
                # We could traverse the nested dictionary here to find tracks
                print("Found __NEXT_DATA__ JSON blob. Processing...")
                # Simple string search in the blob if nested structure is complex
                uuids = re.findall(r'[a-f0-9\-]{36}', json_blobs[0])
                uuids = [u for u in uuids if len(u) == 36 and u.count('-') == 4]
                uuids = list(set(uuids))
            except:
                pass

    if uuids:
        print(f"Found {len(uuids)} potential track IDs:")
        for uid in uuids:
            print(f"https://www.epidemicsound.com/sound-effects/tracks/{uid}/")
    else:
        print("Scraping failed.")

if __name__ == "__main__":
    scrape_epidemic_search("Rain tent")
