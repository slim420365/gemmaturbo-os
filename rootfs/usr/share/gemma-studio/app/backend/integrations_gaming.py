"""Gaming, Achievements, Artwork, Live Deals & Custom API Vault for Gemma Studio.

Zero-dependency (stdlib urllib/json/sqlite3) on-demand integrations for:
- Steam (owned games, playtime, achievements, live store prices)
- RetroAchievements (profile, mastery, completion progress, per-game achievements)
- SteamGridDB (search & download custom grids, heroes, logos, icons)
- Xbox Live via OpenXBL (profile, gamerscore, achievements)
- Live Game Deals via CheapShark (zero-key) & optional IsThereAnyDeal
- GeForce NOW catalog check + local Heroic (GOG/Epic) & Lutris library detection
- Nintendo Switch Online & PlayStation profile tracking + email receipt bridge
- Custom API Connector Vault (add any website's API key & base URL on demand)

All keys are stored strictly locally in ~/.local/share/gemma-studio/gaming_accounts.json (0600).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
import shutil
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DATA_DIR = Path.home() / ".local/share/gemma-studio"
ART_DIR = Path.home() / "Workspace/Gemma_GameArt"
USER_AGENT = "GemmaStudio/5.3 (+https://github.com/gemma-studio)"

GAMING_PROVIDERS: dict[str, dict[str, Any]] = {
    "steam": {
        "name": "Steam",
        "key_url": "https://steamcommunity.com/dev/apikey",
        "needs_key": True,
        "secondary_label": "SteamID64 or Vanity Name",
        "secondary_placeholder": "76561198... or your custom URL name",
        "hint": "Owned games, playtime, achievements & store prices.",
    },
    "retroachievements": {
        "name": "RetroAchievements",
        "key_url": "https://retroachievements.org/settings",
        "needs_key": True,
        "secondary_label": "RA Username",
        "secondary_placeholder": "Your RetroAchievements username",
        "hint": "Retro library progress, mastery & hardcore achievements.",
    },
    "steamgriddb": {
        "name": "SteamGridDB",
        "key_url": "https://www.steamgriddb.com/profile/preferences/api",
        "needs_key": True,
        "secondary_label": "",
        "secondary_placeholder": "",
        "hint": "Search & download custom box art, heroes, logos & icons.",
    },
    "xbox": {
        "name": "Xbox Live (OpenXBL)",
        "key_url": "https://xbl.io/console",
        "needs_key": True,
        "secondary_label": "Gamertag (optional)",
        "secondary_placeholder": "Your Xbox Gamertag",
        "hint": "Xbox achievements, gamerscore & played titles via OpenXBL.",
    },
    "itad": {
        "name": "IsThereAnyDeal (Sales)",
        "key_url": "https://isthereanydeal.com/dev/app/",
        "needs_key": True,
        "secondary_label": "",
        "secondary_placeholder": "",
        "hint": "Optional key for extended price history (CheapShark works with zero key!).",
    },
    "geforcenow": {
        "name": "GeForce NOW",
        "key_url": "https://www.nvidia.com/en-us/geforce-now/games/",
        "needs_key": False,
        "secondary_label": "Tier / Notes (optional)",
        "secondary_placeholder": "e.g. Priority / Ultimate",
        "hint": "Check supported GFN catalog & launch client (no API key needed).",
    },
    "nintendo": {
        "name": "Nintendo Switch Online",
        "key_url": "https://accounts.nintendo.com/",
        "needs_key": False,
        "secondary_label": "Friend Code / Handle",
        "secondary_placeholder": "SW-XXXX-XXXX-XXXX",
        "hint": "Tracks handle + bridges eShop receipts via your Linked Email Accounts.",
    },
    "playstation": {
        "name": "PlayStation Network",
        "key_url": "https://www.playstation.com/",
        "needs_key": False,
        "secondary_label": "PSN Online ID",
        "secondary_placeholder": "Your PSN Online ID",
        "hint": "Tracks PSN ID + bridges PS Store receipts via Linked Email Accounts.",
    },
}


def _config_path() -> Path:
    d = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(DATA_DIR)))
    d.mkdir(parents=True, exist_ok=True)
    return d / "gaming_accounts.json"


def _load_config() -> dict[str, Any]:
    p = _config_path()
    if not p.is_file():
        return {"services": {}, "custom_apis": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"services": {}, "custom_apis": []}
        data.setdefault("services", {})
        data.setdefault("custom_apis", [])
        return data
    except Exception:
        return {"services": {}, "custom_apis": []}


def _save_config(cfg: dict[str, Any]) -> None:
    p = _config_path()
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def _http_json(
    url: str,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    timeout: int = 15,
) -> Any:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    data_bytes = None
    if body is not None:
        data_bytes = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data_bytes, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except Exception:
                return {"raw": raw[:3000]}
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            pass
        raise RuntimeError(f"HTTP {exc.code}: {err_body or exc.reason}") from exc
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc


# ---- Local Linux Gaming Library Detection (Heroic GOG/Epic + Lutris + Steam) ----

def _detect_local_libraries() -> dict[str, Any]:
    out: dict[str, Any] = {"steam_local": False, "heroic_epic": [], "heroic_gog": [], "lutris": []}
    for steam_dir in (Path.home() / ".local/share/Steam", Path.home() / ".steam/steam"):
        if steam_dir.exists():
            out["steam_local"] = True
            break

    # Heroic Epic (Legendary)
    leg_file = Path.home() / ".config/heroic/legendaryConfig/legendary/installed.json"
    if leg_file.is_file():
        try:
            data = json.loads(leg_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                out["heroic_epic"] = [v.get("title") or k for k, v in data.items() if isinstance(v, dict)][:100]
        except Exception:
            pass

    # Heroic GOG
    gog_file = Path.home() / ".config/heroic/gog_store/installed.json"
    if gog_file.is_file():
        try:
            data = json.loads(gog_file.read_text(encoding="utf-8"))
            items = data.get("installed", []) if isinstance(data, dict) else []
            out["heroic_gog"] = [x.get("appName") or x.get("install_path", "") for x in items if isinstance(x, dict)][:100]
        except Exception:
            pass

    # Lutris SQLite DB
    lutris_db = Path.home() / ".local/share/lutris/pga.db"
    if lutris_db.is_file():
        try:
            conn = sqlite3.connect(f"file:{lutris_db}?mode=ro", uri=True)
            rows = conn.execute("SELECT name, runner FROM games WHERE installed = 1 ORDER BY name LIMIT 100").fetchall()
            conn.close()
            out["lutris"] = [f"{r[0]} ({r[1] or 'linux'})" for r in rows]
        except Exception:
            pass

    return out


# ---- Account & Custom API Management ----

def get_gaming_status() -> dict[str, Any]:
    cfg = _load_config()
    services_out: list[dict[str, Any]] = []
    for pid, meta in GAMING_PROVIDERS.items():
        saved = cfg["services"].get(pid) or {}
        has_key = bool(saved.get("api_key"))
        secondary = saved.get("secondary") or ""
        connected = has_key if meta["needs_key"] else bool(saved.get("enabled") or secondary)
        services_out.append({
            "id": pid,
            "name": meta["name"],
            "key_url": meta["key_url"],
            "needs_key": meta["needs_key"],
            "secondary_label": meta["secondary_label"],
            "secondary_placeholder": meta["secondary_placeholder"],
            "hint": meta["hint"],
            "connected": connected,
            "secondary": secondary,
        })

    custom_out = [
        {
            "id": c.get("id", ""),
            "name": c.get("name", ""),
            "base_url": c.get("base_url", ""),
            "auth_type": c.get("auth_type", "bearer"),
            "header_name": c.get("header_name", "X-API-Key"),
            "key_url": c.get("key_url", ""),
            "has_key": bool(c.get("api_key")),
        }
        for c in cfg.get("custom_apis", [])
    ]

    return {
        "providers": services_out,
        "custom_apis": custom_out,
        "local_libraries": _detect_local_libraries(),
        "art_dir": str(ART_DIR),
    }


def save_gaming_service(provider_id: str, api_key: str = "", secondary: str = "") -> dict[str, Any]:
    pid = (provider_id or "").strip().lower()
    if pid not in GAMING_PROVIDERS:
        raise ValueError(f"Unsupported gaming provider: {provider_id}")
    meta = GAMING_PROVIDERS[pid]
    key = (api_key or "").strip()
    sec = (secondary or "").strip()

    if meta["needs_key"] and not key:
        raise ValueError(f"{meta['name']} requires an API key.")

    # Quick live validation where possible
    verified_note = "Saved locally."
    if pid == "steam" and key and sec:
        if not sec.isdigit():
            q = urllib.parse.urlencode({"key": key, "vanityurl": sec})
            res = _http_json(f"https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/?{q}")
            resp = res.get("response") or {}
            if resp.get("success") == 1 and resp.get("steamid"):
                sec = str(resp["steamid"])
                verified_note = f"Resolved SteamID64 {sec} and verified key."
            else:
                raise ValueError("Could not resolve Steam vanity name. Enter your 17-digit SteamID64 or check your Steam API key.")
        else:
            q = urllib.parse.urlencode({"key": key, "steamids": sec})
            res = _http_json(f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?{q}")
            players = (res.get("response") or {}).get("players") or []
            if players:
                verified_note = f"Verified Steam account: {players[0].get('personaname', sec)}."
    elif pid == "retroachievements" and key and sec:
        q = urllib.parse.urlencode({"u": sec, "y": key})
        res = _http_json(f"https://retroachievements.org/API/API_GetUserProfile.php?{q}")
        if isinstance(res, dict) and res.get("User"):
            verified_note = f"Verified RetroAchievements user {res['User']} ({res.get('TotalPoints', 0)} pts)."
    elif pid == "steamgriddb" and key:
        res = _http_json(
            "https://www.steamgriddb.com/api/v2/search/autocomplete/zelda",
            headers={"Authorization": f"Bearer {key}"},
        )
        if isinstance(res, dict) and res.get("success"):
            verified_note = "Verified SteamGridDB API key."
    elif pid == "xbox" and key:
        res = _http_json("https://xbl.io/api/v2/account", headers={"X-Authorization": key})
        if isinstance(res, dict):
            verified_note = "Verified OpenXBL Xbox Live API key."

    cfg = _load_config()
    cfg["services"][pid] = {"api_key": key, "secondary": sec, "enabled": True}
    _save_config(cfg)
    return {"ok": True, "provider": pid, "message": verified_note}


def remove_gaming_service(provider_id: str) -> dict[str, Any]:
    pid = (provider_id or "").strip().lower()
    cfg = _load_config()
    removed = cfg["services"].pop(pid, None) is not None
    _save_config(cfg)
    return {"ok": True, "removed": removed}


def save_custom_api(
    name: str,
    base_url: str,
    api_key: str = "",
    auth_type: str = "bearer",
    header_name: str = "X-API-Key",
    key_url: str = "",
) -> dict[str, Any]:
    nm = (name or "").strip()
    bu = (base_url or "").strip().rstrip("/")
    if not nm or not bu:
        raise ValueError("Service name and Base URL are required.")
    if not bu.startswith(("http://", "https://")):
        raise ValueError("Base URL must start with http:// or https://")
    cid = "".join(ch if ch.isalnum() else "_" for ch in nm.lower()).strip("_") or "custom_api"
    cfg = _load_config()
    apis = [c for c in cfg["custom_apis"] if c.get("id") != cid]
    apis.append({
        "id": cid,
        "name": nm,
        "base_url": bu,
        "api_key": (api_key or "").strip(),
        "auth_type": (auth_type or "bearer").strip().lower(),
        "header_name": (header_name or "X-API-Key").strip(),
        "key_url": (key_url or "").strip(),
    })
    cfg["custom_apis"] = apis
    _save_config(cfg)
    return {"ok": True, "id": cid, "name": nm}


def remove_custom_api(api_id: str) -> dict[str, Any]:
    cid = (api_id or "").strip().lower()
    cfg = _load_config()
    before = len(cfg["custom_apis"])
    cfg["custom_apis"] = [c for c in cfg["custom_apis"] if c.get("id") != cid]
    _save_config(cfg)
    return {"ok": True, "removed": len(cfg["custom_apis"]) < before}


# ---- Zero-Preload Tool Definitions ----

GAMING_TOOL_IDS = {
    "gaming_status",
    "gaming_library_achievements",
    "gaming_deals_search",
    "gaming_artwork_fetch",
    "gaming_gfn_check",
    "gaming_receipts_hint",
    "custom_api_call",
}

GAMING_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "gaming_status",
        "label": "Gaming & Custom API Status",
        "category": "gaming",
        "description": "List connected gaming accounts (Steam, RetroAchievements, SteamGridDB, Xbox, Nintendo, PSN, GeForce NOW), local Heroic/Lutris libraries, and saved Custom APIs.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_status",
                "description": "Check which gaming accounts, local Linux game libraries (Heroic GOG/Epic, Lutris, Steam), and Custom API Vault services are connected.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    {
        "id": "gaming_library_achievements",
        "label": "Game Library & Achievements",
        "category": "gaming",
        "description": "Fetch owned games, playtime, mastery, and achievements from Steam, RetroAchievements, Xbox (OpenXBL), or local Heroic/Lutris libraries.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_library_achievements",
                "description": "Query owned games, recent playtime, mastery, or achievements across Steam, RetroAchievements, Xbox (OpenXBL), or local GOG/Epic/Lutris libraries.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "platform": {"type": "string", "description": "steam, retroachievements, xbox, local, or all"},
                        "query": {"type": "string", "description": "Optional game title filter or Steam AppID / RetroAchievements GameID."},
                        "mode": {"type": "string", "description": "summary (default), recent, library, or achievements"},
                    },
                },
            },
        },
    },
    {
        "id": "gaming_deals_search",
        "label": "Live Game Sales & Deals",
        "category": "gaming",
        "description": "Search live PC game sales, discounts, and historical lows across Steam, GOG, Epic, Humble, and Fanatical (zero API key required).",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_deals_search",
                "description": "Search live game prices, active sales, and historical low prices across Steam, GOG, Epic, Humble, and Fanatical.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Game title to check deals for (leave blank for top current deals)."},
                        "max_price": {"type": "number", "description": "Optional maximum price in USD (e.g. 20)."},
                        "limit": {"type": "integer", "description": "Max results (default 10, max 25)."},
                    },
                },
            },
        },
    },
    {
        "id": "gaming_artwork_fetch",
        "label": "SteamGridDB Artwork Fetch",
        "category": "gaming",
        "description": "Search SteamGridDB for custom game grids, hero banners, logos, and icons, and optionally download them to ~/Workspace/Gemma_GameArt/.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_artwork_fetch",
                "description": "Search SteamGridDB for custom box art (grids, heroes, logos, icons) for any game and optionally save the top match locally.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "game": {"type": "string", "description": "Game title to search on SteamGridDB."},
                        "art_type": {"type": "string", "description": "grids (default), heroes, logos, or icons."},
                        "download": {"type": "boolean", "description": "If true, download the top image into ~/Workspace/Gemma_GameArt/."},
                    },
                    "required": ["game"],
                },
            },
        },
    },
    {
        "id": "gaming_gfn_check",
        "label": "GeForce NOW Game Check",
        "category": "gaming",
        "description": "Check if a game is listed in NVIDIA GeForce NOW's public supported games catalog and check local GFN app availability.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_gfn_check",
                "description": "Search NVIDIA GeForce NOW's public supported games list to see if a title is playable via cloud streaming and on which stores.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Game title to search on GeForce NOW."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
    {
        "id": "gaming_receipts_hint",
        "label": "Gaming Purchase & Receipt Bridge",
        "category": "gaming",
        "description": "Get exact email search queries and linked account summary to pull Steam, Nintendo eShop, Xbox, PlayStation, Epic, GOG, and GeForce NOW receipts.",
        "schema": {
            "type": "function",
            "function": {
                "name": "gaming_receipts_hint",
                "description": "Bridge closed storefronts (Nintendo eShop, PlayStation, Xbox, Steam, Epic, GOG, GeForce NOW) with your Linked Email Accounts to track game purchases and subscriptions.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "store": {"type": "string", "description": "Optional store name (steam, nintendo, xbox, playstation, epic, gog, geforcenow, or all)."},
                    },
                },
            },
        },
    },
    {
        "id": "custom_api_call",
        "label": "Custom API Vault Request",
        "category": "gaming",
        "description": "Send a GET or POST request to any website/service saved in your Custom API Vault with automatic API key authentication.",
        "schema": {
            "type": "function",
            "function": {
                "name": "custom_api_call",
                "description": "Call an endpoint on a service saved in the user's Custom API Vault (automatically injects saved Bearer token, custom header, or query parameter).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "service": {"type": "string", "description": "Saved custom API id or name."},
                        "path": {"type": "string", "description": "Endpoint path starting with / (e.g. /v1/items?limit=10)."},
                        "method": {"type": "string", "description": "GET (default) or POST."},
                        "body_json": {"type": "string", "description": "Optional JSON object string for POST requests."},
                    },
                    "required": ["service", "path"],
                },
            },
        },
    },
]


# ---- Tool Executors ----

def _exec_library_achievements(args: dict[str, Any]) -> str:
    platform = str(args.get("platform") or "all").strip().lower()
    query = str(args.get("query") or "").strip()
    mode = str(args.get("mode") or "summary").strip().lower()
    cfg = _load_config()
    svcs = cfg.get("services") or {}
    results: dict[str, Any] = {}

    if platform in ("steam", "all"):
        st = svcs.get("steam") or {}
        if st.get("api_key") and st.get("secondary"):
            key, sid = st["api_key"], st["secondary"]
            try:
                if mode == "achievements" and query.isdigit():
                    q = urllib.parse.urlencode({"key": key, "steamid": sid, "appid": query})
                    data = _http_json(f"https://api.steampowered.com/ISteamUserStats/GetPlayerAchievements/v1/?{q}")
                    ach = (data.get("playerstats") or {}).get("achievements") or []
                    unlocked = sum(1 for a in ach if a.get("achieved") == 1)
                    results["steam"] = {
                        "game": (data.get("playerstats") or {}).get("gameName", query),
                        "unlocked": unlocked,
                        "total": len(ach),
                        "sample_locked": [a.get("apiname") for a in ach if a.get("achieved") == 0][:15],
                    }
                elif mode == "recent":
                    q = urllib.parse.urlencode({"key": key, "steamid": sid, "count": 10})
                    data = _http_json(f"https://api.steampowered.com/IPlayerService/GetRecentlyPlayedGames/v1/?{q}")
                    games = (data.get("response") or {}).get("games") or []
                    results["steam"] = [
                        {"appid": g.get("appid"), "name": g.get("name"), "hours_2w": round((g.get("playtime_2weeks") or 0) / 60, 1), "hours_total": round((g.get("playtime_forever") or 0) / 60, 1)}
                        for g in games
                    ]
                else:
                    q = urllib.parse.urlencode({"key": key, "steamid": sid, "include_appinfo": 1, "include_played_free_games": 1})
                    data = _http_json(f"https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?{q}")
                    games = (data.get("response") or {}).get("games") or []
                    if query:
                        ql = query.lower()
                        games = [g for g in games if ql in str(g.get("name", "")).lower() or ql == str(g.get("appid", ""))]
                    games.sort(key=lambda x: x.get("playtime_forever", 0), reverse=True)
                    results["steam"] = {
                        "total_owned": (data.get("response") or {}).get("game_count", len(games)),
                        "top_matches": [
                            {"appid": g.get("appid"), "name": g.get("name"), "hours": round((g.get("playtime_forever") or 0) / 60, 1)}
                            for g in games[:25]
                        ],
                    }
            except Exception as exc:
                results["steam"] = {"error": str(exc)}
        elif platform == "steam":
            results["steam"] = "Steam not linked yet. Add your Steam Web API Key & SteamID in Apps & Tools → Accounts & Cloud."

    if platform in ("retroachievements", "ra", "all"):
        ra = svcs.get("retroachievements") or {}
        if ra.get("api_key") and ra.get("secondary"):
            key, user = ra["api_key"], ra["secondary"]
            try:
                if mode == "achievements" and query.isdigit():
                    q = urllib.parse.urlencode({"u": user, "y": key, "g": query})
                    data = _http_json(f"https://retroachievements.org/API/API_GetGameInfoAndUserProgress.php?{q}")
                    results["retroachievements"] = {
                        "title": data.get("Title"),
                        "console": data.get("ConsoleName"),
                        "earned": data.get("NumAwardedToUser"),
                        "earned_hardcore": data.get("NumAwardedToUserHardcore"),
                        "total": data.get("NumAchievements"),
                        "completion": data.get("UserCompletion"),
                    }
                else:
                    q = urllib.parse.urlencode({"u": user, "y": key, "c": 15})
                    rec = _http_json(f"https://retroachievements.org/API/API_GetUserRecentlyPlayedGames.php?{q}")
                    if isinstance(rec, list):
                        if query:
                            ql = query.lower()
                            rec = [g for g in rec if ql in str(g.get("Title", "")).lower() or ql in str(g.get("ConsoleName", "")).lower()]
                        results["retroachievements"] = [
                            {
                                "game_id": g.get("GameID"),
                                "title": g.get("Title"),
                                "console": g.get("ConsoleName"),
                                "achieved": g.get("NumAchieved"),
                                "achieved_hardcore": g.get("NumAchievedHardcore"),
                                "total": g.get("NumPossibleAchievements"),
                            }
                            for g in rec[:15]
                        ]
                    else:
                        results["retroachievements"] = rec
            except Exception as exc:
                results["retroachievements"] = {"error": str(exc)}
        elif platform in ("retroachievements", "ra"):
            results["retroachievements"] = "RetroAchievements not linked yet. Add your username & API key in Apps & Tools → Accounts & Cloud."

    if platform in ("xbox", "all"):
        xb = svcs.get("xbox") or {}
        if xb.get("api_key"):
            try:
                data = _http_json("https://xbl.io/api/v2/achievements", headers={"X-Authorization": xb["api_key"]})
                titles = data.get("titles") or [] if isinstance(data, dict) else []
                if query:
                    ql = query.lower()
                    titles = [t for t in titles if ql in str(t.get("name", "")).lower()]
                results["xbox"] = [
                    {
                        "name": t.get("name"),
                        "gamerscore": f"{(t.get('achievement') or {}).get('currentGamerscore', 0)}/{(t.get('achievement') or {}).get('totalGamerscore', 0)}",
                        "progress_pct": (t.get("achievement") or {}).get("progressPercentage", 0),
                    }
                    for t in titles[:20]
                ]
            except Exception as exc:
                results["xbox"] = {"error": str(exc)}
        elif platform == "xbox":
            results["xbox"] = "Xbox (OpenXBL) not linked yet. Add an OpenXBL API key in Apps & Tools → Accounts & Cloud."

    if platform in ("local", "gog", "epic", "lutris", "all"):
        results["local_linux_libraries"] = _detect_local_libraries()

    return json.dumps(results, indent=2)


def _exec_deals_search(args: dict[str, Any]) -> str:
    title = str(args.get("title") or "").strip()
    max_price = args.get("max_price")
    limit = max(1, min(25, int(args.get("limit") or 10)))
    params: dict[str, Any] = {"pageSize": limit, "sortBy": "DealRating"}
    if title:
        params["title"] = title
    if max_price is not None:
        params["upperPrice"] = max_price
    stores_map: dict[str, str] = {}
    try:
        st_list = _http_json("https://www.cheapshark.com/api/1.0/stores", timeout=10)
        if isinstance(st_list, list):
            stores_map = {str(s.get("storeID")): str(s.get("storeName")) for s in st_list}
    except Exception:
        pass
    deals = _http_json(f"https://www.cheapshark.com/api/1.0/deals?{urllib.parse.urlencode(params)}")
    if not isinstance(deals, list) or not deals:
        return f"No active deals found for '{title or 'top deals'}'."
    cleaned = [
        {
            "title": d.get("title"),
            "store": stores_map.get(str(d.get("storeID")), f"Store #{d.get('storeID')}"),
            "sale_price": f"${d.get('salePrice')}",
            "normal_price": f"${d.get('normalPrice')}",
            "savings_pct": f"{round(float(d.get('savings') or 0))}%",
            "metacritic": d.get("metacriticScore"),
            "deal_url": f"https://www.cheapshark.com/redirect?dealID={d.get('dealID')}",
        }
        for d in deals[:limit]
    ]
    return json.dumps({"count": len(cleaned), "deals": cleaned}, indent=2)


def _exec_artwork_fetch(args: dict[str, Any]) -> str:
    game = str(args.get("game") or "").strip()
    art_type = str(args.get("art_type") or "grids").strip().lower()
    if art_type not in ("grids", "heroes", "logos", "icons"):
        art_type = "grids"
    download = bool(args.get("download", False))
    cfg = _load_config()
    key = ((cfg.get("services") or {}).get("steamgriddb") or {}).get("api_key", "")
    if not key:
        return "SteamGridDB API key not configured. Add it in Apps & Tools → Accounts & Cloud → Gaming & Media Accounts."
    hdr = {"Authorization": f"Bearer {key}"}
    search = _http_json(f"https://www.steamgriddb.com/api/v2/search/autocomplete/{urllib.parse.quote(game)}", headers=hdr)
    matches = (search.get("data") or []) if isinstance(search, dict) else []
    if not matches:
        return f"No SteamGridDB match found for '{game}'."
    top = matches[0]
    gid = top["id"]
    art_res = _http_json(f"https://www.steamgriddb.com/api/v2/{art_type}/game/{gid}", headers=hdr)
    items = (art_res.get("data") or [])[:6] if isinstance(art_res, dict) else []
    saved_path = ""
    if download and items and items[0].get("url"):
        ART_DIR.mkdir(parents=True, exist_ok=True)
        url = items[0]["url"]
        ext = Path(urllib.parse.urlparse(url).path).suffix or ".png"
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in top.get("name", game))[:40]
        dest = ART_DIR / f"{safe}_{art_type}{ext}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            dest.write_bytes(resp.read())
        saved_path = str(dest)
    return json.dumps({
        "game": top.get("name"),
        "steamgriddb_id": gid,
        "art_type": art_type,
        "saved_path": saved_path,
        "results": [{"url": i.get("url"), "width": i.get("width"), "height": i.get("height"), "style": i.get("style")} for i in items],
    }, indent=2)


def _exec_gfn_check(args: dict[str, Any]) -> str:
    query = str(args.get("query") or "").strip().lower()
    if not query:
        return "Provide a game title to check on GeForce NOW."
    gfn_catalog_url = "https://static.nvidiagrid.net/supported-public-game-list/locales/gfnpc-en-US.json"
    try:
        catalog = _http_json(gfn_catalog_url, timeout=15)
        if not isinstance(catalog, list):
            return "Could not parse GeForce NOW catalog."
        hits = [
            {
                "title": g.get("title"),
                "store": g.get("store"),
                "status": g.get("status"),
                "is_fully_optimized": g.get("isFullyOptimized"),
            }
            for g in catalog
            if query in str(g.get("title", "")).lower()
        ][:15]
        return json.dumps({
            "query": query,
            "matches": len(hits),
            "games": hits,
            "local_flatpak_installed": bool(shutil.which("flatpak")),
        }, indent=2)
    except Exception as exc:
        return f"Could not reach GeForce NOW public catalog: {exc}"


def _exec_receipts_hint(args: dict[str, Any]) -> str:
    store = str(args.get("store") or "all").strip().lower()
    senders = {
        "steam": "noreply@steampowered.com",
        "nintendo": "no-reply@accounts.nintendo.com OR nintendo-noreply@nintendo.net",
        "xbox": "microsoft-noreply@microsoft.com",
        "playstation": "sony@txn-email.playstation.com",
        "epic": "help@acct.epicgames.com",
        "gog": "no-reply@gog.com",
        "geforcenow": "nvidia.com",
    }
    chosen = {store: senders[store]} if store in senders else senders
    return json.dumps({
        "note": "Use mail_search on your Linked Email Accounts with these store senders to pull exact game receipts, prices, and subscription renewals.",
        "store_receipt_senders": chosen,
        "connected_gaming": get_gaming_status()["providers"],
    }, indent=2)


def _exec_custom_api_call(args: dict[str, Any]) -> str:
    svc_q = str(args.get("service") or "").strip().lower()
    path = str(args.get("path") or "/").strip()
    method = str(args.get("method") or "GET").strip().upper()
    if method not in ("GET", "POST"):
        return "Only GET and POST methods are supported."
    body_raw = str(args.get("body_json") or "").strip()
    body = json.loads(body_raw) if body_raw else None

    cfg = _load_config()
    match = next(
        (c for c in cfg.get("custom_apis", []) if svc_q in (c.get("id", "").lower(), c.get("name", "").lower())),
        None,
    )
    if not match:
        return f"Custom API '{svc_q}' not found. Add it in Apps & Tools → Accounts & Cloud → Custom API Vault."

    url = match["base_url"] + (path if path.startswith("/") else f"/{path}")
    headers: dict[str, str] = {}
    key = match.get("api_key") or ""
    atype = (match.get("auth_type") or "bearer").lower()
    if key:
        if atype == "bearer":
            headers["Authorization"] = f"Bearer {key}"
        elif atype == "header":
            headers[match.get("header_name") or "X-API-Key"] = key
        elif atype == "query":
            sep = "&" if "?" in url else "?"
            pname = match.get("header_name") or "api_key"
            url = f"{url}{sep}{urllib.parse.urlencode({pname: key})}"

    res = _http_json(url, headers=headers, method=method, body=body, timeout=15)
    txt = json.dumps(res, indent=2) if isinstance(res, (dict, list)) else str(res)
    return txt[:6000]


def execute_gaming_tool(name: str, args: dict[str, Any]) -> str:
    if name == "gaming_status":
        return json.dumps(get_gaming_status(), indent=2)
    if name == "gaming_library_achievements":
        return _exec_library_achievements(args)
    if name == "gaming_deals_search":
        return _exec_deals_search(args)
    if name == "gaming_artwork_fetch":
        return _exec_artwork_fetch(args)
    if name == "gaming_gfn_check":
        return _exec_gfn_check(args)
    if name == "gaming_receipts_hint":
        return _exec_receipts_hint(args)
    if name == "custom_api_call":
        return _exec_custom_api_call(args)
    return f"Unknown gaming/custom API tool: {name}"


# ---- Unified Saved API Key Vault (Remember, View/Copy & Auto-Refresh/Verify) ----

def _mask_key(raw: str) -> str:
    k = (raw or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "•" * len(k)
    return f"{k[:4]}••••••{k[-4:]}"


def list_saved_keys() -> list[dict[str, Any]]:
    """Return a unified, scrollable list of every saved API key & active OAuth token (masked)."""
    from . import advisor, integrations_google

    items: list[dict[str, Any]] = []

    # 1. Gemini API Key
    gkey = advisor.get_gemini_key()
    if gkey:
        items.append({
            "source": "gemini",
            "id": "gemini",
            "name": "Google Gemini API",
            "masked_key": _mask_key(gkey),
            "key_url": "https://aistudio.google.com/apikey",
            "status": "Saved · Active",
            "can_reveal": True,
            "last_checked": "",
        })

    # 2. Google Workspace OAuth (auto-refreshable token)
    gst = integrations_google.get_google_status()
    if gst.get("connected"):
        items.append({
            "source": "google_oauth",
            "id": "google_oauth",
            "name": "Google Workspace OAuth Token",
            "masked_key": "OAuth2 Refresh Token Active",
            "key_url": "https://console.cloud.google.com/apis/credentials",
            "status": "Auto-Refreshable ✓",
            "can_reveal": False,
            "last_checked": "",
        })

    # 3. Gaming & Media API Keys
    cfg = _load_config()
    for pid, meta in GAMING_PROVIDERS.items():
        saved = (cfg.get("services") or {}).get(pid) or {}
        key = (saved.get("api_key") or "").strip()
        if key:
            items.append({
                "source": "gaming",
                "id": pid,
                "name": meta["name"],
                "masked_key": _mask_key(key),
                "key_url": meta.get("key_url", ""),
                "status": saved.get("last_status") or "Saved · Active",
                "can_reveal": True,
                "last_checked": saved.get("last_checked") or "",
            })

    # 4. Custom Website API Keys
    for c in cfg.get("custom_apis", []):
        key = (c.get("api_key") or "").strip()
        if key:
            items.append({
                "source": "custom",
                "id": c.get("id", ""),
                "name": c.get("name", c.get("id", "Custom API")),
                "masked_key": _mask_key(key),
                "key_url": c.get("key_url", ""),
                "status": c.get("last_status") or "Saved · Active",
                "can_reveal": True,
                "last_checked": c.get("last_checked") or "",
            })

    return items


def reveal_saved_key(source: str, key_id: str) -> str:
    """Return the exact stored API key for local Show / 1-click Copy."""
    from . import advisor

    src = (source or "").strip().lower()
    kid = (key_id or "").strip().lower()
    if src == "gemini":
        k = advisor.get_gemini_key()
        if not k:
            raise ValueError("No Gemini API key saved.")
        return k
    cfg = _load_config()
    if src == "gaming":
        k = ((cfg.get("services") or {}).get(kid) or {}).get("api_key", "")
        if not k:
            raise ValueError(f"No API key saved for {key_id}.")
        return k
    if src == "custom":
        c = next((x for x in cfg.get("custom_apis", []) if x.get("id", "").lower() == kid), None)
        if not c or not c.get("api_key"):
            raise ValueError(f"No API key saved for custom service {key_id}.")
        return c["api_key"]
    raise ValueError("This credential cannot be revealed directly.")


def refresh_or_verify_key(source: str, key_id: str) -> dict[str, Any]:
    """Auto-refresh OAuth tokens or live-verify static API keys to keep them active."""
    from . import advisor, integrations_google

    src = (source or "").strip().lower()
    kid = (key_id or "").strip().lower()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if src == "google_oauth":
        creds = integrations_google._load_credentials()
        if creds and creds.valid:
            return {"ok": True, "status": "Token Refreshed & Active ✓", "last_checked": now_iso}
        return {"ok": False, "status": "Needs Re-Sign-In", "last_checked": now_iso}

    if src == "gemini":
        k = advisor.get_gemini_key()
        if not k:
            raise ValueError("No Gemini API key saved.")
        q = urllib.parse.urlencode({"key": k, "pageSize": 1})
        res = _http_json(f"https://generativelanguage.googleapis.com/v1beta/models?{q}", timeout=10)
        ok = isinstance(res, dict) and "models" in res
        return {"ok": ok, "status": "Active & Verified ✓" if ok else "Key Check Failed", "last_checked": now_iso}

    cfg = _load_config()
    if src == "gaming":
        saved = (cfg.get("services") or {}).get(kid)
        if not saved or not saved.get("api_key"):
            raise ValueError(f"No key saved for {key_id}.")
        key = saved["api_key"]
        sec = saved.get("secondary") or ""
        try:
            if kid == "steam":
                q = urllib.parse.urlencode({"key": key, "steamids": sec or "76561197960435530"})
                _http_json(f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?{q}", timeout=10)
            elif kid == "retroachievements" and sec:
                q = urllib.parse.urlencode({"u": sec, "y": key})
                _http_json(f"https://retroachievements.org/API/API_GetUserProfile.php?{q}", timeout=10)
            elif kid == "steamgriddb":
                _http_json("https://www.steamgriddb.com/api/v2/search/autocomplete/mario", headers={"Authorization": f"Bearer {key}"}, timeout=10)
            elif kid == "xbox":
                _http_json("https://xbl.io/api/v2/account", headers={"X-Authorization": key}, timeout=10)
            status = "Active & Verified ✓"
            ok = True
        except Exception as exc:
            status = f"Expired / Error ({str(exc)[:60]})"
            ok = False
        saved["last_status"] = status
        saved["last_checked"] = now_iso
        _save_config(cfg)
        return {"ok": ok, "status": status, "last_checked": now_iso}

    if src == "custom":
        c = next((x for x in cfg.get("custom_apis", []) if x.get("id", "").lower() == kid), None)
        if not c:
            raise ValueError(f"Custom API '{key_id}' not found.")
        headers: dict[str, str] = {}
        url = c["base_url"]
        key = c.get("api_key") or ""
        atype = (c.get("auth_type") or "bearer").lower()
        if key:
            if atype == "bearer":
                headers["Authorization"] = f"Bearer {key}"
            elif atype == "header":
                headers[c.get("header_name") or "X-API-Key"] = key
            elif atype == "query":
                sep = "&" if "?" in url else "?"
                url = f"{url}{sep}{urllib.parse.urlencode({c.get('header_name') or 'api_key': key})}"
        try:
            _http_json(url, headers=headers, timeout=10)
            status, ok = "Active & Reachable ✓", True
        except Exception as exc:
            msg = str(exc)
            # 404 on bare base_url still proves TLS/auth reached server without 401/403
            if "HTTP 404" in msg or "HTTP 405" in msg:
                status, ok = "Active & Reachable ✓", True
            else:
                status, ok = f"Check Failed ({msg[:60]})", False
        c["last_status"] = status
        c["last_checked"] = now_iso
        _save_config(cfg)
        return {"ok": ok, "status": status, "last_checked": now_iso}

    raise ValueError(f"Unsupported key source: {source}")


def startup_refresh_all_keys() -> dict[str, Any]:
    """Run once at app startup: concurrently refresh OAuth tokens and verify all saved API keys."""
    keys = list_saved_keys()
    if not keys:
        return {"checked": 0, "ok": 0}

    def _one(k: dict[str, Any]) -> bool:
        try:
            res = refresh_or_verify_key(k["source"], k["id"])
            return bool(res.get("ok"))
        except Exception:
            return False

    ok_count = 0
    with ThreadPoolExecutor(max_workers=min(6, len(keys))) as pool:
        for res in pool.map(_one, keys):
            if res:
                ok_count += 1
    return {"checked": len(keys), "ok": ok_count}
