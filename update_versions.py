"""Keeps versions.json up to date. Runs in GitHub Actions.

Normal run (every 6 hours):
  - reads each mod's newest version from Nexus Mods (needs nexus_id > 0
    and the NEXUS_API_KEY secret) and updates "latest" and "url".
  - when a mod gets a NEW version on Nexus, it is marked as tested on the
    game's current Steam build (you test before you upload).

Mark-tested run (the "Mark mods as tested" button):
  python update_versions.py --mark-tested <game version or blank> <mods>
  - blank game version = the game's current Steam build number.
  - mods = "all" or a comma list of names/GUIDs, e.g. "Easy Delete, Free Cam".
"""
import json
import os
import re
import sys
import urllib.request

GAME = "farmtogether2"
STEAM_APP = "2418520"
PATH = "versions.json"
UA = {"User-Agent": "TurtlesModHub-VersionList/1.1", "Accept": "application/json"}


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def steam_build():
    """Current public Steam build number of the game, or None."""
    try:
        d = get_json(f"https://api.steamcmd.net/v1/info/{STEAM_APP}")
        return str(d["data"][STEAM_APP]["depots"]["branches"]["public"]["buildid"])
    except Exception as e:
        print(f"could not read the game's Steam build: {e}")
        return None


def add_tested(mod, value):
    tested = mod.setdefault("tested", [])
    if value and value not in tested:
        tested.append(value)
        return True
    return False


def load():
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def save(data):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def update_from_nexus(data):
    key = os.environ.get("NEXUS_API_KEY", "").strip()
    if not key:
        print("NEXUS_API_KEY secret is missing: skipping Nexus check")
        return False
    build = None
    changed = False
    for guid, mod in data["mods"].items():
        mod_id = int(mod.get("nexus_id") or 0)
        if mod_id <= 0:
            continue
        try:
            info = get_json(f"https://api.nexusmods.com/v1/games/{GAME}/mods/{mod_id}.json",
                            {"apikey": key})
        except Exception as e:  # one bad mod must not stop the rest
            print(f"{guid}: could not read Nexus mod {mod_id}: {e}")
            continue
        version = str(info.get("version") or "").strip().lstrip("vV")
        if version and not re.fullmatch(r"\d+(\.\d+){1,3}", version):
            print(f"{guid}: Nexus version box says '{version}', which is not like 1.2.3: ignored")
            version = ""
        url = f"https://www.nexusmods.com/{GAME}/mods/{mod_id}"
        if version and version != mod.get("latest"):
            print(f"{guid}: new version {mod.get('latest')} -> {version}")
            mod["latest"] = version
            changed = True
            build = build or steam_build()
            if add_tested(mod, build):
                print(f"{guid}: marked tested on Steam build {build}")
        if mod.get("url") != url:
            mod["url"] = url
            changed = True
    return changed


def mark_tested(data, game_version, which):
    value = (game_version or "").strip() or steam_build()
    if not value:
        sys.exit("No game version given and the Steam build could not be read")
    wanted = [w.strip().lower() for w in (which or "all").split(",") if w.strip()]
    changed = False
    for guid, mod in data["mods"].items():
        names = {guid.lower(), str(mod.get("name", "")).lower()}
        if "all" in wanted or names & set(wanted):
            if add_tested(mod, value):
                print(f"{guid}: marked tested on {value}")
                changed = True
    return changed


if __name__ == "__main__":
    data = load()
    if len(sys.argv) >= 2 and sys.argv[1] == "--mark-tested":
        changed = mark_tested(data, sys.argv[2] if len(sys.argv) > 2 else "",
                              sys.argv[3] if len(sys.argv) > 3 else "all")
    else:
        changed = update_from_nexus(data)
    if changed:
        save(data)
        print("versions.json updated")
    else:
        print("no changes")
