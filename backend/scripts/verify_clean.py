import json

with open("data/structured/books/48-laws-of-power_structured.json", "r", encoding="utf-8") as f:
    data = json.load(f)

for chapter in data["parts"][0]["chapters"]:
    content = chapter["content"]
    law = chapter["law_number"]
    has_image = "Image:" in content or "Image." in content
    has_authority = "Authority:" in content
    has_reversal = "REVERSAL" in content or "RE VE RSAL" in content or "Reversal" in content
    has_keys = "KEYS TO POWER" in content or "Keys to Power" in content
    has_observance = "OBSERVANCE" in content
    has_transgression = "TRANSGRESSION" in content
    
    markers = []
    if has_observance: markers.append("OBS")
    if has_transgression: markers.append("TRANS")
    if has_keys: markers.append("KEYS")
    if has_image: markers.append("IMG")
    if has_authority: markers.append("AUTH")
    if has_reversal: markers.append("REV")
    
    joined = " ".join(markers)
    print(f"  Law {law:2d}: {len(content):6d} chars | {joined}")
