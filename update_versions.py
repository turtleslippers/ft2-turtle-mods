"""Updates "latest" and "url" in versions.json from Nexus Mods.

Runs in GitHub Actions. Reads the Nexus API key from the NEXUS_API_KEY
secret. Only mods with a nexus_id above 0 are checked. The "tested" lists
are never touched: edit those by hand after testing a game patch.
"""
import json
import os
import sys
import urllib.request

GAME = "farmtogether2"
PATH = "versions.json"

key = os.environ.get("NEXUS_API_KEY", "").strip()
if not key:
    sys.exit("NEXUS_API_KEY secret is missing")

with open(PATH, encoding="utf-8") as f:
    data = json.load(f)

changed = False
for guid, mod in data["mods"].items():
    mod_id = int(mod.get("nexus_id") or 0)
    if mod_id <= 0:
        continue
    req = urllib.request.Request(
        f"https://api.nexusmods.com/v1/games/{GAME}/mods/{mod_id}.json",
        headers={"apikey": key, "Accept": "application/json",
                 "User-Agent": "TurtlesModHub-VersionList/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            info = json.load(r)
    except Exception as e:  # one bad mod must not stop the rest
        print(f"{guid}: could not read Nexus mod {mod_id}: {e}")
        continue
    version = str(info.get("version") or "").strip().lstrip("vV")
    url = f"https://www.nexusmods.com/{GAME}/mods/{mod_id}"
    if version and version != mod.get("latest"):
        print(f"{guid}: latest {mod.get('latest')} -> {version}")
        mod["latest"] = version
        changed = True
    if mod.get("url") != url:
        mod["url"] = url
        changed = True

if changed:
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("versions.json updated")
else:
    print("no changes")
