"""
Pip — Desktop Buddy for Windows
================================
A friendly animated companion: weather, games, Discord hotkeys, Spotify,
AI chat (Ollama / Gemini), widgets, and more.

Run:  double-click pip.pyw   or   python pip.py
Menu: right-click Pip        Chat: Ctrl+Alt+P

Language: Customize → Look → Language  (Deutsch / English)

Settings files (local, not for git):
  pip_einstellungen.json   pip_stand.json   pip_schluessel.txt

License: MIT  |  Python 3.10+  |  stdlib only (tkinter)
"""
import ast
import ctypes
import json
import math
import operator
import os
import queue
import random
import re
import subprocess
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.error
import urllib.request
from urllib.parse import quote
import webbrowser
from ctypes import wintypes
from tkinter import colorchooser, messagebox, simpledialog, ttk

VERSION = "3.4.0"
GY = 90  # where his hands hold the pointer
FLIP = 28  # how long a backflip takes
KEY = "#ff00fe"  # this colour becomes see-through
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pip_einstellungen.json")

# Media keys (work with Spotify and most media players)
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

HATS = ["None", "Cap", "Top hat", "Crown", "Party hat", "Santa hat", "Headphones"]
GLASSES = ["None", "Glasses", "Sunglasses"]
DEFAULTS = {
    "lang": "en", "name": "Pip", "size": 1.0, "speed": 1.0, "activity": 1.0,
    "ink": "#1d3340", "body": "#ffffff", "scarf": "#e0a100", "hatcolor": "#c0392b",
    "hat": "Santa hat" if time.localtime().tm_mon == 12 else "None", "glasses": "None", "show_scarf": True,
    "topmost": True, "leave": False, "follow": False,
    "chill_apps": True, "questions": True, "chill_full": False, "snow": False,  # controlled by live weather when weather_effects is on
    "water": 0, "pause": 60,  # reminder every N minutes, 0 = off
    "provider": "ollama", "ollama_url": "http://localhost:11434", "ollama_model": "",
    "needs": True, "glass": 0.88, "solid": 1.0, "model": "gemini-flash-latest",
    "persona": "You're cheeky but kind, and you like little jokes.",
    "nice": ["You showed up today.\nThat counts.", "I like hanging out\nwith you.",
             "One small step\nis still a step.", "Psst. Unclench\nyour shoulders."],
    "jokes": ["Why was the pencil calm?\nIt had a good point.",
              "I tried drawing a circle.\nIt went around and around.",
              "My scarf joke?\nIt's a long one.",
              "Why did the printer stop?\nIt ran out of patience\nand filament."],
    # Spotify Web API (PKCE – only Client ID needed)
    "spotify_client_id": "",
    "spotify_access_token": "",
    "spotify_refresh_token": "",
    "spotify_token_expires": 0.0,
    # Weather (Open-Meteo, no API key)
    "location": "Berlin",
    "weather_effects": True,
    "weather_auto_snow": True,
    # Extra behaviour
    "mood_enabled": True,
    "night_dim": True,
}


def upgrade(saved):
    """Turn older settings (German version, or the PipBuddy file) into today's."""
    if saved.get("lang") == "en":
        return saved
    for key in ("nice", "jokes", "persona", "leave", "pause", "hat"):
        if key != "hat":
            saved.pop(key, None)
    names = {"Keiner": "None", "Keine": "None", "Zylinder": "Top hat", "Krone": "Crown", "Partyhut": "Party hat",
             "Weihnachtsmütze": "Santa hat", "Kopfhörer": "Headphones", "Brille": "Glasses",
             "Sonnenbrille": "Sunglasses"}
    for key in ("hat", "glasses"):
        if key in saved:
            saved[key] = names.get(saved[key], saved[key])
    try:  # take over name, colours and hat from PipBuddy
        with open(os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PipBuddy.json"),
                  encoding="utf-8") as f:
            old = json.load(f)
        scarves = {"Yellow": "#e0a100", "Red": "#e5383b", "Blue": "#2f7de1",
                   "Green": "#2a9d5c", "Pink": "#ff4d97", "Purple": "#8e5bd9"}
        bodies = {"Navy": "#1d3340", "Black": "#111111", "Red": "#b3261e",
                  "Blue": "#1f5fbf", "Green": "#1e7a46", "Purple": "#6a3fb0"}
        saved["name"] = str(old.get("name", "Pip"))
        saved["scarf"] = scarves.get(old.get("scarf"), "#e0a100")
        saved["ink"] = bodies.get(old.get("body"), "#1d3340")
        if old.get("hat") == "Shades":
            saved["glasses"] = "Sunglasses"
        elif old.get("hat") in HATS:
            saved["hat"] = old["hat"]
    except (OSError, ValueError, AttributeError):
        pass
    saved["lang"] = "en"
    return saved


def load_settings():
    data = dict(DEFAULTS)
    try:
        with open(FILE, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    try:
        saved = upgrade(saved if isinstance(saved, dict) else {})
        for key, default in DEFAULTS.items():
            value = saved.get(key, default)
            if isinstance(default, float) and isinstance(value, int):
                value = float(value)
            if type(value) is type(default):
                data[key] = value
    except (OSError, ValueError, AttributeError):
        pass  # no file yet, or a broken one: use the defaults
    return data


def save_settings():
    try:
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False



cfg = load_settings()

# ---------------------------------------------------------------------------
# Simple translations (Deutsch / English)
# ---------------------------------------------------------------------------
# Use T("key") anywhere for UI strings. Add keys to STRINGS below.
STRINGS = {
    "de": {
        "menu_ask": "Frag mich was   Ctrl+Alt+P",
        "menu_clipboard": "Kopierter Text (KI)",
        "menu_talk": "Reden",
        "menu_tricks": "Tricks",
        "menu_daily": "Alltag",
        "menu_toys": "Spielzeug",
        "menu_games": "Spiele",
        "menu_music": "Musik / Spotify",
        "menu_discord": "Discord",
        "menu_widgets": "Widgets",
        "menu_mouse": "Maus",
        "menu_options": "Optionen",
        "menu_customize": "Einstellungen",
        "menu_quit": "Beenden",
        "menu_language": "Sprache",
        "lang_de": "Deutsch",
        "lang_en": "English",
        "nice": "Sag was Nettes",
        "joke": "Witz erzählen",
        "greet": "Begrüße mich",
        "time": "Wie spät ist es?",
        "weather": "Wie ist das Wetter?",
        "fortune": "Glückskeks",
        "question": "Stell mir eine Frage",
        "mute": "Mute umschalten",
        "deafen": "Deafen umschalten",
        "lang_set": "Sprache: Deutsch",
        "games_ttt": "Tic-Tac-Toe",
        "games_memory": "Memory",
        "games_chess": "Schach vs Pip",
        "games_c4": "Vier Gewinnt",
        "games_rps": "Schere Stein Papier",
        "games_guess": "Zahl raten",
        "games_react": "Reaktionstest",
        "games_hang": "Galgenmännchen",
        "games_quiz": "Pip-Quiz",
        "games_slots": "Slots",
        "games_mines": "Minenfeld",
        "games_snake": "Snake",
        "tab_look": "Aussehen",
        "tab_behave": "Verhalten",
        "tab_texts": "Sprüche",
        "tab_ai": "KI",
        "tab_weather": "Wetter",
        "tab_spotify": "Spotify",
        "label_language": "Sprache der Oberfläche",
        "saved_lang": "Sprache gespeichert. Menü nutzt sie sofort.",
    },
    "en": {
        "menu_ask": "Ask me something   Ctrl+Alt+P",
        "menu_clipboard": "Clipboard (AI)",
        "menu_talk": "Talk",
        "menu_tricks": "Tricks",
        "menu_daily": "Daily",
        "menu_toys": "Toys",
        "menu_games": "Games",
        "menu_music": "Music / Spotify",
        "menu_discord": "Discord",
        "menu_widgets": "Widgets",
        "menu_mouse": "Mouse",
        "menu_options": "Options",
        "menu_customize": "Customize",
        "menu_quit": "Quit",
        "menu_language": "Language",
        "lang_de": "Deutsch",
        "lang_en": "English",
        "nice": "Say something nice",
        "joke": "Tell a joke",
        "greet": "Greet me",
        "time": "What time is it?",
        "weather": "What's the weather?",
        "fortune": "Fortune cookie",
        "question": "Ask me a question",
        "mute": "Toggle mute",
        "deafen": "Toggle deafen",
        "lang_set": "Language: English",
        "games_ttt": "Tic-Tac-Toe",
        "games_memory": "Memory",
        "games_chess": "Chess vs Pip",
        "games_c4": "Connect Four",
        "games_rps": "Rock Paper Scissors",
        "games_guess": "Guess the number",
        "games_react": "Reaction test",
        "games_hang": "Hangman",
        "games_quiz": "Pip Quiz",
        "games_slots": "Slots",
        "games_mines": "Minesweeper",
        "games_snake": "Snake",
        "tab_look": "Look",
        "tab_behave": "Behaviour",
        "tab_texts": "Sayings",
        "tab_ai": "AI",
        "tab_weather": "Weather",
        "tab_spotify": "Spotify",
        "label_language": "Interface language",
        "saved_lang": "Language saved. Menu uses it right away.",
    },
}


def T(key, fallback=None):
    """Translate UI string for the current cfg['lang']."""
    lang = cfg.get("lang") or "en"
    if lang not in STRINGS:
        lang = "en"
    return STRINGS[lang].get(key) or STRINGS["en"].get(key) or fallback or key


def set_language(code):
    """Switch UI language (de / en) and persist."""
    if code not in STRINGS:
        return
    cfg["lang"] = code
    save_settings()
    speak(T("saved_lang"))



# ---------- Weather (public Open-Meteo only, no API key) ----------
# https://open-meteo.com – free public forecast + geocoding
weather = {
    "code": None, "temp": None, "desc": "", "is_day": True,
    "lat": None, "lon": None, "place": "",
    "fetched_at": 0.0, "error": "", "busy": False,
}

_WEATHER_LABELS = {
    0: ("Klar", "clear"), 1: ("Überwiegend klar", "mostly_clear"),
    2: ("Teilweise bewölkt", "partly_cloudy"), 3: ("Bedeckt", "overcast"),
    45: ("Nebel", "fog"), 48: ("Reifnebel", "fog"),
    51: ("Leichter Nieselregen", "rain"), 53: ("Nieselregen", "rain"),
    55: ("Starker Nieselregen", "rain"), 56: ("Gefrierender Nieselregen", "rain"),
    57: ("Starker gefrierender Niesel", "rain"),
    61: ("Leichter Regen", "rain"), 63: ("Regen", "rain"), 65: ("Starker Regen", "rain"),
    66: ("Gefrierender Regen", "rain"), 67: ("Starker gefrierender Regen", "rain"),
    71: ("Leichter Schneefall", "snow"), 73: ("Schneefall", "snow"),
    75: ("Starker Schneefall", "snow"), 77: ("Schneegriesel", "snow"),
    80: ("Leichte Regenschauer", "rain"), 81: ("Regenschauer", "rain"),
    82: ("Heftige Regenschauer", "rain"),
    85: ("Leichte Schneeschauer", "snow"), 86: ("Schneeschauer", "snow"),
    95: ("Gewitter", "storm"), 96: ("Gewitter mit Hagel", "storm"),
    99: ("Schweres Gewitter mit Hagel", "storm"),
}

_rain_drops = [[random.random(), random.random(), random.uniform(0.7, 1.8)] for _ in range(55)]
_cloud_blobs = [[random.uniform(0.0, 1.0), random.uniform(0.02, 0.4),
                 random.uniform(22, 48), random.uniform(0.2, 0.55)] for _ in range(7)]
_sparkles = [[random.random(), random.random(), random.uniform(0.4, 1.2),
              random.choice(("#fff3bf", "#ffec99", "#ffe066", "#ffffff"))] for _ in range(18)]
_sun_rays = 0.0
_lightning_flash = 0.0
# local flake pool for weather snow (independent of manual snow list)
_weather_flakes = [[random.random(), random.random(), random.uniform(0.5, 1.5)] for _ in range(32)]


def _http_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "PipDesktopBuddy/3"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _geocode_city(name):
    """Stadt → Koordinaten über die öffentliche Open-Meteo Geocoding-API."""
    q = quote(name.strip())
    data = _http_json(
        f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&language=de&format=json"
    )
    results = data.get("results") or []
    if not results:
        raise ValueError(f"Ort nicht gefunden: {name}")
    r = results[0]
    place = r.get("name", name)
    if r.get("admin1"):
        place = f"{place}, {r['admin1']}"
    if r.get("country_code"):
        place = f"{place} ({r['country_code']})"
    return float(r["latitude"]), float(r["longitude"]), place


def weather_category():
    code = weather.get("code")
    if code is None:
        return "unknown"
    return _WEATHER_LABELS.get(int(code), ("Unbekannt", "cloudy"))[1]


def weather_label():
    code = weather.get("code")
    if code is None:
        return weather.get("error") or "Noch kein Wetter"
    return _WEATHER_LABELS.get(int(code), (f"Code {code}", "cloudy"))[0]


def fetch_weather(force=False):
    """Aktuelles Wetter von Open-Meteo holen (nur öffentliche Endpunkte)."""
    if weather["busy"]:
        return
    if not force and weather["fetched_at"] and time.time() - weather["fetched_at"] < 25 * 60:
        return
    weather["busy"] = True

    def work():
        try:
            loc = (cfg.get("location") or "").strip() or "Berlin"
            lat, lon, place = _geocode_city(loc)
            url = (
                f"https://api.open-meteo.com/v1/forecast"
                f"?latitude={lat}&longitude={lon}"
                f"&current=temperature_2m,weather_code,is_day&timezone=auto"
            )
            cur = (_http_json(url).get("current") or {})
            code = cur.get("weather_code")
            temp = cur.get("temperature_2m")
            weather.update({
                "code": int(code) if code is not None else None,
                "temp": float(temp) if temp is not None else None,
                "desc": _WEATHER_LABELS.get(int(code), ("", "cloudy"))[0] if code is not None else "",
                "is_day": bool(cur.get("is_day", 1)),
                "lat": lat, "lon": lon, "place": place,
                "fetched_at": time.time(), "error": "",
            })
            if cfg.get("weather_auto_snow") and cfg.get("weather_effects"):
                # Schnee-Toggle folgt dem echten Wetter (kein Dauer-Schnee)
                cfg["snow"] = (weather_category() == "snow")
        except Exception as e:
            weather["error"] = str(e)[:120]
        finally:
            weather["busy"] = False

    threading.Thread(target=work, daemon=True).start()


def tell_weather():
    """Pip sagt das aktuelle Open-Meteo-Wetter an."""
    fetch_weather(force=True)

    def report(tries=0):
        if weather["busy"] and tries < 25:
            root.after(200, report, tries + 1)
            return
        if weather.get("error") and weather.get("code") is None:
            speak(f"Wetter geht gerade nicht:\n{weather['error'][:60]}")
            return
        if weather.get("code") is None:
            speak("Noch kein Wetter geladen.\nOrt in Customize → Weather setzen.")
            return
        place = weather.get("place") or cfg.get("location") or "hier"
        temp = weather.get("temp")
        temp_s = f"{temp:.0f}°C" if temp is not None else "?"
        day = "Tag" if weather.get("is_day") else "Nacht"
        speak(f"{weather_label()} in {place}.\n{temp_s}, {day}.")

    root.after(300, report)


def draw_weather_effects(k):
    """Wetter-Effekte je nach WMO-Code: wenige Wolken bei 'teilweise', mehr bei 'bedeckt'."""
    global _sun_rays, _lightning_flash
    if not cfg.get("weather_effects"):
        return
    cat = weather_category()
    if cat == "unknown":
        cat = "partly_cloudy"

    code = weather.get("code")
    try:
        code = int(code) if code is not None else -1
    except (TypeError, ValueError):
        code = -1

    # --- Sonne (klar / überwiegend klar / teilweise) ---
    show_sun = cat in ("clear", "mostly_clear", "partly_cloudy") and weather.get("is_day", True)
    if show_sun:
        _sun_rays = (_sun_rays + 0.035 * k) % (2 * math.pi)
        cx, cy = W * 0.82, H * 0.12
        rays = 8 if cat == "clear" else 6
        for i in range(rays):
            a = _sun_rays + i * (2 * math.pi / rays)
            c.create_line(cx, cy, cx + math.cos(a) * 22, cy + math.sin(a) * 22,
                          fill="#ffd43b", width=2)
        c.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill="#ffd43b", outline="#f08c00", width=2)

    if cat == "clear":
        for sp in _sparkles:
            sp[1] = (sp[1] + 0.0015 * sp[2] * k) % 1
            sp[0] = (sp[0] + math.sin(t + sp[1] * 6) * 0.0015) % 1
            r = 1.2 + sp[2] * 0.8
            pulse = 0.5 + 0.5 * math.sin(t * 2 + sp[0] * 10)
            if pulse > 0.4:
                fx, fy = sp[0] * W, sp[1] * H * 0.55
                c.create_oval(fx - r, fy - r, fx + r, fy + r, fill=sp[3], outline="")
        return

    # --- Wolken: Anzahl & Größe nach Wetterlage ---
    # nur oberes Fünftel des Fensters → Sprechblase / Kopf bleiben frei
    if cat == "mostly_clear":
        n_clouds, size_mul, speed, fill = 2, 0.55, 0.00035, "#cfd4da"
    elif cat == "partly_cloudy":
        n_clouds, size_mul, speed, fill = 3, 0.7, 0.00045, "#adb5bd"
    elif cat == "overcast":
        n_clouds, size_mul, speed, fill = 5, 0.95, 0.0005, "#868e96"
    elif cat == "fog":
        n_clouds, size_mul, speed, fill = 4, 1.1, 0.00025, "#dee2e6"
    elif cat == "snow":
        n_clouds, size_mul, speed, fill = 3, 0.75, 0.0004, "#ced4da"
    elif cat == "rain":
        n_clouds, size_mul, speed, fill = 3, 0.8, 0.00055, "#868e96"
    elif cat == "storm":
        n_clouds, size_mul, speed, fill = 4, 0.9, 0.0007, "#495057"
    else:
        n_clouds, size_mul, speed, fill = 3, 0.7, 0.00045, "#adb5bd"

    band_h = H * 0.22  # Wolken nur ganz oben
    for i, blob in enumerate(_cloud_blobs[:n_clouds]):
        blob[0] = (blob[0] + speed * k * (0.4 + blob[3])) % 1.3
        bx = blob[0] * W - 28
        by = 4 + (blob[1] % 1) * band_h * 0.7
        br = blob[2] * size_mul
        c.create_oval(bx - br, by - br * 0.35, bx + br, by + br * 0.35, fill=fill, outline="")
        c.create_oval(bx - br * 0.55, by - br * 0.45, bx + br * 0.35, by + br * 0.15, fill=fill, outline="")
        if size_mul > 0.7:
            c.create_oval(bx + br * 0.05, by - br * 0.4, bx + br * 0.75, by + br * 0.12, fill=fill, outline="")

    # --- Regen ---
    if cat in ("rain", "storm"):
        speed_r = 2.4 if cat == "storm" else 1.6
        color = "#74c0fc" if cat == "rain" else "#a5d8ff"
        # bei leichtem Regen weniger Tropfen
        drops = _rain_drops if cat == "storm" or (code >= 63) else _rain_drops[::2]
        for drop in drops:
            drop[1] += drop[2] * speed_r * k / max(H, 1)
            drop[0] = (drop[0] + 0.004 * k) % 1
            if drop[1] > 1.05:
                drop[1] = random.uniform(-0.2, 0.0)
                drop[0] = random.random()
            x0, y0 = drop[0] * W, drop[1] * H
            length = 12 + drop[2] * 10
            c.create_line(x0, y0, x0 - 4, y0 + length, fill=color, width=2)

    # --- Schnee ---
    if cat == "snow":
        flakes_use = _weather_flakes if code >= 73 else _weather_flakes[::2]
        for f in flakes_use:
            f[1] += f[2] * 0.7 * k / max(H, 1)
            f[0] = (f[0] + math.sin(t * 0.7 + f[1] * 8) * 0.0035) % 1
            if f[1] > 1:
                f[1] = 0
                f[0] = random.random()
            r = 1.8 + f[2] * 2.0
            fx, fy = f[0] * W, f[1] * H
            c.create_oval(fx - r, fy - r, fx + r, fy + r, fill="#ffffff", outline="#e9ecef")

    # --- Gewitter ---
    if cat == "storm":
        _lightning_flash = max(0.0, _lightning_flash - 0.1 * k)
        if random.random() < 0.008 * k:
            _lightning_flash = 1.0
        if _lightning_flash > 0.08:
            c.create_rectangle(2, 2, W - 3, H - 3, outline="#e7f5ff", width=2)
            lx = random.uniform(W * 0.25, W * 0.75)
            c.create_line(lx, 4, lx - 6, H * 0.2, lx + 4, H * 0.32, fill="#fff9db", width=2)



def size_for(s):  # window size for a given figure size
    return int(max(280, 220 * s)), int(max(230, 210 * s, 110 + 118 * s))


S = cfg["size"]
W, H = size_for(S)

root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", cfg["topmost"])
root.attributes("-transparentcolor", KEY)
c = tk.Canvas(root, width=W, height=H, bg=KEY, highlightthickness=0)
c.pack()

BG, PANEL, FG, MUTED, ACCENT, EDGE = "#1b1f2b", "#282e41", "#eef0f7", "#9aa3b8", "#6c8cff", "#414a68"


def setup_theme():
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor=EDGE,
                    lightcolor=BG, darkcolor=BG, troughcolor=PANEL, arrowcolor=FG, insertcolor=FG,
                    selectbackground=ACCENT, selectforeground="white", font=("Segoe UI", 10))
    style.configure("TButton", background=PANEL, padding=(12, 6), relief="flat", lightcolor=PANEL, darkcolor=PANEL)
    style.map("TButton", background=[("active", ACCENT)], foreground=[("active", "white")])
    style.configure("Accent.TButton", background=ACCENT, foreground="white", lightcolor=ACCENT, darkcolor=ACCENT)
    style.configure("TNotebook", borderwidth=0, tabmargins=0)
    style.configure("TNotebook.Tab", background=BG, foreground=MUTED, padding=(14, 7))
    style.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", FG)])
    style.configure("TEntry", padding=6)
    style.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)])
    style.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", ACCENT), ("!selected", PANEL)])
    style.map("TRadiobutton", background=[("active", BG)], indicatorcolor=[("selected", ACCENT), ("!selected", PANEL)])
    style.configure("Horizontal.TScale", background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)
    for widget in ("Text", "Listbox"):
        for option, value in (("background", PANEL), ("foreground", FG), ("selectBackground", ACCENT),
                              ("relief", "flat"), ("highlightThickness", 0), ("borderWidth", 6)):
            root.option_add(f"*{widget}.{option}", value)
    root.option_add("*Text.insertBackground", FG)
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", FG)


setup_theme()


def dress(win):
    """Dark, see-through look for one of Pip's windows."""
    win.configure(bg=BG)
    win.attributes("-alpha", cfg["glass"])
    try:  # dark title bar on Windows 10 and 11
        win.update_idletasks()
        on = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.windll.user32.GetParent(win.winfo_id()), 20, ctypes.byref(on), ctypes.sizeof(on))
    except (AttributeError, OSError):
        pass


def rounded(canvas, x1, y1, x2, y2, r, **options):
    points = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
              x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(points, smooth=True, **options)


def floating():
    """A frameless see-through window with its own canvas."""
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.attributes("-transparentcolor", KEY)
    win.attributes("-alpha", cfg["glass"])
    canvas = tk.Canvas(win, bg=KEY, highlightthickness=0, width=1, height=1)
    canvas.pack()
    return win, canvas


area = wintypes.RECT()  # screen area without the taskbar
ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
floor = area.bottom - H
x, y = float(area.right - W - 60), float(floor)
vx = vy = t = 0.0
mode, timer, text, text_timer = "idle", 0, f"Hi, I'm {cfg['name']}!\nUltimate Edition", 120
target, grab, last, moved = x, None, (0, 0), False
sink, state = 0.0, "here"
angle = spin = dust = 0.0
last_sit = time.time()
last_water = last_pause = time.time()
alarm = None  # (time it rings, message)
settings_window = None
root.attributes("-alpha", cfg["solid"])

# The speech bubble is its own window so it can be see-through while Pip stays solid.
# It is never withdrawn, only parked off screen, so it can't steal the keyboard focus.
PARKED = "+-4000+-4000"
bubble_win, bubble_canvas = floating()
bubble_win.geometry(PARKED)
bubble_shown = None  # (text, width, height) currently drawn
bubble_font = ("Segoe UI", 11)



def say(msg, frames=130):
    global text, text_timer
    text, text_timer = msg, frames


def act(new_mode, frames, msg=None, msg_frames=110):
    global mode, timer, angle, vy
    mode, timer, angle = new_mode, frames, 0.0
    if msg:
        say(msg, msg_frames)


def speak(msg):
    if mode in ("chill", "lie", "climb"):
        say(msg, 160)  # don't make him jump down just to talk
    else:
        act("wave", 60, msg, 160)


def nice():
    speak(random.choice(cfg["nice"] or ["Hi!"]))


def joke():
    speak(random.choice(cfg["jokes"] or ["I can't think of one."]))


def greet():
    hour = time.localtime().tm_hour
    hello = "Good morning" if 5 <= hour < 11 else "Good evening" if hour >= 18 or hour < 5 else "Hello"
    speak(f"{hello}!\nI'm {cfg['name']}.")


def tell_time():
    speak(time.strftime("It's %H:%M.\n%d.%m.%Y"))


def dice():
    speak(f"Rolling ...\na {random.randint(1, 6)}!")


def coin():
    speak(f"Coin flip ...\n{random.choice(('Heads', 'Tails'))}!")


def rps(mine):
    names = ["Scissors", "Rock", "Paper"]
    his = random.randrange(3)
    result = ["It's a tie!", "You win!", "I win!"][(names.index(mine) - his) % 3]
    speak(f"I pick {names[his]}.\n{result}")


def media_key(vk):
    """Send a single media / volume key press (fallback when no Spotify API token)."""
    u32 = ctypes.windll.user32
    u32.keybd_event(vk, 0, KEYEVENTF_EXTENDEDKEY, 0)
    u32.keybd_event(vk, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)


# ---------- Spotify Web API (Authorization Code + PKCE) ----------
import base64
import hashlib
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlencode, urlparse, parse_qs, quote

SPOTIFY_AUTH = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN = "https://accounts.spotify.com/api/token"
SPOTIFY_API = "https://api.spotify.com/v1"
SPOTIFY_REDIRECT = "http://127.0.0.1:8899/callback"
SPOTIFY_SCOPES = (
    "user-modify-playback-state user-read-playback-state "
    "user-read-currently-playing user-read-playback-position"
)
_spotify_code = None
_spotify_verifier = None
_spotify_login_error = None


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _pkce_pair():
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


def spotify_configured():
    return bool(cfg.get("spotify_client_id", "").strip())


def spotify_has_token():
    return bool(cfg.get("spotify_access_token") or cfg.get("spotify_refresh_token"))


def _spotify_save_tokens(access, refresh, expires_in):
    cfg["spotify_access_token"] = access or ""
    if refresh:
        cfg["spotify_refresh_token"] = refresh
    cfg["spotify_token_expires"] = time.time() + float(expires_in or 3600) - 60
    save_settings()


def _spotify_http_error_detail(err):
    try:
        body = err.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        if isinstance(data.get("error"), dict):
            return data["error"].get("message") or body[:200]
        return data.get("error_description") or data.get("error") or body[:200]
    except Exception:
        return str(getattr(err, "reason", err))


def _spotify_refresh():
    """Refresh the access token. Returns True on success."""
    refresh = cfg.get("spotify_refresh_token", "").strip()
    client_id = cfg.get("spotify_client_id", "").strip()
    if not refresh or not client_id:
        return False
    body = urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh,
        "client_id": client_id,
    }).encode("utf-8")
    req = urllib.request.Request(SPOTIFY_TOKEN, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        _spotify_save_tokens(data.get("access_token"), data.get("refresh_token"), data.get("expires_in"))
        return True
    except Exception:
        return False


def _spotify_ensure_token():
    """Make sure we have a valid access token. Returns the token or None."""
    if not spotify_configured():
        return None
    token = cfg.get("spotify_access_token", "").strip()
    expires = float(cfg.get("spotify_token_expires") or 0)
    if token and time.time() < expires:
        return token
    if _spotify_refresh():
        return cfg.get("spotify_access_token", "").strip() or None
    return None


def spotify_request(method, path, params=None, body=None, retry=True):
    """Call the Spotify Web API. Returns (ok, data_or_error_string)."""
    token = _spotify_ensure_token()
    if not token:
        return False, "Nicht verbunden. Customize → Spotify → Verbinden."
    url = SPOTIFY_API + path
    if params:
        url += "?" + urlencode({k: str(v) for k, v in params.items()})
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read()
            return True, json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code == 401 and retry:
            if _spotify_refresh():
                return spotify_request(method, path, params, body, retry=False)
        detail = _spotify_http_error_detail(e)
        if e.code == 403:
            detail = "Premium nötig oder keine Rechte. " + str(detail)
        if e.code == 404:
            detail = "Kein aktives Spotify-Gerät. Spotify öffnen und Musik starten."
        return False, f"Spotify {e.code}: {str(detail)[:180]}"
    except Exception as e:
        return False, f"Spotify nicht erreichbar ({e})"


def _spotify_ensure_device():
    """If no active player, try to transfer to the first available device."""
    ok, data = spotify_request("GET", "/me/player/devices")
    if not ok or not isinstance(data, dict):
        return False
    devices = data.get("devices") or []
    if not devices:
        return False
    active = next((d for d in devices if d.get("is_active")), None)
    target = active or devices[0]
    did = target.get("id")
    if not did:
        return False
    if active:
        return True
    ok2, _ = spotify_request("PUT", "/me/player", body={"device_ids": [did], "play": False})
    return ok2


def spotify_login():
    """Simple Spotify connect: open browser, then paste the redirect URL."""
    global _spotify_code, _spotify_verifier, _spotify_login_error
    client_id = cfg.get("spotify_client_id", "").strip()
    if not client_id:
        # try the known client id field empty -> prompt
        speak("Bitte zuerst die Client ID\nin Customize → Spotify eintragen.")
        return

    _spotify_code = None
    _spotify_login_error = None
    _spotify_verifier, challenge = _pkce_pair()
    redirect_uri = SPOTIFY_REDIRECT  # always 8899 – keep it simple
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": SPOTIFY_SCOPES,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": secrets.token_urlsafe(12),
        "show_dialog": "true",
    }
    auth_url = SPOTIFY_AUTH + "?" + urlencode(params)

    # Optional tiny local server (nice if it works) – not required
    stop = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            global _spotify_code
            qs = parse_qs(urlparse(self.path).query)
            if qs.get("code"):
                _spotify_code = qs["code"][0]
                msg = b"<html><body style='font-family:sans-serif;text-align:center;padding:40px'><h2>Fertig! Zurueck zu Pip.</h2></body></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                try:
                    self.wfile.write(msg)
                except Exception:
                    pass
            else:
                self.send_response(204)
                self.end_headers()

        def log_message(self, *a):
            pass

    def serve():
        try:
            class S(HTTPServer):
                allow_reuse_address = True
            httpd = S(("127.0.0.1", 8899), Handler)
            httpd.timeout = 1.0
            deadline = time.time() + 180
            while time.time() < deadline and not stop.is_set() and not _spotify_code:
                httpd.handle_request()
            httpd.server_close()
        except Exception:
            pass

    threading.Thread(target=serve, daemon=True).start()
    time.sleep(0.25)
    webbrowser.open(auth_url)

    def exchange(code):
        body = urlencode({
            "grant_type": "authorization_code",
            "code": code.strip(),
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": _spotify_verifier,
        }).encode("utf-8")
        req = urllib.request.Request(
            SPOTIFY_TOKEN, data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if not data.get("access_token"):
                messagebox.showerror("Spotify", "Kein Token erhalten.")
                return False
            _spotify_save_tokens(data.get("access_token"), data.get("refresh_token"), data.get("expires_in"))
            speak("Spotify verbunden!")
            messagebox.showinfo("Spotify", "Verbunden! Du kannst das Fenster schliessen.")
            return True
        except urllib.error.HTTPError as e:
            messagebox.showerror("Spotify", f"Fehler {e.code}:\n{_spotify_http_error_detail(e)}")
            return False
        except Exception as e:
            messagebox.showerror("Spotify", str(e))
            return False

    # Simple paste window – main path
    win = tk.Toplevel(root)
    win.title("Spotify verbinden")
    win.attributes("-topmost", True)
    win.resizable(False, False)
    dress(win)
    ttk.Label(
        win,
        text=(
            "1. Im Browser bei Spotify erlauben\n"
            "2. Wenn eine Seite kommt (auch „nicht erreichbar“):\n"
            "    die komplette Adresszeile kopieren\n"
            "3. Hier einfuegen und auf Verbinden klicken"
        ),
        justify="left",
        wraplength=400,
    ).pack(anchor="w", padx=16, pady=(14, 8))
    ttk.Label(win, text="Adresse oder Code:", foreground=MUTED).pack(anchor="w", padx=16)
    var = tk.StringVar()
    ent = ttk.Entry(win, textvariable=var, width=56)
    ent.pack(fill="x", padx=16, pady=6)
    ent.focus_set()

    status = ttk.Label(win, text="", foreground=MUTED)
    status.pack(anchor="w", padx=16)

    def do_connect():
        raw = var.get().strip()
        if not raw and _spotify_code:
            raw = _spotify_code
        if not raw:
            status.config(text="Bitte Adresse oder Code einfuegen.")
            return
        code = raw
        if "code=" in raw:
            try:
                code = parse_qs(urlparse(raw).query).get("code", [raw])[0]
            except Exception:
                code = raw
        code = code.split("&")[0].split("#")[0].strip()
        status.config(text="Verbinde …")
        win.update_idletasks()
        if exchange(code):
            stop.set()
            win.destroy()

    def poll_auto():
        if not win.winfo_exists():
            return
        if _spotify_code and not var.get().strip():
            var.set(_spotify_code)
            do_connect()
            return
        win.after(800, poll_auto)

    btns = ttk.Frame(win)
    btns.pack(fill="x", padx=16, pady=(8, 14))
    ttk.Button(btns, text="Verbinden", style="Accent.TButton", command=do_connect).pack(side="left")
    ttk.Button(btns, text="Abbrechen", command=lambda: (stop.set(), win.destroy())).pack(side="left", padx=8)
    win.geometry(f"+{max(80, int(x))}+{max(80, int(y))}")
    poll_auto()
    speak("Browser ist offen.\nCode hier einfuegen.")


def spotify_logout():
    cfg["spotify_access_token"] = ""
    cfg["spotify_refresh_token"] = ""
    cfg["spotify_token_expires"] = 0.0
    save_settings()
    speak("Spotify disconnected.")


def spotify_now_playing():
    ok, data = spotify_request("GET", "/me/player/currently-playing")
    if not ok:
        speak(str(data)[:80])
        return
    if not data or not data.get("item"):
        speak("Nothing is playing.")
        return
    item = data["item"]
    title = item.get("name", "?")
    artists = ", ".join(a.get("name", "") for a in item.get("artists", []))
    status = "Playing" if data.get("is_playing") else "Paused"
    speak(f"{status}:\n{title}\n{artists}")


def _spotify_or_key(api_call, vk, msg=None):
    """Try Spotify API first; fall back to media key."""
    if spotify_has_token():
        ok, err = api_call()
        if ok:
            if msg:
                speak(msg)
            return
        # if no active device, still try media keys as soft fallback
        if "No active" in str(err) or "device" in str(err).lower():
            media_key(vk)
            if msg:
                speak(msg)
            return
        speak(str(err)[:90])
        return
    media_key(vk)
    if msg:
        speak(msg)


def media_play_pause():
    def api():
        ok, data = spotify_request("GET", "/me/player")
        if not ok:
            # try wake a device then retry once
            if _spotify_ensure_device():
                ok, data = spotify_request("GET", "/me/player")
            if not ok:
                return False, data
        if data and data.get("is_playing"):
            return spotify_request("PUT", "/me/player/pause")
        ok2, err = spotify_request("PUT", "/me/player/play")
        if not ok2 and "Gerät" in str(err):
            if _spotify_ensure_device():
                return spotify_request("PUT", "/me/player/play")
        return ok2, err
    _spotify_or_key(api, VK_MEDIA_PLAY_PAUSE, "Play / Pause")


def media_next():
    def api():
        ok, err = spotify_request("POST", "/me/player/next")
        if not ok and "Gerät" in str(err):
            _spotify_ensure_device()
            return spotify_request("POST", "/me/player/next")
        return ok, err
    _spotify_or_key(api, VK_MEDIA_NEXT_TRACK, "Nächster Titel!")


def media_prev():
    def api():
        ok, err = spotify_request("POST", "/me/player/previous")
        if not ok and "Gerät" in str(err):
            _spotify_ensure_device()
            return spotify_request("POST", "/me/player/previous")
        return ok, err
    _spotify_or_key(api, VK_MEDIA_PREV_TRACK, "Vorheriger Titel!")


def media_stop():
    def api():
        return spotify_request("PUT", "/me/player/pause")
    _spotify_or_key(api, VK_MEDIA_STOP, "Gestoppt.")


def media_vol_up():
    if spotify_has_token():
        ok, data = spotify_request("GET", "/me/player")
        if ok and isinstance(data, dict):
            vol = int(data.get("device", {}).get("volume_percent") or 50)
            new_vol = min(100, vol + 10)
            ok2, err = spotify_request("PUT", "/me/player/volume",
                                       params={"volume_percent": new_vol})
            if ok2:
                return
    media_key(VK_VOLUME_UP)


def media_vol_down():
    if spotify_has_token():
        ok, data = spotify_request("GET", "/me/player")
        if ok and isinstance(data, dict):
            vol = int(data.get("device", {}).get("volume_percent") or 50)
            new_vol = max(0, vol - 10)
            ok2, err = spotify_request("PUT", "/me/player/volume",
                                       params={"volume_percent": new_vol})
            if ok2:
                return
    media_key(VK_VOLUME_DOWN)


def media_mute():
    # Spotify has no true mute; set volume to 0 / restore is complex → use system mute
    media_key(VK_VOLUME_MUTE)
    speak("Mute toggled")


def media_set_volume(percent):
    """Set Spotify volume to an exact percentage (0–100)."""
    percent = max(0, min(100, int(percent)))
    if not spotify_has_token():
        speak("Connect Spotify first\n(Customize → Spotify).")
        return
    ok, err = spotify_request("PUT", "/me/player/volume",
                              params={"volume_percent": percent})
    if ok:
        speak(f"Volume {percent}%")
    else:
        speak(str(err)[:90])


def dance():
    act("dance", 130)


def sit():
    act("sit", 220, "Phew, I'm tired...")


def sleep():
    act("sleep", float("inf"), "Good night...", 70)


def eat():
    act("eat", 160, "Mmm, pizza!", 80)


def juggle():
    act("juggle", 220, "Watch this!", 60)


def read():
    act("read", 300, "Just one more chapter.", 80)


def pushups():
    act("pushup", 200, "Workout!", 60)


def music():
    act("music", 250, "La la laaa ♪", 80)


def sneeze():
    act("sneeze", 60, "Ha... ha...", 35)


def love():
    act("love", 90, "Hehe, that tickles!", 70)


def skate():
    global target, perch, chill_until
    perch, chill_until = None, 0
    target = area.left if x > (area.left + area.right - W) / 2 else area.right - W
    act("skate", float("inf"), "Wheee!", 50)


def balloon():
    global vy, perch, chill_until
    perch, chill_until = None, 0
    act("balloon", 230, "I'm flying!", 80)
    vy = -2.0


def cling():
    act("cling", float("inf"), "Right-click: let go\nLeft-click: fling!")


def let_go():
    global mode, vx, vy, angle, spin
    mode, vx, vy, angle, spin = "idle", spin * 40, -4, 0.0, 0.0


def fling():
    global mode, timer, vx, vy
    side = -1 if spin < -0.02 else 1 if spin > 0.02 else random.choice((-1, 1))
    mode, timer = "fling", float("inf")
    say("WAAAAH!", 50)
    vx, vy = side * random.uniform(28, 40), -random.uniform(24, 32)


def set_alarm():
    global alarm
    minutes = simpledialog.askinteger("Alarm", "Remind you in how many minutes?",
                                      parent=root, minvalue=1, maxvalue=1440)
    if not minutes:
        return
    note = simpledialog.askstring("Alarm", "About what?", parent=root)
    alarm = (time.time() + minutes * 60, note or "Time is up!")
    speak(f"Okay! I'll tell you\nin {minutes} min.")


def come_back():
    global state
    if state != "here":
        state = "rising"
        root.deiconify()


def right_click(e):
    if mode == "cling":
        let_go()
    else:
        show_menu(e.x_root, e.y_root)


def flip():
    act("flip", FLIP)


# ---------- memory: needs, level, tasks ----------
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "pip_stand.json")
KEY_FILE = os.path.join(HERE, "pip_schluessel.txt")
pet = {"satt": 80.0, "energie": 80.0, "spass": 80.0, "xp": 0, "tasks": []}
try:
    with open(STATE_FILE, encoding="utf-8") as f:
        stored = json.load(f)
    for k_, v_ in pet.items():
        new_ = stored.get(k_, v_)
        if isinstance(new_, (int, float)) if isinstance(v_, (int, float)) else isinstance(new_, list):
            pet[k_] = new_
except (OSError, ValueError, AttributeError):
    pass

focus = None  # (phase, end time) of the focus timer
last_complaint = time.time()


def save_state():
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(pet, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def add_xp(points):
    level = 1 + pet["xp"] // 50
    pet["xp"] += points
    if 1 + pet["xp"] // 50 > level:
        burst(5)
        speak(f"Level {level + 1}!\nThanks for looking\nafter me.")


def change(need, amount):
    pet[need] = max(0.0, min(100.0, pet[need] + amount))


def care(action):
    """Run an action the user asked for, and let it affect his needs."""
    action()
    effects = {eat: {"satt": 30}, sleep: {"energie": 10}, pushups: {"spass": 5, "energie": -8},
               read: {"spass": 8}, music: {"spass": 12}, love: {"spass": 10}, dance: {"spass": 12, "energie": -4},
               flip: {"spass": 8, "energie": -3}, juggle: {"spass": 15, "energie": -4},
               skate: {"spass": 15, "energie": -5}, balloon: {"spass": 18}}
    if action in effects:
        for need, amount in effects[action].items():
            change(need, amount)
        add_xp(1)


def how_are_you():
    bars = "\n".join(f"{label}: {'■' * round(pet[k] / 10)}{'□' * (10 - round(pet[k] / 10))}"
                     for label, k in (("Food", "satt"), ("Energy", "energie"), ("Fun", "spass")))
    act("wave", 60, f"Level {1 + pet['xp'] // 50}  ({pet['xp'] % 50}/50)\n{bars}", 260)


def life():
    """Every 5 seconds: needs slowly change, and he tells you when one is low."""
    global last_complaint
    if cfg["needs"]:
        change("satt", -0.04)
        change("spass", -0.05)
        change("energie", 1.5 if mode == "sleep" else -0.025)
        if mode == "idle" and state == "here" and not focus and time.time() - last_complaint > 600:
            for need, message in (("satt", "I'm hungry...\nGot a snack?"),
                                  ("energie", "I'm so tired...\nMay I sleep?"),
                                  ("spass", "I'm bored.\nShall we play?")):
                if pet[need] < 25:
                    last_complaint = time.time()
                    speak(message)
                    break
    save_state()
    root.after(5000, life)


def quit_pip():
    save_state()
    close_all_widgets()
    root.destroy()


def start_focus():
    global focus
    focus = ("work", time.time() + 25 * 60)
    act("read", 300, "25 minutes of focus.\nI'll read meanwhile.", 150)


def stop_focus():
    global focus
    focus = None
    speak("Focus stopped.")


def check_focus():
    global focus
    if not focus or time.time() < focus[1] or grab or mode in ("cling", "fling"):
        return
    come_back()
    if focus[0] == "work":
        focus = ("break", time.time() + 5 * 60)
        add_xp(10)
        burst(4)
        act("dance", 200, "You did it!\n5 minute break.", 300)
    else:
        focus = None
        act("wave", 200, "Break is over.\nLet's go!", 300)


def open_tasks():
    win = open_window("tasks", "Tasks")
    if win is None:
        return
    entry = ttk.Entry(win, width=40)
    entry.pack(padx=8, pady=(8, 4), fill="x")
    box = tk.Listbox(win, height=10, width=44, activestyle="none")
    box.pack(padx=8, fill="both", expand=True)

    def refresh():
        box.delete(0, "end")
        for task in pet["tasks"]:
            box.insert("end", task)
        save_state()

    def add(*_):
        if entry.get().strip():
            pet["tasks"].append(entry.get().strip())
            entry.delete(0, "end")
            refresh()

    def remove(done):
        if box.curselection():
            pet["tasks"].pop(box.curselection()[0])
            refresh()
            if done:
                add_xp(5)
                act("dance", 90, "Done! Nice work.", 100)

    entry.bind("<Return>", add)
    row_ = ttk.Frame(win)
    row_.pack(fill="x", padx=8, pady=8)
    ttk.Button(row_, text="Add", command=add).pack(side="left")
    ttk.Button(row_, text="Done ✓", command=lambda: remove(True)).pack(side="left", padx=4)
    ttk.Button(row_, text="Delete", command=lambda: remove(False)).pack(side="right")
    refresh()
    entry.focus_set()


# ---------- Mini-Games ----------
def open_tictactoe():
    win = open_window("ttt", "Tic-Tac-Toe")
    if win is None:
        return
    board = [""] * 9
    buttons = []
    status = ttk.Label(win, text="Du bist X – viel Glück!")
    status.pack(pady=(8, 4))
    frame = ttk.Frame(win)
    frame.pack(padx=12, pady=8)

    def winner(b):
        lines = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a, c, d in lines:
            if b[a] and b[a] == b[c] == b[d]:
                return b[a]
        return "draw" if all(b) else None

    def ai_move():
        # Prefer win, then block, then center, then corners, then random
        for me in ("O", "X"):
            for i in range(9):
                if not board[i]:
                    board[i] = me
                    if winner(board) == me:
                        if me == "O":
                            buttons[i].config(text="O", state="disabled")
                            return
                        board[i] = ""
                        break
                    board[i] = ""
        for i in [4, 0, 2, 6, 8, 1, 3, 5, 7]:
            if not board[i]:
                board[i] = "O"
                buttons[i].config(text="O", state="disabled")
                return

    def click(i):
        if board[i] or winner(board):
            return
        board[i] = "X"
        buttons[i].config(text="X", state="disabled")
        w = winner(board)
        if w == "X":
            status.config(text="Du hast gewonnen! 🎉")
            add_xp(8)
            act("dance", 120, "Nice one!", 100)
            return
        if w == "draw":
            status.config(text="Unentschieden.")
            return
        ai_move()
        w = winner(board)
        if w == "O":
            status.config(text="Pip gewinnt!")
            act("wave", 80, "Hehe, again?", 90)
        elif w == "draw":
            status.config(text="Unentschieden.")

    for i in range(9):
        btn = tk.Button(frame, text="", width=4, height=2, font=("Segoe UI", 16, "bold"),
                        bg=PANEL, fg=FG, relief="flat",
                        command=lambda i=i: click(i))
        btn.grid(row=i // 3, column=i % 3, padx=3, pady=3)
        buttons.append(btn)

    def reset():
        for i in range(9):
            board[i] = ""
            buttons[i].config(text="", state="normal")
        status.config(text="Du bist X – viel Glück!")

    ttk.Button(win, text="Neues Spiel", command=reset).pack(pady=(0, 10))


def open_memory():
    win = open_window("memory", "Memory")
    if win is None:
        return
    symbols = ["★", "♥", "♦", "♣", "♠", "●", "▲", "■"] * 2
    random.shuffle(symbols)
    revealed = [False] * 16
    first = []
    buttons = []
    moves = [0]
    status = ttk.Label(win, text="Finde die Paare!")
    status.pack(pady=(8, 4))
    frame = ttk.Frame(win)
    frame.pack(padx=10, pady=6)
    lock = [False]

    def check_win():
        if all(revealed):
            status.config(text=f"Fertig in {moves[0]} Zügen! 🎉")
            add_xp(10)
            act("dance", 140, "Great memory!", 120)

    def click(i):
        if lock[0] or revealed[i] or (first and first[0] == i):
            return
        buttons[i].config(text=symbols[i])
        if not first:
            first.append(i)
            return
        moves[0] += 1
        j = first[0]
        first.clear()
        if symbols[i] == symbols[j]:
            revealed[i] = revealed[j] = True
            buttons[i].config(state="disabled", disabledforeground=ACCENT)
            buttons[j].config(state="disabled", disabledforeground=ACCENT)
            check_win()
        else:
            lock[0] = True
            def hide():
                buttons[i].config(text="")
                buttons[j].config(text="")
                lock[0] = False
            win.after(650, hide)

    for i in range(16):
        btn = tk.Button(frame, text="", width=3, height=1, font=("Segoe UI", 14),
                        bg=PANEL, fg=FG, relief="flat",
                        command=lambda i=i: click(i))
        btn.grid(row=i // 4, column=i % 4, padx=3, pady=3)
        buttons.append(btn)


CHESS_OPENINGS = {
    "": ("Startposition", ["e2e4", "d2d4", "c2c4", "g1f3"]),
    "e2e4": ("Offenes Spiel (1. e4)", ["e7e5", "c7c5", "e7e6", "c7c6", "d7d5", "g8f6"]),
    "e2e4 e7e5": ("Offene Partie (1. e4 e5)", ["g1f3", "f1c4", "b1c3"]),
    "e2e4 e7e5 g1f3": ("Königsspringerspiel", ["b8c6", "g8f6", "d7d6"]),
    "e2e4 e7e5 g1f3 b8c6": ("Offene Verteidigung", ["f1b5", "f1c4", "d2d4", "b1c3"]),
    "e2e4 e7e5 g1f3 b8c6 f1b5": ("Spanische Partie (Ruy Lopez)", ["a7a6", "g8f6", "f8c5", "d7d6"]),
    "e2e4 e7e5 g1f3 b8c6 f1c4": ("Italienische Partie", ["f8c5", "g8f6", "f8e7"]),
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5": ("Giuoco Piano", ["c2c3", "d2d3", "b2b4", "e1g1"]),
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6": ("Zweispringerspiel im Nachzuge", ["d2d3", "f3g5", "b1c3", "e1g1"]),
    "e2e4 e7e5 g1f3 g8f6": ("Russische Verteidigung (Petrow)", ["f3e5", "d2d4", "b1c3"]),
    "e2e4 c7c5": ("Sizilianische Verteidigung", ["g1f3", "b1c3", "c2c3", "d2d4"]),
    "e2e4 c7c5 g1f3": ("Offener Sizilianer", ["d7d6", "b8c6", "e7e6", "g7g6"]),
    "e2e4 c7c5 g1f3 d7d6": ("Sizilianisch (Najdorf/Drache)", ["d2d4"]),
    "e2e4 c7c5 g1f3 d7d6 d2d4": ("Offener Sizilianer", ["c5d4"]),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4": ("Sizilianisch Hauptvariante", ["g8f6"]),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3": ("Sizilianisch (6. Sc3)", ["a7a6", "g7g6", "e7e6", "b8c6"]),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6": ("Sizilianisch Najdorf", ["f1e2", "f1c4", "c1g5", "c1e3"]),
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6": ("Sizilianischer Drache", ["c1e3", "f1e2", "f2f3"]),
    "e2e4 c7c5 g1f3 b8c6": ("Sizilianisch (2...Sc6)", ["d2d4", "f1b5"]),
    "e2e4 e7e6": ("Französische Verteidigung", ["d2d4"]),
    "e2e4 e7e6 d2d4": ("Französische Verteidigung", ["d7d5"]),
    "e2e4 e7e6 d2d4 d7d5": ("Französisch Hauptvariante", ["b1c3", "b1d2", "e4e5", "e4d5"]),
    "e2e4 c7c6": ("Caro-Kann-Verteidigung", ["d2d4"]),
    "e2e4 c7c6 d2d4": ("Caro-Kann", ["d7d5"]),
    "e2e4 c7c6 d2d4 d7d5": ("Caro-Kann Hauptvariante", ["b1c3", "b1d2", "e4e5", "e4d5"]),
    "e2e4 d7d5": ("Skandinavische Verteidigung", ["e4d5"]),
    "e2e4 d7d5 e4d5": ("Skandinavisch", ["d8d5", "g8f6"]),
    "e2e4 g8f6": ("Aljechin-Verteidigung", ["e4e5"]),
    "d2d4": ("Geschlossenes Spiel (1. d4)", ["d7d5", "g8f6", "e7e6", "f7f5"]),
    "d2d4 d7d5": ("Damenbauernspiel", ["c2c4", "g1f3", "c1f4"]),
    "d2d4 d7d5 c2c4": ("Damengambit", ["e7e6", "c7c6", "d5c4", "g8f6"]),
    "d2d4 d7d5 c2c4 e7e6": ("Abgelehntes Damengambit (QGD)", ["b1c3", "g1f3"]),
    "d2d4 d7d5 c2c4 c7c6": ("Slawische Verteidigung", ["g1f3", "b1c3", "c4d5"]),
    "d2d4 d7d5 c2c4 d5c4": ("Angenommenes Damengambit (QGA)", ["g1f3", "e2e3", "e2e4"]),
    "d2d4 d7d5 c1f4": ("Londoner System", ["g8f6", "c7c5", "e7e6"]),
    "d2d4 g8f6": ("Indische Verteidigung", ["c2c4", "g1f3", "c1f4"]),
    "d2d4 g8f6 c2c4": ("Indische Systeme", ["e7e6", "g7g6", "c7c5"]),
    "d2d4 g8f6 c2c4 e7e6": ("Nimzo-/Damenindisch", ["b1c3", "g1f3"]),
    "d2d4 g8f6 c2c4 e7e6 b1c3": ("Nimzo-Indische Verteidigung", ["f8b4", "d7d5"]),
    "d2d4 g8f6 c2c4 g7g6": ("Königsindisch / Grünfeld", ["b1c3"]),
    "d2d4 g8f6 c2c4 g7g6 b1c3": ("Königsindisch / Grünfeld", ["f8g7", "d7d5"]),
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7": ("Königsindische Verteidigung", ["e2e4", "g1f3"]),
    "c2c4": ("Englische Eröffnung", ["e7e5", "g8f6", "c7c5", "e7e6"]),
    "g1f3": ("Réti-Eröffnung", ["d7d5", "g8f6", "c7c5"]),
}

# Piece-Square Tables (from White's perspective, row 0 = rank 8, row 7 = rank 1)
PST_PAWN = [
    [0,  0,  0,  0,  0,  0,  0,  0],
    [50, 50, 50, 50, 50, 50, 50, 50],
    [10, 10, 20, 32, 32, 20, 10, 10],
    [5,  5, 10, 27, 27, 10,  5,  5],
    [0,  0,  0, 24, 24,  0,  0,  0],
    [5, -5,-10,  0,  0,-10, -5,  5],
    [5, 10, 10,-22,-22, 10, 10,  5],
    [0,  0,  0,  0,  0,  0,  0,  0],
]
PST_KNIGHT = [
    [-50,-40,-30,-30,-30,-30,-40,-50],
    [-40,-20,  0,  0,  0,  0,-20,-40],
    [-30,  0, 12, 16, 16, 12,  0,-30],
    [-30,  5, 16, 22, 22, 16,  5,-30],
    [-30,  0, 16, 22, 22, 16,  0,-30],
    [-30,  5, 12, 16, 16, 12,  5,-30],
    [-40,-20,  0,  5,  5,  0,-20,-40],
    [-50,-40,-30,-30,-30,-30,-40,-50],
]
PST_BISHOP = [
    [-20,-10,-10,-10,-10,-10,-10,-20],
    [-10,  0,  0,  0,  0,  0,  0,-10],
    [-10,  0,  8, 12, 12,  8,  0,-10],
    [-10,  6,  6, 12, 12,  6,  6,-10],
    [-10,  0, 12, 12, 12, 12,  0,-10],
    [-10, 10, 10, 10, 10, 10, 10,-10],
    [-10,  6,  0,  0,  0,  0,  6,-10],
    [-20,-10,-10,-10,-10,-10,-10,-20],
]
PST_ROOK = [
    [0,  0,  0,  0,  0,  0,  0,  0],
    [6, 12, 12, 12, 12, 12, 12,  6],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [0,  0,  0,  6,  6,  0,  0,  0],
]
PST_QUEEN = [
    [-20,-10,-10, -5, -5,-10,-10,-20],
    [-10,  0,  0,  0,  0,  0,  0,-10],
    [-10,  0,  6,  6,  6,  6,  0,-10],
    [ -5,  0,  6,  6,  6,  6,  0, -5],
    [  0,  0,  6,  6,  6,  6,  0, -5],
    [-10,  6,  6,  6,  6,  6,  0,-10],
    [-10,  0,  6,  0,  0,  0,  0,-10],
    [-20,-10,-10, -5, -5,-10,-10,-20],
]
PST_KING_MID = [
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-20,-30,-30,-40,-40,-30,-30,-20],
    [-10,-20,-20,-20,-20,-20,-20,-10],
    [ 20, 20,  0,  0,  0,  0, 20, 20],
    [ 20, 32, 12,  0,  0, 12, 32, 20],
]
PST_KING_END = [
    [-50,-40,-30,-20,-20,-30,-40,-50],
    [-30,-20,-10,  0,  0,-10,-20,-30],
    [-30,-10, 20, 30, 30, 20,-10,-30],
    [-30,-10, 30, 40, 40, 30,-10,-30],
    [-30,-10, 30, 40, 40, 30,-10,-30],
    [-30,-10, 20, 30, 30, 20,-10,-30],
    [-30,-30,  0,  0,  0,  0,-30,-30],
    [-50,-30,-30,-30,-30,-30,-30,-50],
]

CHESS_VAL = {"P": 100, "N": 320, "B": 335, "R": 500, "Q": 920, "K": 20000}
CHESS_PSTS = {"P": PST_PAWN, "N": PST_KNIGHT, "B": PST_BISHOP, "R": PST_ROOK, "Q": PST_QUEEN}

CHESS_THEMES = {
    "Klassik Blau": ("#edf2f9", "#5c7cfa", "#b8e0d2", "#4c6ef5", "#ffd43b"),
    "Turnier Grün": ("#eeeed2", "#769656", "#f6f669", "#baca2b", "#ff922b"),
    "Walnuss Holz": ("#f0d9b5", "#b58863", "#cdd26a", "#aaa23a", "#e8590c"),
    "Nacht Neon":   ("#2c3448", "#1c2230", "#3b5bdb", "#2b44a8", "#f59f00"),
}

CHESS_LEVELS = {
    "Leicht (Anfänger)":   {"depth": 1, "noise": 85, "book": False},
    "Mittel (Clubspieler)": {"depth": 2, "noise": 18, "book": True},
    "Stark (Meister)":      {"depth": 3, "noise": 0,  "book": True},
}


class ChessEngine:
    """Complete FIDE rules: castling, en passant, promotion, 50-move rule, repetition, alpha-beta AI."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.board = [
            list("rnbqkbnr"),
            list("pppppppp"),
            list("........"),
            list("........"),
            list("........"),
            list("........"),
            list("PPPPPPPP"),
            list("RNBQKBNR"),
        ]
        self.turn = "w"  # 'w' or 'b'
        self.castling = {"K": True, "Q": True, "k": True, "q": True}
        self.ep = None  # (r, c) target square for en passant
        self.halfmove = 0
        self.fullmove = 1
        self.history = []      # stack of state snapshots for undo
        self.uci_moves = []    # e.g. ["e2e4", "e7e5"]
        self.san_moves = []    # e.g. ["e4", "e5"]
        self.pos_counts = {}
        self.record_pos()

    def pos_key(self):
        rows = "".join("".join(r) for r in self.board)
        c_str = "".join(k for k, v in self.castling.items() if v)
        return (rows, self.turn, c_str, self.ep)

    def record_pos(self):
        k = self.pos_key()
        self.pos_counts[k] = self.pos_counts.get(k, 0) + 1

    @staticmethod
    def sq_name(r, c):
        return f"{chr(ord('a') + c)}{8 - r}"

    @staticmethod
    def parse_sq(s):
        return 8 - int(s[1]), ord(s[0]) - ord('a')

    def is_white(self, p):
        return p.isupper()

    def square_attacked(self, r, c, by_white):
        b = self.board
        # Pawn attacks
        pr = r + (1 if by_white else -1)
        pawn = "P" if by_white else "p"
        if 0 <= pr < 8:
            for dc in (-1, 1):
                if 0 <= c + dc < 8 and b[pr][c + dc] == pawn:
                    return True
        # Knight attacks
        knight = "N" if by_white else "n"
        for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < 8 and 0 <= cc < 8 and b[rr][cc] == knight:
                return True
        # King attacks
        king = "K" if by_white else "k"
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (dr or dc) and 0 <= r + dr < 8 and 0 <= c + dc < 8 and b[r + dr][c + dc] == king:
                    return True
        # Rook / Queen orthogonal rays
        rq = ("R", "Q") if by_white else ("r", "q")
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, cc = r + dr, c + dc
            while 0 <= rr < 8 and 0 <= cc < 8:
                p = b[rr][cc]
                if p != ".":
                    if p in rq:
                        return True
                    break
                rr += dr
                cc += dc
        # Bishop / Queen diagonal rays
        bq = ("B", "Q") if by_white else ("b", "q")
        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            rr, cc = r + dr, c + dc
            while 0 <= rr < 8 and 0 <= cc < 8:
                p = b[rr][cc]
                if p != ".":
                    if p in bq:
                        return True
                    break
                rr += dr
                cc += dc
        return False

    def find_king(self, white):
        target = "K" if white else "k"
        for r in range(8):
            for c in range(8):
                if self.board[r][c] == target:
                    return (r, c)
        return None

    def in_check(self, white):
        kp = self.find_king(white)
        return True if not kp else self.square_attacked(kp[0], kp[1], not white)

    def pseudo_moves_from(self, r, c):
        """Returns list of move dicts: {'from':(r,c), 'to':(r2,c2), 'promo':None/'Q', 'flag':None/'ep'/'castle_k'/'castle_q'}"""
        b = self.board
        p = b[r][c]
        if p == ".":
            return []
        white = p.isupper()
        kind = p.upper()
        moves = []

        def add(r2, c2, promo=None, flag=None):
            moves.append({"from": (r, c), "to": (r2, c2), "promo": promo, "flag": flag})

        if kind == "P":
            dr = -1 if white else 1
            start_r = 6 if white else 1
            promo_r = 0 if white else 7
            r1 = r + dr
            if 0 <= r1 < 8 and b[r1][c] == ".":
                if r1 == promo_r:
                    for pr in ("Q", "R", "B", "N"):
                        add(r1, c, promo=pr if white else pr.lower())
                else:
                    add(r1, c)
                    r2 = r + 2 * dr
                    if r == start_r and b[r2][c] == ".":
                        add(r2, c, flag="double")
            for dc in (-1, 1):
                c1 = c + dc
                if 0 <= r1 < 8 and 0 <= c1 < 8:
                    target = b[r1][c1]
                    if target != "." and target.isupper() != white:
                        if r1 == promo_r:
                            for pr in ("Q", "R", "B", "N"):
                                add(r1, c1, promo=pr if white else pr.lower())
                        else:
                            add(r1, c1)
                    elif self.ep == (r1, c1):
                        add(r1, c1, flag="ep")
        elif kind == "N":
            for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
                r1, c1 = r + dr, c + dc
                if 0 <= r1 < 8 and 0 <= c1 < 8:
                    t = b[r1][c1]
                    if t == "." or t.isupper() != white:
                        add(r1, c1)
        elif kind in ("B", "R", "Q"):
            dirs = []
            if kind in ("B", "Q"):
                dirs += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
            if kind in ("R", "Q"):
                dirs += [(-1, 0), (1, 0), (0, -1), (0, 1)]
            for dr, dc in dirs:
                r1, c1 = r + dr, c + dc
                while 0 <= r1 < 8 and 0 <= c1 < 8:
                    t = b[r1][c1]
                    if t == ".":
                        add(r1, c1)
                    elif t.isupper() != white:
                        add(r1, c1)
                        break
                    else:
                        break
                    r1 += dr
                    c1 += dc
        elif kind == "K":
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr or dc:
                        r1, c1 = r + dr, c + dc
                        if 0 <= r1 < 8 and 0 <= c1 < 8:
                            t = b[r1][c1]
                            if t == "." or t.isupper() != white:
                                add(r1, c1)
            # Castling
            home_r = 7 if white else 0
            if r == home_r and c == 4 and not self.in_check(white):
                k_right = "K" if white else "k"
                q_right = "Q" if white else "q"
                rook_ch = "R" if white else "r"
                if (self.castling[k_right] and b[home_r][5] == "." and b[home_r][6] == "."
                        and b[home_r][7] == rook_ch
                        and not self.square_attacked(home_r, 5, not white)
                        and not self.square_attacked(home_r, 6, not white)):
                    add(home_r, 6, flag="castle_k")
                if (self.castling[q_right] and b[home_r][3] == "." and b[home_r][2] == "."
                        and b[home_r][1] == "." and b[home_r][0] == rook_ch
                        and not self.square_attacked(home_r, 3, not white)
                        and not self.square_attacked(home_r, 2, not white)):
                    add(home_r, 2, flag="castle_q")
        return moves

    def make_raw(self, mv):
        """Apply move without recording history; returns undo token."""
        r1, c1 = mv["from"]
        r2, c2 = mv["to"]
        b = self.board
        piece = b[r1][c1]
        captured = b[r2][c2]
        old_castling = dict(self.castling)
        old_ep = self.ep
        old_half = self.halfmove
        old_full = self.fullmove
        old_turn = self.turn

        b[r2][c2] = mv["promo"] if mv["promo"] else piece
        b[r1][c1] = "."

        ep_captured = "."
        if mv["flag"] == "ep":
            ep_r = r1
            ep_captured = b[ep_r][c2]
            b[ep_r][c2] = "."
        elif mv["flag"] == "castle_k":
            b[r1][5] = b[r1][7]
            b[r1][7] = "."
        elif mv["flag"] == "castle_q":
            b[r1][3] = b[r1][0]
            b[r1][0] = "."

        # Update castling rights
        if piece == "K":
            self.castling["K"] = self.castling["Q"] = False
        elif piece == "k":
            self.castling["k"] = self.castling["q"] = False
        elif piece == "R":
            if (r1, c1) == (7, 7):
                self.castling["K"] = False
            elif (r1, c1) == (7, 0):
                self.castling["Q"] = False
        elif piece == "r":
            if (r1, c1) == (0, 7):
                self.castling["k"] = False
            elif (r1, c1) == (0, 0):
                self.castling["q"] = False
        if (r2, c2) == (7, 7):
            self.castling["K"] = False
        elif (r2, c2) == (7, 0):
            self.castling["Q"] = False
        elif (r2, c2) == (0, 7):
            self.castling["k"] = False
        elif (r2, c2) == (0, 0):
            self.castling["q"] = False

        # Update en-passant square
        if mv["flag"] == "double":
            self.ep = ((r1 + r2) // 2, c1)
        else:
            self.ep = None

        if piece.upper() == "P" or captured != "." or mv["flag"] == "ep":
            self.halfmove = 0
        else:
            self.halfmove += 1
        if self.turn == "b":
            self.fullmove += 1
        self.turn = "b" if self.turn == "w" else "w"

        return (mv, piece, captured, ep_captured, old_castling, old_ep, old_half, old_full, old_turn)

    def unmake_raw(self, tok):
        mv, piece, captured, ep_captured, old_castling, old_ep, old_half, old_full, old_turn = tok
        r1, c1 = mv["from"]
        r2, c2 = mv["to"]
        b = self.board
        b[r1][c1] = piece
        b[r2][c2] = captured
        if mv["flag"] == "ep":
            b[r1][c2] = ep_captured
        elif mv["flag"] == "castle_k":
            b[r1][7] = b[r1][5]
            b[r1][5] = "."
        elif mv["flag"] == "castle_q":
            b[r1][0] = b[r1][3]
            b[r1][3] = "."
        self.castling = old_castling
        self.ep = old_ep
        self.halfmove = old_half
        self.fullmove = old_full
        self.turn = old_turn

    def legal_moves_from(self, r, c):
        p = self.board[r][c]
        if p == ".":
            return []
        white = p.isupper()
        if (white and self.turn != "w") or (not white and self.turn != "b"):
            return []
        legal = []
        for mv in self.pseudo_moves_from(r, c):
            tok = self.make_raw(mv)
            if not self.in_check(white):
                legal.append(mv)
            self.unmake_raw(tok)
        return legal

    def all_legal_moves(self):
        moves = []
        want_white = self.turn == "w"
        for r in range(8):
            for c in range(8):
                p = self.board[r][c]
                if p != "." and p.isupper() == want_white:
                    moves.extend(self.legal_moves_from(r, c))
        return moves

    def move_to_uci(self, mv):
        s = self.sq_name(*mv["from"]) + self.sq_name(*mv["to"])
        if mv["promo"]:
            s += mv["promo"].lower()
        return s

    def move_to_san(self, mv, all_moves):
        if mv["flag"] == "castle_k":
            base = "O-O"
        elif mv["flag"] == "castle_q":
            base = "O-O-O"
        else:
            r1, c1 = mv["from"]
            r2, c2 = mv["to"]
            p = self.board[r1][c1]
            kind = p.upper()
            is_cap = self.board[r2][c2] != "." or mv["flag"] == "ep"
            dest = self.sq_name(r2, c2)
            if kind == "P":
                prefix = f"{chr(ord('a') + c1)}x" if is_cap else ""
                promo_s = f"={mv['promo'].upper()}" if mv["promo"] else ""
                base = f"{prefix}{dest}{promo_s}"
            else:
                # Disambiguation if another identical piece can reach (r2, c2)
                same = [m for m in all_moves if m["to"] == (r2, c2) and m["from"] != (r1, c1)
                        and self.board[m["from"][0]][m["from"][1]] == p]
                dis = ""
                if same:
                    if not any(m["from"][1] == c1 for m in same):
                        dis = chr(ord('a') + c1)
                    elif not any(m["from"][0] == r1 for m in same):
                        dis = str(8 - r1)
                    else:
                        dis = self.sq_name(r1, c1)
                cap_s = "x" if is_cap else ""
                base = f"{kind}{dis}{cap_s}{dest}"
        tok = self.make_raw(mv)
        opp_white = self.turn == "w"
        in_chk = self.in_check(opp_white)
        opp_moves = self.all_legal_moves() if in_chk else [1]
        self.unmake_raw(tok)
        suffix = "#" if (in_chk and not opp_moves) else ("+" if in_chk else "")
        return base + suffix

    def play_move(self, mv):
        all_m = self.all_legal_moves()
        san = self.move_to_san(mv, all_m)
        uci = self.move_to_uci(mv)
        r2, c2 = mv["to"]
        r1, c1 = mv["from"]
        cap = self.board[r1][c2] if mv["flag"] == "ep" else self.board[r2][c2]
        snap = (
            [row[:] for row in self.board],
            self.turn,
            dict(self.castling),
            self.ep,
            self.halfmove,
            self.fullmove,
            cap,
        )
        self.history.append(snap)
        self.make_raw(mv)
        self.uci_moves.append(uci)
        self.san_moves.append(san)
        self.record_pos()
        return san, cap

    def undo_move(self):
        if not self.history:
            return False
        k = self.pos_key()
        if k in self.pos_counts:
            self.pos_counts[k] = max(0, self.pos_counts[k] - 1)
        b, turn, cast, ep, hm, fm, _ = self.history.pop()
        self.board = b
        self.turn = turn
        self.castling = cast
        self.ep = ep
        self.halfmove = hm
        self.fullmove = fm
        if self.uci_moves:
            self.uci_moves.pop()
        if self.san_moves:
            self.san_moves.pop()
        return True

    def game_status(self):
        """Returns ('ongoing'|'check'|'checkmate'|'stalemate'|'draw_50'|'draw_rep'|'draw_insuff', text)"""
        moves = self.all_legal_moves()
        white_turn = self.turn == "w"
        chk = self.in_check(white_turn)
        if not moves:
            if chk:
                winner = "Pip (Schwarz)" if white_turn else "Du (Weiß)"
                return "checkmate", f"Schachmatt! {winner} gewinnt!"
            return "stalemate", "Patt! Unentschieden."
        if self.halfmove >= 100:
            return "draw_50", "Remis (50-Züge-Regel)."
        if self.pos_counts.get(self.pos_key(), 0) >= 3:
            return "draw_rep", "Remis (Dreifache Stellungswiederholung)."
        # Insufficient material
        pieces = [p for row in self.board for p in row if p != "."]
        if len(pieces) == 2:
            return "draw_insuff", "Remis (Ungenügendes Material)."
        if len(pieces) == 3 and any(p.upper() in ("B", "N") for p in pieces):
            return "draw_insuff", "Remis (Ungenügendes Material)."
        if chk:
            return "check", "Schach!"
        return "ongoing", ""

    def current_opening(self):
        line = " ".join(self.uci_moves)
        best = "Freies Spiel"
        for seq, (name, _) in CHESS_OPENINGS.items():
            if seq and (line == seq or line.startswith(seq + " ")):
                best = name
        return best

    def evaluate(self):
        """Static evaluation in centipawns (positive = White advantage)."""
        b = self.board
        mat_w = mat_b = 0
        non_pawn = 0
        bishops_w = bishops_b = 0
        for r in range(8):
            for c in range(8):
                p = b[r][c]
                if p == ".":
                    continue
                k = p.upper()
                val = CHESS_VAL[k]
                if k not in ("P", "K"):
                    non_pawn += val
                if k == "B":
                    if p == "B":
                        bishops_w += 1
                    else:
                        bishops_b += 1
                if p.isupper():
                    mat_w += val
                else:
                    mat_b += val
        endgame = non_pawn <= 2600
        score = mat_w - mat_b
        if bishops_w >= 2:
            score += 35
        if bishops_b >= 2:
            score -= 35

        for r in range(8):
            for c in range(8):
                p = b[r][c]
                if p == ".":
                    continue
                k = p.upper()
                white = p.isupper()
                pr = r if white else 7 - r
                if k == "K":
                    pst = PST_KING_END[pr][c] if endgame else PST_KING_MID[pr][c]
                else:
                    pst = CHESS_PSTS[k][pr][c]
                score += pst if white else -pst
        return score

    def _order_moves(self, moves):
        b = self.board

        def key(mv):
            r1, c1 = mv["from"]
            r2, c2 = mv["to"]
            s = 0
            if mv["promo"]:
                s += 900
            victim = b[r2][c2]
            if victim != ".":
                attacker = b[r1][c1]
                s += 10 * CHESS_VAL[victim.upper()] - CHESS_VAL[attacker.upper()]
            elif mv["flag"] == "ep":
                s += 100
            if (r2, c2) in ((3, 3), (3, 4), (4, 3), (4, 4)):
                s += 15
            return -s

        return sorted(moves, key=key)

    def _quiesce(self, alpha, beta, maximizing, qdepth=0):
        stand_pat = self.evaluate()
        if qdepth >= 4:
            return stand_pat
        if maximizing:
            if stand_pat >= beta:
                return beta
            if stand_pat > alpha:
                alpha = stand_pat
            for mv in self._order_moves(self.all_legal_moves()):
                r2, c2 = mv["to"]
                if self.board[r2][c2] == "." and not mv["promo"] and mv["flag"] != "ep":
                    continue
                tok = self.make_raw(mv)
                score = self._quiesce(alpha, beta, False, qdepth + 1)
                self.unmake_raw(tok)
                if score >= beta:
                    return beta
                if score > alpha:
                    alpha = score
            return alpha
        else:
            if stand_pat <= alpha:
                return alpha
            if stand_pat < beta:
                beta = stand_pat
            for mv in self._order_moves(self.all_legal_moves()):
                r2, c2 = mv["to"]
                if self.board[r2][c2] == "." and not mv["promo"] and mv["flag"] != "ep":
                    continue
                tok = self.make_raw(mv)
                score = self._quiesce(alpha, beta, True, qdepth + 1)
                self.unmake_raw(tok)
                if score <= alpha:
                    return alpha
                if score < beta:
                    beta = score
            return beta

    def _alphabeta(self, depth, alpha, beta, maximizing):
        moves = self.all_legal_moves()
        if not moves:
            if self.in_check(maximizing):
                return (-99000 - depth * 100) if maximizing else (99000 + depth * 100)
            return 0
        if depth == 0:
            return self._quiesce(alpha, beta, maximizing)

        ordered = self._order_moves(moves)
        if maximizing:
            best = -10**9
            for mv in ordered:
                tok = self.make_raw(mv)
                val = self._alphabeta(depth - 1, alpha, beta, False)
                self.unmake_raw(tok)
                if val > best:
                    best = val
                if best > alpha:
                    alpha = best
                if beta <= alpha:
                    break
            return best
        else:
            best = 10**9
            for mv in ordered:
                tok = self.make_raw(mv)
                val = self._alphabeta(depth - 1, alpha, beta, True)
                self.unmake_raw(tok)
                if val < best:
                    best = val
                if best < beta:
                    beta = best
                if beta <= alpha:
                    break
            return best

    def choose_best_move(self, level_name="Mittel (Clubspieler)"):
        """Returns (move_dict, eval_cp, from_book)."""
        cfg_lv = CHESS_LEVELS.get(level_name, CHESS_LEVELS["Mittel (Clubspieler)"])
        moves = self.all_legal_moves()
        if not moves:
            return None, self.evaluate(), False

        # Opening book lookup
        if cfg_lv["book"] and len(self.uci_moves) <= 10:
            key = " ".join(self.uci_moves)
            entry = CHESS_OPENINGS.get(key)
            if entry:
                cands = [m for m in moves if self.move_to_uci(m) in entry[1]]
                if cands:
                    chosen = random.choice(cands)
                    return chosen, self.evaluate(), True

        maximizing = self.turn == "w"
        depth = cfg_lv["depth"]
        noise = cfg_lv["noise"]
        scored = []
        alpha, beta = -10**9, 10**9
        for mv in self._order_moves(moves):
            tok = self.make_raw(mv)
            val = self._alphabeta(depth - 1, alpha, beta, not maximizing)
            self.unmake_raw(tok)
            jitter = random.randint(-noise, noise) if noise else 0
            scored.append((val + jitter, val, mv))
            if maximizing and val > alpha:
                alpha = val
            elif not maximizing and val < beta:
                beta = val

        scored.sort(key=lambda item: item[0], reverse=maximizing)
        _, true_eval, best_mv = scored[0]
        return best_mv, true_eval, False


def open_chess():
    """Full-featured Chess vs Pip: Alpha-Beta AI, Opening Book, Castling, En Passant, Promotion, Undo, Hints, Eval Bar."""
    win = open_window("chess", "Schach vs Pip (Pro)")
    if win is None:
        return

    engine = ChessEngine()
    player_side = ["w"]      # 'w' or 'b'
    flipped = [False]
    selected = [None]        # (r, c)
    legal_for_sel = []       # list of move dicts
    hint_move = [None]       # ((r1, c1), (r2, c2))
    game_over = [False]
    thinking = [False]
    captured_w = []          # black pieces captured by White
    captured_b = []          # white pieces captured by Black
    eval_cp = [0]

    pieces_glyph = {
        "K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙",
        "k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟",
    }

    level_var = tk.StringVar(win, "Mittel (Clubspieler)")
    theme_var = tk.StringVar(win, "Klassik Blau")

    # Top bar: difficulty, theme, status
    top = ttk.Frame(win)
    top.pack(fill="x", padx=10, pady=(8, 4))
    ttk.Label(top, text="Stärke:").pack(side="left")
    lv_box = ttk.Combobox(top, textvariable=level_var, values=list(CHESS_LEVELS.keys()),
                          state="readonly", width=19)
    lv_box.pack(side="left", padx=(4, 10))
    ttk.Label(top, text="Brett:").pack(side="left")
    th_box = ttk.Combobox(top, textvariable=theme_var, values=list(CHESS_THEMES.keys()),
                          state="readonly", width=13)
    th_box.pack(side="left", padx=(4, 0))

    info_row = ttk.Frame(win)
    info_row.pack(fill="x", padx=10, pady=(2, 4))
    status_lbl = ttk.Label(info_row, text="Du bist Weiß – viel Erfolg!", font=("Segoe UI", 10, "bold"))
    status_lbl.pack(side="left")
    opening_lbl = ttk.Label(info_row, text="Startposition", foreground=ACCENT, font=("Segoe UI", 9, "italic"))
    opening_lbl.pack(side="right")

    # Main area: Eval bar | Board canvas | Move list & captured pieces
    main = ttk.Frame(win)
    main.pack(padx=10, pady=4)

    sq = 52
    board_px = sq * 8

    # Evaluation bar (left)
    eval_canvas = tk.Canvas(main, width=22, height=board_px, bg="#1d2230", highlightthickness=1,
                            highlightbackground=EDGE)
    eval_canvas.pack(side="left", padx=(0, 8))

    # Chessboard canvas (center)
    canvas = tk.Canvas(main, width=board_px, height=board_px, bg=BG, highlightthickness=1,
                       highlightbackground=EDGE, cursor="hand2")
    canvas.pack(side="left")

    # Right sidebar: Captured pieces + Move history
    side = ttk.Frame(main)
    side.pack(side="left", fill="y", padx=(10, 0))

    ttk.Label(side, text="Geschlagen (Schwarz):", foreground=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
    cap_top_lbl = ttk.Label(side, text="–", font=("Segoe UI Symbol", 12), width=18)
    cap_top_lbl.pack(anchor="w", pady=(0, 4))

    ttk.Label(side, text="Zugverlauf (PGN):", foreground=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
    pgn_box = tk.Text(side, width=20, height=17, wrap="word", font=("Consolas", 9),
                      bg=PANEL, fg=FG, state="disabled", padx=6, pady=4)
    pgn_box.pack(fill="both", expand=True)

    ttk.Label(side, text="Geschlagen (Weiß):", foreground=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 0))
    cap_bot_lbl = ttk.Label(side, text="–", font=("Segoe UI Symbol", 12), width=18)
    cap_bot_lbl.pack(anchor="w")

    def to_view(r, c):
        return (7 - r, 7 - c) if flipped[0] else (r, c)

    def from_view(vr, vc):
        return (7 - vr, 7 - vc) if flipped[0] else (vr, vc)

    def draw_eval():
        eval_canvas.delete("all")
        cp = max(-1000, min(1000, eval_cp[0]))
        # Sigmoid-like mapping to 0..1 for White share
        white_share = 1.0 / (1.0 + math.exp(-cp / 240.0))
        if flipped[0]:
            w_h = int(board_px * white_share)
            eval_canvas.create_rectangle(0, 0, 22, w_h, fill="#f1f3f5", outline="")
            eval_canvas.create_rectangle(0, w_h, 22, board_px, fill="#212529", outline="")
        else:
            b_h = int(board_px * (1.0 - white_share))
            eval_canvas.create_rectangle(0, 0, 22, b_h, fill="#212529", outline="")
            eval_canvas.create_rectangle(0, b_h, 22, board_px, fill="#f1f3f5", outline="")
        eval_canvas.create_line(0, board_px // 2, 22, board_px // 2, fill=ACCENT, width=1)
        val_txt = f"{abs(eval_cp[0]) / 100:.1f}" if abs(eval_cp[0]) < 9000 else "M"
        ty = board_px - 10 if (eval_cp[0] >= 0) ^ flipped[0] else 10
        tc = "#111111" if (eval_cp[0] >= 0) else "#f8f9fa"
        eval_canvas.create_text(11, ty, text=val_txt, fill=tc, font=("Segoe UI", 7, "bold"))

    def refresh_sidebar():
        order = {"q": 0, "r": 1, "b": 2, "n": 3, "p": 4}
        w_caps = "".join(pieces_glyph[x] for x in sorted(captured_w, key=lambda p: order.get(p.lower(), 9))) or "–"
        b_caps = "".join(pieces_glyph[x] for x in sorted(captured_b, key=lambda p: order.get(p.lower(), 9))) or "–"
        if flipped[0]:
            cap_top_lbl.config(text=b_caps)
            cap_bot_lbl.config(text=w_caps)
        else:
            cap_top_lbl.config(text=w_caps)
            cap_bot_lbl.config(text=b_caps)

        pgn_box.config(state="normal")
        pgn_box.delete("1.0", "end")
        lines = []
        for i in range(0, len(engine.san_moves), 2):
            num = i // 2 + 1
            w_m = engine.san_moves[i]
            b_m = engine.san_moves[i + 1] if i + 1 < len(engine.san_moves) else ""
            lines.append(f"{num:>2}. {w_m:<7} {b_m}")
        pgn_box.insert("1.0", "\n".join(lines))
        pgn_box.see("end")
        pgn_box.config(state="disabled")
        opening_lbl.config(text=engine.current_opening())

    def draw_board():
        canvas.delete("all")
        light, dark, last_l, last_d, sel_col = CHESS_THEMES[theme_var.get()]
        last_sqs = set()
        if engine.uci_moves:
            u = engine.uci_moves[-1]
            last_sqs.add(engine.parse_sq(u[:2]))
            last_sqs.add(engine.parse_sq(u[2:4]))

        chk_king = None
        if engine.in_check(engine.turn == "w"):
            chk_king = engine.find_king(engine.turn == "w")

        for vr in range(8):
            for vc in range(8):
                r, c = from_view(vr, vc)
                is_light = (r + c) % 2 == 0
                fill = light if is_light else dark
                if (r, c) in last_sqs:
                    fill = last_l if is_light else last_d
                if selected[0] == (r, c):
                    fill = sel_col
                if chk_king == (r, c):
                    fill = "#fa5252"
                x0, y0 = vc * sq, vr * sq
                canvas.create_rectangle(x0, y0, x0 + sq, y0 + sq, fill=fill, outline="")

                # Rank & file coordinates
                coord_col = dark if is_light else light
                if vc == 0:
                    canvas.create_text(x0 + 4, y0 + 8, text=str(8 - r), fill=coord_col,
                                       font=("Segoe UI", 8, "bold"), anchor="nw")
                if vr == 7:
                    canvas.create_text(x0 + sq - 4, y0 + sq - 3, text=chr(ord('a') + c), fill=coord_col,
                                       font=("Segoe UI", 8, "bold"), anchor="se")

                p = engine.board[r][c]
                if p != ".":
                    glyph = pieces_glyph[p]
                    # Crisp contrast outline + glyph
                    if p.isupper():
                        canvas.create_text(x0 + sq / 2 + 1, y0 + sq / 2 + 1, text=glyph,
                                           fill="#1d2230", font=("Segoe UI Symbol", 27))
                        canvas.create_text(x0 + sq / 2, y0 + sq / 2, text=glyph,
                                           fill="#ffffff", font=("Segoe UI Symbol", 27))
                    else:
                        canvas.create_text(x0 + sq / 2, y0 + sq / 2, text=glyph,
                                           fill="#141824", font=("Segoe UI Symbol", 27))

        # Legal move markers
        for mv in legal_for_sel:
            mr, mc = mv["to"]
            vr, vc = to_view(mr, mc)
            cx, cy = vc * sq + sq / 2, vr * sq + sq / 2
            if engine.board[mr][mc] != "." or mv["flag"] == "ep":
                canvas.create_oval(vc * sq + 4, vr * sq + 4, (vc + 1) * sq - 4, (vr + 1) * sq - 4,
                                   outline="#20c997", width=3)
            else:
                canvas.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill="#20c997", outline="")

        # Hint arrow
        if hint_move[0]:
            (r1, c1), (r2, c2) = hint_move[0]
            vr1, vc1 = to_view(r1, c1)
            vr2, vc2 = to_view(r2, c2)
            canvas.create_line(vc1 * sq + sq / 2, vr1 * sq + sq / 2,
                               vc2 * sq + sq / 2, vr2 * sq + sq / 2,
                               fill="#ffd43b", width=5, arrow="last", arrowshape=(12, 14, 5))

        draw_eval()

    def ask_promotion(is_white):
        dlg = tk.Toplevel(win)
        dlg.title("Bauernumwandlung")
        dlg.attributes("-topmost", True)
        dlg.resizable(False, False)
        dress(dlg)
        chosen = ["Q" if is_white else "q"]
        ttk.Label(dlg, text="Wähle eine Figur:", font=("Segoe UI", 10, "bold")).pack(pady=(8, 4), padx=12)
        row = ttk.Frame(dlg)
        row.pack(padx=12, pady=(0, 10))
        opts = [("Dame", "Q"), ("Turm", "R"), ("Läufer", "B"), ("Springer", "N")]
        for label, code in opts:
            p_code = code if is_white else code.lower()
            btn = tk.Button(row, text=f"{pieces_glyph[p_code]}\n{label}", font=("Segoe UI Symbol", 13),
                            bg=PANEL, fg=FG, relief="flat", width=7, cursor="hand2",
                            command=lambda c=p_code: (chosen.__setitem__(0, c), dlg.destroy()))
            btn.pack(side="left", padx=4)
        dlg.transient(win)
        dlg.grab_set()
        win.wait_window(dlg)
        return chosen[0]

    def check_end_or_status():
        st, msg = engine.game_status()
        if st in ("checkmate", "stalemate", "draw_50", "draw_rep", "draw_insuff"):
            game_over[0] = True
            status_lbl.config(text=msg)
            if st == "checkmate":
                player_won = (engine.turn != player_side[0])
                if player_won:
                    add_xp(20)
                    burst(4)
                    act("dance", 140, "Schachmatt! Stark gespielt!", 140)
                else:
                    act("wave", 100, "Schachmatt! Revanche?", 120)
            else:
                add_xp(6)
            return True
        if st == "check":
            status_lbl.config(text="Schach! " + ("Dein Zug." if engine.turn == player_side[0] else "Pip denkt …"))
        else:
            status_lbl.config(text="Dein Zug." if engine.turn == player_side[0] else "Pip denkt …")
        return False

    def run_pip_turn():
        if not win.winfo_exists() or game_over[0] or engine.turn == player_side[0]:
            thinking[0] = False
            return
        thinking[0] = True
        status_lbl.config(text="Pip rechnet …")
        lv = level_var.get()
        res_q = queue.Queue()

        def worker():
            mv, ev, in_book = engine.choose_best_move(lv)
            res_q.put((mv, ev, in_book))

        def poll():
            if not win.winfo_exists():
                return
            try:
                mv, ev, in_book = res_q.get_nowait()
            except queue.Empty:
                win.after(40, poll)
                return
            thinking[0] = False
            if mv is None:
                check_end_or_status()
                draw_board()
                return
            _, cap = engine.play_move(mv)
            if cap != ".":
                (captured_w if cap.islower() else captured_b).append(cap)
            eval_cp[0] = ev if in_book else engine.evaluate()
            hint_move[0] = None
            refresh_sidebar()
            check_end_or_status()
            draw_board()

        threading.Thread(target=worker, daemon=True).start()
        win.after(140, poll)

    def on_click(e):
        if game_over[0] or thinking[0] or engine.turn != player_side[0]:
            return
        vc, vr = e.x // sq, e.y // sq
        if not (0 <= vr < 8 and 0 <= vc < 8):
            return
        r, c = from_view(vr, vc)

        if selected[0]:
            matching = [m for m in legal_for_sel if m["to"] == (r, c)]
            if matching:
                chosen_mv = matching[0]
                if len(matching) > 1:  # Promotion choices
                    want_p = ask_promotion(player_side[0] == "w")
                    chosen_mv = next((m for m in matching if m["promo"] == want_p), matching[0])
                _, cap = engine.play_move(chosen_mv)
                if cap != ".":
                    (captured_w if cap.islower() else captured_b).append(cap)
                selected[0] = None
                legal_for_sel.clear()
                hint_move[0] = None
                eval_cp[0] = engine.evaluate()
                refresh_sidebar()
                ended = check_end_or_status()
                draw_board()
                if not ended:
                    win.after(120, run_pip_turn)
                return

        p = engine.board[r][c]
        if p != "." and ((p.isupper() and player_side[0] == "w") or (p.islower() and player_side[0] == "b")):
            selected[0] = (r, c)
            legal_for_sel[:] = engine.legal_moves_from(r, c)
        else:
            selected[0] = None
            legal_for_sel.clear()
        draw_board()

    def undo_turn():
        if thinking[0] or not engine.history:
            return
        # Undo back to player's turn
        steps = 2 if (len(engine.history) >= 2 and engine.turn == player_side[0]) else 1
        for _ in range(steps):
            if engine.history:
                cap = engine.history[-1][6]
                if cap != ".":
                    lst = captured_w if cap.islower() else captured_b
                    if cap in lst:
                        lst.remove(cap)
                engine.undo_move()
        selected[0] = None
        legal_for_sel.clear()
        hint_move[0] = None
        game_over[0] = False
        eval_cp[0] = engine.evaluate()
        refresh_sidebar()
        check_end_or_status()
        draw_board()

    def show_hint():
        if game_over[0] or thinking[0] or engine.turn != player_side[0]:
            return
        status_lbl.config(text="Pip sucht einen Tipp …")
        win.update_idletasks()
        mv, _, _ = engine.choose_best_move("Mittel (Clubspieler)")
        if mv:
            hint_move[0] = (mv["from"], mv["to"])
            status_lbl.config(text=f"Tipp: {engine.sq_name(*mv['from'])} → {engine.sq_name(*mv['to'])}")
            draw_board()

    def flip_board():
        flipped[0] = not flipped[0]
        refresh_sidebar()
        draw_board()

    def new_game(side_choice=None):
        if thinking[0]:
            return
        if side_choice in ("w", "b"):
            player_side[0] = side_choice
            flipped[0] = (side_choice == "b")
        engine.reset()
        selected[0] = None
        legal_for_sel.clear()
        hint_move[0] = None
        captured_w.clear()
        captured_b.clear()
        game_over[0] = False
        eval_cp[0] = 0
        refresh_sidebar()
        draw_board()
        if player_side[0] == "b":
            status_lbl.config(text="Du bist Schwarz – Pip beginnt!")
            win.after(200, run_pip_turn)
        else:
            status_lbl.config(text="Du bist Weiß – dein Zug!")

    # Bottom controls
    ctrl = ttk.Frame(win)
    ctrl.pack(fill="x", padx=10, pady=(4, 10))
    ttk.Button(ctrl, text="Als Weiß neu", command=lambda: new_game("w")).pack(side="left", padx=(0, 4))
    ttk.Button(ctrl, text="Als Schwarz neu", command=lambda: new_game("b")).pack(side="left", padx=4)
    ttk.Button(ctrl, text="↩ Rückgängig", command=undo_turn).pack(side="left", padx=4)
    ttk.Button(ctrl, text="💡 Tipp", command=show_hint).pack(side="left", padx=4)
    ttk.Button(ctrl, text="⇅ Drehen", command=flip_board).pack(side="right")

    th_box.bind("<<ComboboxSelected>>", lambda e: draw_board())
    canvas.bind("<Button-1>", on_click)
    refresh_sidebar()
    draw_board()




def open_connect4():
    """Vier Gewinnt vs Pip with Alpha-Beta AI and animated piece drops."""
    win = open_window("c4", "Vier Gewinnt vs Pip")
    if win is None:
        return

    ROWS, COLS = 6, 7
    grid = [[0] * COLS for _ in range(ROWS)]  # 0=empty, 1=You (Yellow), 2=Pip (Red)
    game_over = [False]
    thinking = [False]
    scores = {"you": 0, "draw": 0, "pip": 0}

    status = ttk.Label(win, text="Du bist Gelb – klicke eine Spalte!", font=("Segoe UI", 10, "bold"))
    status.pack(pady=(8, 2))
    score_lbl = ttk.Label(win, text="Du: 0  |  Remis: 0  |  Pip: 0", foreground=MUTED)
    score_lbl.pack(pady=(0, 4))

    cell = 56
    canvas = tk.Canvas(win, width=COLS * cell, height=ROWS * cell, bg="#2b50aa",
                       highlightthickness=2, highlightbackground=EDGE, cursor="hand2")
    canvas.pack(padx=12, pady=6)

    def check_winner(g):
        for r in range(ROWS):
            for c in range(COLS):
                p = g[r][c]
                if not p:
                    continue
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    cells = [(r + i * dr, c + i * dc) for i in range(4)]
                    if all(0 <= rr < ROWS and 0 <= cc < COLS and g[rr][cc] == p for rr, cc in cells):
                        return p, cells
        if all(g[0][c] != 0 for c in range(COLS)):
            return 3, []
        return 0, []

    def draw_grid(win_cells=None):
        canvas.delete("all")
        win_set = set(win_cells or [])
        for r in range(ROWS):
            for c in range(COLS):
                x0, y0 = c * cell + 6, r * cell + 6
                x1, y1 = (c + 1) * cell - 6, (r + 1) * cell - 6
                val = grid[r][c]
                fill = "#182238" if val == 0 else ("#ffd43b" if val == 1 else "#ff5d73")
                outline = "#ffffff" if (r, c) in win_set else "#1b3370"
                width = 3 if (r, c) in win_set else 2
                canvas.create_oval(x0, y0, x1, y1, fill=fill, outline=outline, width=width)

    def score_window(w, piece):
        opp = 1 if piece == 2 else 2
        if w.count(piece) == 4:
            return 100
        if w.count(piece) == 3 and w.count(0) == 1:
            return 6
        if w.count(piece) == 2 and w.count(0) == 2:
            return 2
        if w.count(opp) == 3 and w.count(0) == 1:
            return -8
        return 0

    def eval_board(g):
        sc = sum(3 for r in range(ROWS) if g[r][COLS // 2] == 2)
        for r in range(ROWS):
            for c in range(COLS - 3):
                sc += score_window([g[r][c + i] for i in range(4)], 2)
        for c in range(COLS):
            for r in range(ROWS - 3):
                sc += score_window([g[r + i][c] for i in range(4)], 2)
        for r in range(ROWS - 3):
            for c in range(COLS - 3):
                sc += score_window([g[r + i][c + i] for i in range(4)], 2)
                sc += score_window([g[r + 3 - i][c + i] for i in range(4)], 2)
        return sc

    def valid_cols(g):
        order = [3, 2, 4, 1, 5, 0, 6]
        return [c for c in order if g[0][c] == 0]

    def drop_row(g, c):
        for r in range(ROWS - 1, -1, -1):
            if g[r][c] == 0:
                return r
        return -1

    def c4_minimax(g, depth, alpha, beta, maximizing):
        w, _ = check_winner(g)
        if w == 2:
            return 10000 + depth * 10, None
        if w == 1:
            return -10000 - depth * 10, None
        if w == 3 or depth == 0:
            return eval_board(g), None
        cols = valid_cols(g)
        if maximizing:
            val, best_c = -10**9, cols[0]
            for c in cols:
                r = drop_row(g, c)
                g[r][c] = 2
                sc, _ = c4_minimax(g, depth - 1, alpha, beta, False)
                g[r][c] = 0
                if sc > val:
                    val, best_c = sc, c
                alpha = max(alpha, val)
                if alpha >= beta:
                    break
            return val, best_c
        else:
            val, best_c = 10**9, cols[0]
            for c in cols:
                r = drop_row(g, c)
                g[r][c] = 1
                sc, _ = c4_minimax(g, depth - 1, alpha, beta, True)
                g[r][c] = 0
                if sc < val:
                    val, best_c = sc, c
                beta = min(beta, val)
                if alpha >= beta:
                    break
            return val, best_c

    def finish_c4(winner, cells):
        game_over[0] = True
        draw_grid(cells)
        if winner == 1:
            scores["you"] += 1
            status.config(text="Vier gewinnt! Du hast gewonnen! 🎉")
            add_xp(14)
            act("dance", 120, "Vier gewinnt! Stark!", 100)
        elif winner == 2:
            scores["pip"] += 1
            status.config(text="Pip hat 4 in einer Reihe!")
            act("wave", 80, "Vier in einer Reihe!", 90)
        else:
            scores["draw"] += 1
            status.config(text="Unentschieden!")
            add_xp(3)
        score_lbl.config(text=f"Du: {scores['you']}  |  Remis: {scores['draw']}  |  Pip: {scores['pip']}")

    def pip_turn():
        if not win.winfo_exists() or game_over[0]:
            thinking[0] = False
            return
        _, col = c4_minimax(grid, 4, -10**9, 10**9, True)
        if col is not None:
            r = drop_row(grid, col)
            if r >= 0:
                grid[r][col] = 2
        thinking[0] = False
        w, cells = check_winner(grid)
        if w:
            finish_c4(w, cells)
        else:
            status.config(text="Dein Zug (Gelb).")
            draw_grid()

    def on_click(e):
        if game_over[0] or thinking[0]:
            return
        c = e.x // cell
        if not (0 <= c < COLS):
            return
        r = drop_row(grid, c)
        if r < 0:
            return
        grid[r][c] = 1
        w, cells = check_winner(grid)
        if w:
            finish_c4(w, cells)
            return
        thinking[0] = True
        status.config(text="Pip überlegt …")
        draw_grid()
        win.after(240, pip_turn)

    def reset():
        for r in range(ROWS):
            for c in range(COLS):
                grid[r][c] = 0
        game_over[0] = False
        thinking[0] = False
        status.config(text="Du bist Gelb – klicke eine Spalte!")
        draw_grid()

    canvas.bind("<Button-1>", on_click)
    ttk.Button(win, text="Neue Runde", command=reset).pack(pady=(2, 10))
    draw_grid()


def open_rps_game():
    """Bigger rock-paper-scissors with score."""
    win = open_window("rps", "Schere Stein Papier")
    if win is None:
        return
    score = {"you": 0, "pip": 0}
    status = ttk.Label(win, text="Wähle!", font=("Segoe UI", 12))
    status.pack(pady=10)
    score_lbl = ttk.Label(win, text="Du 0 : 0 Pip")
    score_lbl.pack()

    def play(choice):
        names = ["Schere", "Stein", "Papier"]
        his = random.randrange(3)
        result = (names.index(choice) - his) % 3
        if result == 0:
            msg = "Unentschieden!"
        elif result == 1:
            msg = "Du gewinnst!"
            score["you"] += 1
            add_xp(2)
        else:
            msg = "Pip gewinnt!"
            score["pip"] += 1
        status.config(text=f"Du: {choice}  |  Pip: {names[his]}\n{msg}")
        score_lbl.config(text=f"Du {score['you']} : {score['pip']} Pip")
        if result == 1:
            act("wave", 60, "Good one!", 70)
        elif result == 2:
            act("dance", 80, "Hehe!", 70)

    row = ttk.Frame(win)
    row.pack(pady=12)
    for label in ("Schere", "Stein", "Papier"):
        ttk.Button(row, text=label, width=10, command=lambda l=label: play(l)).pack(side="left", padx=6)


def open_number_guess():
    """Guess a number 1–100."""
    win = open_window("numguess", T("games_guess", "Zahl raten"))
    if win is None:
        return
    secret = [random.randint(1, 100)]
    tries = [0]
    status = ttk.Label(win, text="1 … 100", font=("Segoe UI", 10))
    status.pack(padx=12, pady=(12, 6))
    entry = ttk.Entry(win, width=12)
    entry.pack(pady=4)
    info = ttk.Label(win, text="0", foreground=MUTED)
    info.pack(pady=4)

    def reset():
        secret[0] = random.randint(1, 100)
        tries[0] = 0
        status.config(text="1 … 100")
        info.config(text="0")
        entry.delete(0, "end")

    def guess(*_):
        try:
            n = int(entry.get().strip())
        except ValueError:
            return
        tries[0] += 1
        info.config(text=str(tries[0]))
        entry.delete(0, "end")
        if n < secret[0]:
            status.config(text=f"{n} ↑")
            speak("Higher!" if cfg.get("lang") == "en" else "Höher!")
        elif n > secret[0]:
            status.config(text=f"{n} ↓")
            speak("Lower!" if cfg.get("lang") == "en" else "Niedriger!")
        else:
            status.config(text=f"OK — {secret[0]} / {tries[0]}")
            try:
                add_xp(max(1, 8 - tries[0] // 2))
            except Exception:
                pass
            act("dance", 100, "!", 80)

    entry.bind("<Return>", guess)
    row = ttk.Frame(win)
    row.pack(pady=10)
    ttk.Button(row, text="OK", command=guess, style="Accent.TButton").pack(side="left", padx=4)
    ttk.Button(row, text="↻", command=reset).pack(side="left", padx=4)
    entry.focus_set()


def open_reaction():
    win = open_window("reaction", T("games_react", "Reaktionstest"))
    if win is None:
        return
    state = {"armed": False, "t0": 0.0, "best": None}
    canvas = tk.Canvas(win, width=280, height=150, bg="#1a1d27", highlightthickness=0)
    canvas.pack(padx=12, pady=12)
    label = canvas.create_text(140, 75, text="▶", fill="#eef0f7", font=("Segoe UI", 18, "bold"))
    best_lbl = ttk.Label(win, text="—", foreground=MUTED)
    best_lbl.pack()

    def paint(color, text):
        canvas.configure(bg=color)
        canvas.itemconfig(label, text=text)

    def arm():
        state["armed"] = False
        paint("#c92a2a", "…")
        def go():
            if not win.winfo_exists():
                return
            state["armed"] = True
            state["t0"] = time.perf_counter()
            paint("#2b8a3e", "!")
        win.after(random.randint(1200, 3200), go)

    def click(_=None):
        if canvas.cget("bg") == "#c92a2a" and not state["armed"]:
            paint("#1a1d27", "X")
            return
        if not state["armed"]:
            return
        ms = int((time.perf_counter() - state["t0"]) * 1000)
        state["armed"] = False
        if state["best"] is None or ms < state["best"]:
            state["best"] = ms
        best_lbl.config(text=f"{state['best']} ms")
        paint("#1a1d27", f"{ms} ms")
        try:
            add_xp(3 if ms < 300 else 1)
        except Exception:
            pass

    canvas.bind("<Button-1>", click)
    ttk.Button(win, text="▶", command=arm, style="Accent.TButton").pack(pady=(0, 12))


def open_hangman():
    win = open_window("hangman", T("games_hang", "Galgenmännchen"))
    if win is None:
        return
    words_de = ["PYTHON", "FENSTER", "WETTER", "SCHAL", "RAKETE", "WOLKE", "KUCHEN", "FREUND"]
    words_en = ["PYTHON", "WINDOW", "WEATHER", "SCARF", "ROCKET", "CLOUD", "CAKE", "FRIEND"]
    words = words_en if cfg.get("lang") == "en" else words_de
    secret = [random.choice(words)]
    guessed = [set()]
    lives = [6]
    word_lbl = ttk.Label(win, text=" ".join("_" for _ in secret[0]), font=("Consolas", 16, "bold"))
    word_lbl.pack(pady=(12, 4))
    lives_lbl = ttk.Label(win, text="6")
    lives_lbl.pack()
    entry = ttk.Entry(win, width=8)
    entry.pack(pady=4)

    def refresh():
        word_lbl.config(text=" ".join(ch if ch in guessed[0] else "_" for ch in secret[0]))
        lives_lbl.config(text=str(lives[0]))
        if all(ch in guessed[0] for ch in secret[0]):
            try:
                add_xp(6)
            except Exception:
                pass
            act("dance", 100, "!", 80)
            return True
        if lives[0] <= 0:
            word_lbl.config(text=" ".join(secret[0]))
            return True
        return False

    def try_letter(*_):
        raw = entry.get().strip().upper()
        entry.delete(0, "end")
        if not raw or not raw[0].isalpha() or raw[0] in guessed[0]:
            return
        guessed[0].add(raw[0])
        if raw[0] not in secret[0]:
            lives[0] -= 1
        refresh()

    def neu():
        secret[0] = random.choice(words)
        guessed[0] = set()
        lives[0] = 6
        refresh()

    entry.bind("<Return>", try_letter)
    row = ttk.Frame(win)
    row.pack(pady=10)
    ttk.Button(row, text="OK", command=try_letter, style="Accent.TButton").pack(side="left", padx=4)
    ttk.Button(row, text="↻", command=neu).pack(side="left", padx=4)


def open_quiz():
    win = open_window("quiz", T("games_quiz", "Pip-Quiz"))
    if win is None:
        return
    bank = [
        ("2+2?", "4", ["3", "4", "5"]),
        ("H2O?", "Wasser" if cfg.get("lang") != "en" else "Water",
         ["Luft", "Wasser", "Feuer"] if cfg.get("lang") != "en" else ["Air", "Water", "Fire"]),
        ("Capital FR?", "Paris", ["Berlin", "Paris", "Rome"]),
        ("Cube faces?", "6", ["4", "6", "8"]),
    ]
    random.shuffle(bank)
    idx, score = [0], [0]
    q_lbl = ttk.Label(win, text="", font=("Segoe UI", 11), wraplength=300, justify="center")
    q_lbl.pack(padx=14, pady=(14, 8))
    sc = ttk.Label(win, text="0", foreground=MUTED)
    sc.pack()
    btns = []

    def show():
        if idx[0] >= len(bank):
            q_lbl.config(text=f"{score[0]}/{len(bank)}")
            for b in btns:
                b.pack_forget()
            try:
                add_xp(score[0] * 2)
            except Exception:
                pass
            return
        q, ans, opts = bank[idx[0]]
        opts = list(opts)
        random.shuffle(opts)
        q_lbl.config(text=q)
        for i, b in enumerate(btns):
            b.config(text=opts[i], command=lambda o=opts[i], a=ans: answer(o, a))
            b.pack(fill="x", padx=20, pady=3)

    def answer(chosen, correct):
        if chosen == correct:
            score[0] += 1
        sc.config(text=str(score[0]))
        idx[0] += 1
        show()

    for _ in range(3):
        btns.append(ttk.Button(win, text=""))
    show()


def open_slots():
    win = open_window("slots", T("games_slots", "Slots"))
    if win is None:
        return
    symbols = ["🍒", "🍋", "⭐", "7️⃣", "💎", "🍀"]
    reels = [ttk.Label(win, text="❓", font=("Segoe UI Symbol", 28)) for _ in range(3)]
    row = ttk.Frame(win)
    row.pack(pady=16)
    for r in reels:
        r.pack(side="left", padx=10)
    status = ttk.Label(win, text="…")
    status.pack(pady=6)

    def spin():
        picks = [random.choice(symbols) for _ in range(3)]
        for lab, p in zip(reels, picks):
            lab.config(text=p)
        if picks[0] == picks[1] == picks[2]:
            status.config(text="★")
            try:
                add_xp(10)
            except Exception:
                pass
            act("dance", 100, "!", 80)
            try:
                burst(3)
            except Exception:
                pass
        elif len(set(picks)) < 3:
            status.config(text="~")
        else:
            status.config(text="—")

    ttk.Button(win, text="▶", command=spin, style="Accent.TButton").pack(pady=(4, 14))


def open_mines():
    """Small 6x6 minesweeper."""
    win = open_window("mines", T("games_mines", "Minenfeld"))
    if win is None:
        return
    n, mines_n = 6, 6
    grid = [[0] * n for _ in range(n)]
    revealed = [[False] * n for _ in range(n)]
    positions = random.sample(range(n * n), mines_n)
    for p in positions:
        r, c0 = divmod(p, n)
        grid[r][c0] = -1
    for r in range(n):
        for c0 in range(n):
            if grid[r][c0] == -1:
                continue
            cnt = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = r + dr, c0 + dc
                    if 0 <= rr < n and 0 <= cc < n and grid[rr][cc] == -1:
                        cnt += 1
            grid[r][c0] = cnt
    frame = ttk.Frame(win)
    frame.pack(padx=8, pady=8)
    buttons = [[None] * n for _ in range(n)]
    status = ttk.Label(win, text="")
    status.pack()

    def reveal(r, c0):
        if revealed[r][c0]:
            return
        revealed[r][c0] = True
        val = grid[r][c0]
        if val == -1:
            buttons[r][c0].config(text="💣", state="disabled")
            status.config(text="💥")
            return
        buttons[r][c0].config(text=str(val) if val else " ", state="disabled")
        if val == 0:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = r + dr, c0 + dc
                    if 0 <= rr < n and 0 <= cc < n:
                        reveal(rr, cc)
        safe = sum(1 for row in revealed for v in row if v)
        if safe >= n * n - mines_n:
            status.config(text="★")
            try:
                add_xp(8)
            except Exception:
                pass
            act("wave", 60, "!", 70)

    for r in range(n):
        for c0 in range(n):
            b = ttk.Button(frame, text=" ", width=3,
                           command=lambda r=r, c0=c0: reveal(r, c0))
            b.grid(row=r, column=c0, padx=1, pady=1)
            buttons[r][c0] = b


def open_snake():
    """Tiny snake on a canvas."""
    win = open_window("snake", T("games_snake", "Snake"))
    if win is None:
        return
    cell, cols, rows = 14, 16, 14
    cv = tk.Canvas(win, width=cols * cell, height=rows * cell, bg="#1a1d27", highlightthickness=0)
    cv.pack(padx=8, pady=8)
    snake = [[8, 7], [7, 7], [6, 7]]
    direction = [1, 0]
    food = [random.randint(0, cols - 1), random.randint(0, rows - 1)]
    alive = [True]
    score_lbl = ttk.Label(win, text="0")
    score_lbl.pack()

    def place_food():
        while True:
            f = [random.randint(0, cols - 1), random.randint(0, rows - 1)]
            if f not in snake:
                return f

    def draw():
        cv.delete("all")
        for x, y in snake:
            cv.create_rectangle(x * cell, y * cell, (x + 1) * cell, (y + 1) * cell,
                                fill="#69db7c", outline="")
        fx, fy = food
        cv.create_oval(fx * cell, fy * cell, (fx + 1) * cell, (fy + 1) * cell, fill="#ff6b6b", outline="")

    def step():
        if not alive[0] or not win.winfo_exists():
            return
        hx = (snake[0][0] + direction[0]) % cols
        hy = (snake[0][1] + direction[1]) % rows
        if [hx, hy] in snake:
            alive[0] = False
            score_lbl.config(text=f"X {len(snake) - 3}")
            return
        snake.insert(0, [hx, hy])
        if [hx, hy] == food:
            food[:] = place_food()
            score_lbl.config(text=str(len(snake) - 3))
            try:
                add_xp(1)
            except Exception:
                pass
        else:
            snake.pop()
        draw()
        win.after(120, step)

    def key(e):
        m = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0),
             "w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}
        if e.keysym in m:
            nd = m[e.keysym]
            if nd[0] != -direction[0] or nd[1] != -direction[1]:
                direction[0], direction[1] = nd

    win.bind("<Key>", key)
    win.focus_set()
    draw()
    win.after(200, step)



windows = {}


def open_window(kind, title):
    """A new window of this kind, or None if it is already open."""
    old = windows.get(kind)
    if old is not None and old.winfo_exists():
        old.deiconify()
        old.lift()
        old.focus_force()
        return None
    win = windows[kind] = tk.Toplevel(root)
    win.title(title)
    win.attributes("-topmost", True)
    dress(win)
    return win


# ---------- questions and Gemini ----------
API = "https://generativelanguage.googleapis.com/v1beta/"
answers = queue.Queue()  # filled by background threads, read by tick()
history = []  # the running conversation
busy = False
chat_log = []  # (who, text) shown in the chat window
chat_box = None


def api_key():
    try:
        with open(KEY_FILE, encoding="utf-8") as f:
            key = f.read().strip()
    except OSError:
        key = ""
    return key or os.environ.get("GEMINI_API_KEY", "")


KEY_PAGE = "https://aistudio.google.com/apikey"


def looks_like_key(value):
    return re.fullmatch(r"(AIza[\w-]{30,}|AQ\.[\w.-]{30,})", value) is not None


def default_browser():
    try:
        import winreg
        path = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as entry:
            return winreg.QueryValueEx(entry, "ProgId")[0]
    except (ImportError, OSError):
        return ""


def open_sign_in():
    """Open Google's page as a small window of its own, without tabs or address bar."""
    browsers = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"]
    if default_browser().startswith("Chrome"):
        browsers.reverse()
    folders = [os.environ.get(name) for name in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
    for browser in browsers:
        for folder in folders:
            exe = os.path.join(folder, browser) if folder else ""
            if exe and os.path.isfile(exe):
                left = max(0, (area.left + area.right - 600) // 2)
                try:
                    subprocess.Popen([exe, f"--app={KEY_PAGE}", "--window-size=600,760",
                                      f"--window-position={left},{area.top + 40}"])
                    return
                except OSError:
                    pass
    webbrowser.open(KEY_PAGE)  # neither Edge nor Chrome: a normal tab


def request(path, key, body=None):
    """Talk to Google. Returns the parsed answer or raises RuntimeError with a readable message."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(API + path, data=data,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        try:
            detail = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            detail = str(e.reason)
        hint = {400: "Check the API key.", 403: "This key is not allowed to do that.",
                404: "That model doesn't exist. Pick another.",
                429: "Limit reached. Wait a bit.", 503: "Google is overloaded."}.get(e.code, "")
        raise RuntimeError(f"Error {e.code}. {hint}\n{detail[:300]}")
    except (OSError, ValueError) as e:
        raise RuntimeError(f"Can't reach Google. ({e})")


def gemini(contents, key, model, system):
    """Runs in a background thread."""
    result = request(f"models/{model}:generateContent", key,
                     {"system_instruction": {"parts": [{"text": system}]}, "contents": contents})
    try:
        parts = result["candidates"][0]["content"]["parts"]
        reply = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    except (KeyError, IndexError, TypeError):
        reply = ""
    if not reply:
        raise RuntimeError("Gemini gave no answer (maybe blocked).")
    return reply


LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never send this through a proxy
job = 0  # number of the current question; "Stop" raises it


def ollama_open(url, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"})
    try:
        return LOCAL.open(req, timeout=900)  # big models on a CPU can take minutes
    except urllib.error.HTTPError as e:
        try:
            detail = json.load(e)["error"]
        except (ValueError, KeyError, TypeError):
            detail = str(e.reason)
        raise RuntimeError(f"Ollama error {e.code}:\n{str(detail)[:300]}")
    except (OSError, ValueError):
        raise RuntimeError("I can't reach Ollama. Is it running? "
                           f"(Address: {url})")


def ollama_models(url):
    """Installed chat models, the smallest (fastest) first."""
    with ollama_open(url, "/api/tags") as response:
        listed = json.load(response).get("models", [])
    listed.sort(key=lambda m: m.get("size", 0))
    return [m["name"] for m in listed if "embed" not in m["name"] and not m["name"].endswith("cloud")]


def ollama(contents, url, model, system, number):
    """Runs in a background thread and hands over the answer while it grows."""
    if not model:
        names = ollama_models(url)
        if not names:
            raise RuntimeError("No model is installed in Ollama yet.")
        model = names[0]
    messages = [{"role": "system", "content": system}] + [
        {"role": "assistant" if m["role"] == "model" else "user", "content": m["parts"][0]["text"]}
        for m in contents]
    body = {"model": model, "messages": messages, "stream": True, "think": False, "keep_alive": "15m"}
    text_, shown = "", 0.0
    with ollama_open(url, "/api/chat", body) as response:
        for raw in response:
            if number != job:
                return ""  # stopped; closing the connection stops Ollama too
            piece = json.loads(raw)
            if piece.get("error"):
                raise RuntimeError(f"Ollama says: {piece['error']}")
            text_ += piece.get("message", {}).get("content", "")
            if time.time() - shown > 0.3:
                shown = time.time()
                answers.put((number, None, visible(text_), None, False))
    reply_ = visible(text_)
    if not reply_:
        raise RuntimeError("The model gave no answer.")
    return reply_


def visible(text_):  # some models write their thoughts into the answer
    return re.sub(r"(?s)<think>.*?(</think>|$)", "", text_).strip()


ACTIONS = {"dance": dance, "backflip": flip, "juggle": juggle, "skate": skate, "balloon": balloon,
           "sleep": sleep, "eat": eat, "read": read, "music": music, "pushups": pushups,
           "wave": lambda: act("wave", 80), "cuddle": love, "guitar": lambda: trick("guitar"),
           "magic": lambda: trick("magic"), "meditate": lambda: trick("meditate"), "hop": lambda: trick("hop"),
           "fishing": lambda: fishing(), "fireworks": lambda: fireworks(), "climb": lambda: climb(),
           "chill": lambda: chill_on_app(), "jumpdown": lambda: jump_down(), "cookie": lambda: give_cookie(),
           "ball": lambda: play_ball()}


def system_prompt():
    return (f"You are {cfg['name']}, a little stick figure who lives on the user's desktop. "
            f"{cfg['persona']} Answer in the user's interface language (German if lang=de, English if lang=en), unless they ask otherwise. "
            "Be short and use no Markdown unless the user wants detail. If you don't know something, say so. "
            "It is " + time.strftime("%d.%m.%Y, %H:%M. ") +
            "You can move: when it fits, add exactly one tag at the end, like [ACTION:dance]. "
            "Allowed: " + ", ".join(ACTIONS) + ".")


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def calculate(question):
    """Solve simple sums like '12.5 * (3 + 4)' without the AI."""
    expr = re.sub(r"(?i)what'?s|what is|how much is|calculate|[=?]", "", question)
    expr = expr.replace(",", ".").replace("x", "*").replace(":", "/").strip()
    if len(expr) > 60 or not re.fullmatch(r"[\d\s.+\-*/()]+", expr) or not re.search(r"\d\s*[+\-*/]", expr):
        return None

    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -walk(n.operand)
        raise ValueError

    try:
        return f"That makes {round(walk(ast.parse(expr, mode='eval').body), 6):g}."
    except ZeroDivisionError:
        return "Divide by zero? Better not."
    except (ValueError, SyntaxError, OverflowError, RecursionError):
        return None


def offline_answer(question):
    """What he can answer on his own. Returns (answer, action) or None."""
    q = question.lower()
    words = set(re.findall(r"\w+", q))
    result = calculate(question)
    if result:
        return result, None
    if "what time" in q or "the time" in q:
        return time.strftime("It's %H:%M."), None
    if "date" in words or "what day" in q:
        day = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        return f"Today is {day[time.localtime().tm_wday]}, {time.strftime('%d.%m.%Y')}.", None
    if "your name" in q or "who are you" in q:
        return f"I'm {cfg['name']}, your desktop buddy.", None
    if "joke" in words:
        return random.choice(cfg["jokes"] or ["I can't think of one."]).replace("\n", " "), None
    for name in ("dance", "backflip", "juggle", "skate", "sleep", "eat", "climb"):
        if name in words:
            return "On it!", ACTIONS[name]
    return None


def show(who, message):
    chat_log.append((who, message))
    del chat_log[:-60]
    fill_chat()


def fill_chat(writing=None):
    if chat_box is None or not chat_box.winfo_exists():
        return
    chat_box.config(state="normal")
    chat_box.delete("1.0", "end")
    for who, message in chat_log + ([(cfg["name"], writing + " ▌")] if writing else []):
        side = "me" if who == "You" else "him"
        chat_box.insert("end", who + "\n", ("who", side))
        chat_box.insert("end", message + "\n\n", side)
    chat_box.config(state="disabled")
    chat_box.see("end")


def short(message):
    message = " ".join(message.split())
    return message if len(message) <= 110 else message[:105].rsplit(" ", 1)[0] + " ..."


def reply(message, action=None):
    show(cfg["name"], message)
    come_back()
    if mode not in ("cling", "fling") and (action or mode not in ("chill", "lie", "climb")):
        if action:
            care(action)
        else:
            act("wave", 60)
    say(short(message), 300)


def ask(question, shown=None):
    global busy, job
    question = question.strip()
    if not question:
        return
    if busy:
        say("One moment, I'm\nstill thinking...", 80)
        return
    show("You", shown or question)
    local = cfg["provider"] == "ollama"
    key = "" if local else api_key()
    if local and calculate(question):  # no need to wait for a model for sums
        reply(calculate(question))
        return
    if not local and not key:
        found = offline_answer(question)
        reply(*found) if found else reply("I need Gemini for that. Open Customize → AI and click "
                                          "Sign in with Google.")
        return
    busy = True
    job += 1
    number = job
    if mode not in ("cling", "fling"):
        act("think", float("inf"), "Hmm ...", 10 ** 9)
    contents = history[-16:] + [{"role": "user", "parts": [{"text": question}]}]
    system = system_prompt()
    model = cfg["ollama_model" if local else "model"].strip()
    url = cfg["ollama_url"].strip()

    def work():
        try:
            answer = (ollama(contents, url, model, system, number) if local
                      else gemini(contents, key, model, system))
            answers.put((number, question, answer, None, True))
        except Exception as e:  # whatever happens, Pip must stop thinking
            answers.put((number, question, None, str(e), True))

    threading.Thread(target=work, daemon=True).start()


def stop_answer():
    global busy, job, mode, text_timer
    if not busy:
        return
    job += 1
    busy, text_timer = False, 0
    if mode == "think":
        mode = "idle"
    fill_chat()
    say("Okay, I'll stop.", 80)


def check_answers():
    global busy, mode, text_timer
    try:
        while True:
            number, question, answer, error, done = answers.get_nowait()
            if number != job:
                continue  # an answer that was stopped
            if done:
                break
            if answer:  # still writing: show what there is
                fill_chat(re.sub(r"\[ACTION:[^\]]*\]?", "", answer))
    except queue.Empty:
        return
    busy, text_timer = False, 0
    if mode == "think":
        mode = "idle"
    if error:
        reply(error)
        return
    history.extend([{"role": "user", "parts": [{"text": question}]},
                    {"role": "model", "parts": [{"text": answer}]}])
    del history[:-16]
    tags = re.findall(r"\[ACTION:\s*([\w]+)\]", answer)
    clean = re.sub(r"\s*\[ACTION:[^\]]*\]", "", answer).strip() or "Look!"
    add_xp(2)
    reply(clean, ACTIONS.get(tags[0].lower()) if tags else None)


def open_chat():
    global chat_box
    win = open_window("chat", f"Ask {cfg['name']}")
    if win is None:
        return
    chat_box = tk.Text(win, width=52, height=18, wrap="word", font=("Segoe UI", 10), padx=8, pady=6)
    chat_box.tag_configure("who", font=("Segoe UI", 9, "bold"), foreground=ACCENT, spacing1=4)
    chat_box.tag_configure("me", justify="right", lmargin1=60, lmargin2=60)
    chat_box.tag_configure("him", rmargin=40)
    bottom = ttk.Frame(win)
    bottom.pack(side="bottom", fill="x", padx=8, pady=8)
    chat_box.pack(fill="both", expand=True)
    entry = ttk.Entry(bottom)

    def send(*_):
        if not busy:  # keep the text while he is still thinking
            question = entry.get()
            entry.delete(0, "end")
            ask(question)

    def clear():
        stop_answer()
        history.clear()
        chat_log.clear()
        fill_chat()

    ttk.Button(bottom, text="New", width=5, command=clear).pack(side="left", padx=(0, 6))
    entry.pack(side="left", fill="x", expand=True)
    ttk.Button(bottom, text="Send", command=send, style="Accent.TButton").pack(side="left", padx=(6, 0))
    ttk.Button(bottom, text="Stop", width=6, command=stop_answer).pack(side="left", padx=(6, 0))
    entry.bind("<Return>", send)
    fill_chat()
    win.after(100, lambda: entry.winfo_exists() and entry.focus_force())


def ask_clipboard(instruction, label):
    try:
        copied = root.clipboard_get().strip()
    except tk.TclError:
        copied = ""
    if not copied:
        speak("Copy something\nfirst (Ctrl+C).")
        return
    open_chat()
    ask(f"{instruction}\n\n{copied[:6000]}", f"{label}: {short(copied)}")


# ---------- toys ----------
class Toy:
    """A cookie, ball or paper plane in its own small window."""

    def __init__(self, kind, px, py):
        self.kind, self.x, self.y = kind, px, py
        self.vx = self.vy = 0.0
        self.age, self.wait, self.held = 0.0, 0.0, None
        self.win, self.c = floating()
        self.win.attributes("-alpha", 1.0)
        self.c.config(width=44, height=44)
        if kind == "cookie":
            self.c.create_oval(6, 6, 38, 38, fill="#c98a45", outline="#7a4a1f", width=3)
            for cx, cy in ((15, 16), (27, 13), (22, 27), (31, 27)):
                self.c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#4a2a12", outline="")
        elif kind == "plane":
            self.vx = random.choice((-4.0, 4.0))
            tip, tail = (42, 2) if self.vx > 0 else (2, 42)
            self.c.create_polygon(tip, 22, tail, 8, (tip + tail) / 2, 22, tail, 34, fill="white",
                                  outline="#1d3340", width=2)
        else:
            self.c.create_oval(4, 4, 40, 40, fill="#e5383b", outline="#1d3340", width=3)
            self.c.create_arc(10, 4, 34, 40, start=90, extent=180, style="arc", outline="white", width=3)
        self.c.bind("<ButtonPress-1>", self.grab_it)
        self.c.bind("<B1-Motion>", self.drag_it)
        self.c.bind("<ButtonRelease-1>", self.drop_it)
        self.win.geometry(f"44x44+{int(px)}+{int(py)}")

    def grab_it(self, e):
        self.held = (e.x, e.y)
        self.vx = self.vy = 0

    def drag_it(self, e):
        nx, ny = e.x_root - self.held[0], e.y_root - self.held[1]
        self.vx, self.vy, self.x, self.y = nx - self.x, ny - self.y, nx, ny

    def drop_it(self, e):
        self.held, self.age = None, 0

    def move(self, k):
        self.age += k
        self.wait -= k
        ground = area.bottom - 42
        if not self.held:
            if self.kind == "plane":  # glides and sinks slowly
                if abs(self.vx) < 3:
                    self.vx = 4.0 if self.vx >= 0 else -4.0
                self.vy = 0.5 + math.sin(self.age / 18) * 2.2
            else:
                self.vy += 1.1 * k
            self.x += self.vx * k
            self.y += self.vy * k
            if self.y >= ground:
                self.y = ground
                self.vy = -self.vy * 0.65 if self.vy > 5 else 0
                self.vx *= 0.97 ** k
            if self.x < area.left or self.x > area.right - 44:
                self.x = min(max(self.x, area.left), area.right - 44)
                self.vx = -self.vx
        self.win.geometry(f"44x44+{int(self.x)}+{int(self.y)}")


toys = {}  # kind -> Toy


def remove(kind):
    toy = toys.pop(kind, None)
    if toy:
        toy.win.destroy()


def clear_toys():
    for kind in list(toys):
        remove(kind)


def give_cookie():
    remove("cookie")
    toys["cookie"] = Toy("cookie", root.winfo_pointerx() - 22, root.winfo_pointery() - 60)


def play_ball():
    remove("ball")
    toys["ball"] = Toy("ball", min(x + W / 2 + 160, area.right - 60), area.bottom - 350)
    speak("Throw me the ball!")


def paper_plane():
    remove("plane")
    toys["plane"] = Toy("plane", x + W / 2 - 22, y + H - 140 * S)
    speak("Fly, little plane!")


# ---------- desktop widgets (sticky notes, clock, media panel) ----------
widgets = []  # list of active widget windows

# Liquid-glass style presets
# Liquid Glass presets – high translucency, soft cool tones
GLASS_PRESETS = {
    "liquid":  {"alpha": 0.58, "bg": "#0c1220", "panel": "#142033", "accent": "#7dd3fc", "border": "#3b82f6"},
    "frost":   {"alpha": 0.52, "bg": "#0a101c", "panel": "#121c30", "accent": "#93c5fd", "border": "#60a5fa"},
    "mist":    {"alpha": 0.45, "bg": "#080c16", "panel": "#0e1626", "accent": "#a5b4fc", "border": "#818cf8"},
    "crystal": {"alpha": 0.62, "bg": "#0d1525", "panel": "#162338", "accent": "#bae6fd", "border": "#38bdf8"},
    "smoke":   {"alpha": 0.50, "bg": "#0c0c12", "panel": "#16161f", "accent": "#c4b5fd", "border": "#a78bfa"},
    "ocean":   {"alpha": 0.55, "bg": "#06141c", "panel": "#0c2230", "accent": "#22d3ee", "border": "#06b6d4"},
    "aurora":  {"alpha": 0.50, "bg": "#0a1218", "panel": "#12201c", "accent": "#6ee7b7", "border": "#34d399"},
    "rose":    {"alpha": 0.55, "bg": "#140a14", "panel": "#221028", "accent": "#f9a8d4", "border": "#f472b6"},
    "clear":   {"alpha": 0.72, "bg": "#111827", "panel": "#1f2937", "accent": "#93c5fd", "border": "#60a5fa"},
    "solid":   {"alpha": 0.92, "bg": "#0f172a", "panel": "#1e293b", "accent": "#38bdf8", "border": "#0ea5e9"},
}

WIDGET_KINDS = {
    "note": "Notiz",
    "clock": "Uhr",
    "media": "Musik",
    "calendar": "Kalender",
    "sysmon": "System",
    "timer": "Timer",
    "quote": "Zitat",
    "volume": "Lautstärke",
    "todo": "Mini-Tasks",
}


class Widget:
    """Floating desktop widget with strong liquid-glass / translucent look."""

    def __init__(self, kind, title=None, preset="liquid"):
        self.kind = kind
        self.title = title or WIDGET_KINDS.get(kind, "Widget")
        self.preset = preset if preset in GLASS_PRESETS else "liquid"
        style = GLASS_PRESETS[self.preset]
        self.alpha = style["alpha"]
        self.bg = style["bg"]
        self.panel = style["panel"]
        self.accent = style["accent"]
        self.border = style.get("border", self.accent)
        self._timer_end = None
        self._timer_job = None

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", self.alpha)
        # outer border color gives a glassy edge
        self.win.configure(bg=self.border, highlightthickness=0)

        try:
            self.win.update_idletasks()
            on = ctypes.c_int(1)
            hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))
            # rounded corners (Win11)
            pref = ctypes.c_int(2)  # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
            # thin border (DWMWA_BORDER_COLOR = 34) – accent tint
            try:
                # COLORREF is 0x00BBGGRR
                def hex_to_colorref(h):
                    h = h.lstrip("#")
                    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                    return ctypes.c_int(r | (g << 8) | (b << 16))
                col = hex_to_colorref(self.border)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(col), ctypes.sizeof(col))
            except Exception:
                pass
        except (AttributeError, OSError):
            pass

        # thin glass rim
        self.rim = tk.Frame(self.win, bg=self.border, padx=1, pady=1)
        self.rim.pack(fill="both", expand=True)

        # inner glass surface
        self.inner = tk.Frame(self.rim, bg=self.bg)
        self.inner.pack(fill="both", expand=True)

        # frosted title bar
        self.bar = tk.Frame(self.inner, bg=self.panel, height=32)
        self.bar.pack(fill="x")
        self.bar.pack_propagate(False)

        # accent line under title (liquid highlight)
        self.accent_line = tk.Frame(self.inner, bg=self.accent, height=1)
        self.accent_line.pack(fill="x")

        self.title_lbl = tk.Label(self.bar, text="  " + self.title, bg=self.panel, fg="#e8f0fe",
                                  font=("Segoe UI", 9, "bold"))
        self.title_lbl.pack(side="left", padx=6)
        gear = tk.Label(self.bar, text="⚙", bg=self.panel, fg="#94a3b8", font=("Segoe UI", 11), cursor="hand2")
        gear.pack(side="right", padx=(0, 6))
        gear.bind("<Button-1>", lambda e: self.open_customize())
        close_btn = tk.Label(self.bar, text="✕", bg=self.panel, fg="#94a3b8", font=("Segoe UI", 11), cursor="hand2")
        close_btn.pack(side="right", padx=8)
        close_btn.bind("<Button-1>", lambda e: self.close())
        close_btn.bind("<Enter>", lambda e: close_btn.config(fg="#f87171"))
        close_btn.bind("<Leave>", lambda e: close_btn.config(fg="#94a3b8"))

        self._drag = None
        for w in (self.bar, self.title_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", self._stop_drag)

        self.body = tk.Frame(self.inner, bg=self.bg)
        self.body.pack(fill="both", expand=True, padx=10, pady=10)

        builders = {
            "note": self._build_note,
            "clock": self._build_clock,
            "media": self._build_media,
            "calendar": self._build_calendar,
            "sysmon": self._build_sysmon,
            "timer": self._build_timer,
            "quote": self._build_quote,
            "volume": self._build_volume,
            "todo": self._build_todo,
        }
        builders.get(kind, self._build_note)()

        px = int(min(max(x + W + 20, area.left), area.right - 240))
        py = int(min(max(y, area.top + 40), area.bottom - 200))
        self.win.geometry(f"+{px}+{py}")
        widgets.append(self)

    def _start_drag(self, e):
        self._drag = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())

    def _do_drag(self, e):
        if self._drag:
            self.win.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _stop_drag(self, e):
        self._drag = None

    def apply_style(self):
        """Re-apply liquid-glass colors and translucency."""
        self.win.attributes("-alpha", self.alpha)
        self.win.configure(bg=self.border)
        self.rim.configure(bg=self.border)
        self.inner.configure(bg=self.bg)
        self.bar.configure(bg=self.panel)
        self.accent_line.configure(bg=self.accent)
        self.title_lbl.configure(bg=self.panel)
        self.body.configure(bg=self.bg)
        for child in self.bar.winfo_children():
            try:
                child.configure(bg=self.panel)
            except tk.TclError:
                pass

    def open_customize(self):
        """Per-widget liquid-glass customization panel."""
        pop = tk.Toplevel(self.win)
        pop.title(f"Liquid Glass – {self.title}")
        pop.attributes("-topmost", True)
        pop.resizable(False, False)
        pop.configure(bg="#0c1220")
        try:
            pop.attributes("-alpha", 0.88)
        except tk.TclError:
            pass
        ttk.Label(pop, text="Liquid Glass Style").pack(anchor="w", padx=14, pady=(12, 4))
        style_var = tk.StringVar(value=self.preset)
        styles = ttk.Combobox(pop, textvariable=style_var, values=list(GLASS_PRESETS.keys()),
                              state="readonly", width=20)
        styles.pack(padx=14, pady=2)

        ttk.Label(pop, text="Transparenz (niedriger = mehr Glass)").pack(anchor="w", padx=14, pady=(12, 2))
        alpha_var = tk.DoubleVar(value=self.alpha)
        ttk.Scale(pop, from_=0.30, to=0.95, variable=alpha_var, length=220).pack(padx=14)

        ttk.Label(pop, text="Akzent- / Randfarbe").pack(anchor="w", padx=14, pady=(12, 2))
        color_btn = tk.Button(pop, bg=self.accent, width=22, relief="flat", cursor="hand2")

        def pick_color():
            c = colorchooser.askcolor(self.accent, title="Akzentfarbe", parent=pop)[1]
            if c:
                self.accent = c
                self.border = c
                color_btn.config(bg=c)

        color_btn.config(command=pick_color)
        color_btn.pack(padx=14, pady=2)

        def apply():
            self.preset = style_var.get()
            preset = GLASS_PRESETS.get(self.preset, GLASS_PRESETS["liquid"])
            self.bg = preset["bg"]
            self.panel = preset["panel"]
            self.border = preset.get("border", preset["accent"])
            # keep user-picked accent if different from old preset
            if self.accent in {p["accent"] for p in GLASS_PRESETS.values()}:
                self.accent = preset["accent"]
                self.border = preset.get("border", preset["accent"])
            self.alpha = float(alpha_var.get())
            self.apply_style()
            pop.destroy()

        ttk.Button(pop, text="Übernehmen", style="Accent.TButton", command=apply).pack(pady=14)
        pop.geometry(f"+{self.win.winfo_x() + 40}+{self.win.winfo_y() + 40}")

    # ----- builders -----
    def _build_note(self):
        self.text = tk.Text(self.body, width=28, height=8, wrap="word", font=("Segoe UI", 10),
                            bg=self.panel, fg=FG, insertbackground=FG, relief="flat", padx=8, pady=8)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", "Schreib hier deine Notiz …")
        self.text.bind("<FocusIn>", lambda e: self.text.delete("1.0", "end")
                       if self.text.get("1.0", "end").strip().startswith("Schreib hier") else None)
        self.win.geometry("250x210")

    def _build_clock(self):
        self.clock_label = tk.Label(self.body, text="", font=("Segoe UI", 32, "bold"),
                                    bg=self.bg, fg=FG)
        self.clock_label.pack(pady=(8, 0))
        self.date_label = tk.Label(self.body, text="", font=("Segoe UI", 11),
                                   bg=self.bg, fg=MUTED)
        self.date_label.pack(pady=(0, 8))
        self.win.geometry("210x120")
        self._tick_clock()

    def _tick_clock(self):
        if not self.win.winfo_exists():
            return
        now = time.localtime()
        self.clock_label.config(text=time.strftime("%H:%M:%S", now))
        self.date_label.config(text=time.strftime("%A, %d.%m.%Y", now))
        self.win.after(1000, self._tick_clock)

    def _build_media(self):
        row1 = ttk.Frame(self.body)
        row1.pack(pady=4)
        for txt, cmd in (("⏮", media_prev), ("⏯", media_play_pause), ("⏭", media_next)):
            ttk.Button(row1, text=txt, width=4, command=cmd).pack(side="left", padx=3)
        row2 = ttk.Frame(self.body)
        row2.pack(pady=4)
        for txt, cmd in (("🔇", media_mute), ("🔉", media_vol_down), ("🔊", media_vol_up)):
            ttk.Button(row2, text=txt, width=4, command=cmd).pack(side="left", padx=3)
        ttk.Button(self.body, text="Was läuft?", command=spotify_now_playing).pack(pady=(6, 2))
        status = "API verbunden" if spotify_has_token() else "Media-Keys"
        tk.Label(self.body, text=status, bg=self.bg, fg=MUTED, font=("Segoe UI", 8)).pack()
        self.win.geometry("220x165")

    def _build_calendar(self):
        now = time.localtime()
        month_name = time.strftime("%B %Y", now)
        tk.Label(self.body, text=month_name, bg=self.bg, fg=FG, font=("Segoe UI", 11, "bold")).pack()
        days = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
        grid = tk.Frame(self.body, bg=self.bg)
        grid.pack(pady=4)
        for i, d in enumerate(days):
            tk.Label(grid, text=d, width=3, bg=self.bg, fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=i)
        # first day of month weekday (Mon=0)
        first = time.struct_time((now.tm_year, now.tm_mon, 1, 0, 0, 0, 0, 0, -1))
        start = (first.tm_wday)  # already Mon=0 in localtime? tm_wday Mon=0
        import calendar as cal
        num_days = cal.monthrange(now.tm_year, now.tm_mon)[1]
        start = cal.monthrange(now.tm_year, now.tm_mon)[0]  # Mon=0
        r, c = 1, start
        for day in range(1, num_days + 1):
            is_today = day == now.tm_mday
            lbl = tk.Label(grid, text=str(day), width=3,
                           bg=self.accent if is_today else self.bg,
                           fg="white" if is_today else FG,
                           font=("Segoe UI", 9, "bold" if is_today else "normal"))
            lbl.grid(row=r, column=c)
            c += 1
            if c > 6:
                c = 0
                r += 1
        self.win.geometry("230x200")

    def _build_sysmon(self):
        self.cpu_lbl = tk.Label(self.body, text="CPU: …", bg=self.bg, fg=FG, font=("Segoe UI", 11))
        self.cpu_lbl.pack(anchor="w", pady=2)
        self.ram_lbl = tk.Label(self.body, text="RAM: …", bg=self.bg, fg=FG, font=("Segoe UI", 11))
        self.ram_lbl.pack(anchor="w", pady=2)
        self.up_lbl = tk.Label(self.body, text="", bg=self.bg, fg=MUTED, font=("Segoe UI", 9))
        self.up_lbl.pack(anchor="w", pady=(6, 2))
        self.win.geometry("200x110")
        self._tick_sysmon()

    def _tick_sysmon(self):
        if not self.win.winfo_exists():
            return
        # lightweight approx via GetSystemTimes / GlobalMemoryStatusEx
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            mem = MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
            used = (mem.ullTotalPhys - mem.ullAvailPhys) / (1024 ** 3)
            total = mem.ullTotalPhys / (1024 ** 3)
            self.ram_lbl.config(text=f"RAM: {used:.1f} / {total:.1f} GB  ({mem.dwMemoryLoad}%)")
        except Exception:
            self.ram_lbl.config(text="RAM: –")
        # CPU rough load via performance counter is heavy; show placeholder + uptime
        try:
            uptime_ms = ctypes.windll.kernel32.GetTickCount64()
            hours = uptime_ms // 3600000
            mins = (uptime_ms % 3600000) // 60000
            self.up_lbl.config(text=f"Uptime: {hours}h {mins}m")
            self.cpu_lbl.config(text="CPU: aktiv")
        except Exception:
            pass
        self.win.after(3000, self._tick_sysmon)

    def _build_timer(self):
        self.timer_lbl = tk.Label(self.body, text="25:00", font=("Segoe UI", 28, "bold"),
                                  bg=self.bg, fg=FG)
        self.timer_lbl.pack(pady=(4, 6))
        row = ttk.Frame(self.body)
        row.pack()
        ttk.Button(row, text="25 min", width=7, command=lambda: self._start_timer(25)).pack(side="left", padx=2)
        ttk.Button(row, text="5 min", width=7, command=lambda: self._start_timer(5)).pack(side="left", padx=2)
        ttk.Button(row, text="Stop", width=6, command=self._stop_timer).pack(side="left", padx=2)
        self.win.geometry("230x130")

    def _start_timer(self, minutes):
        self._stop_timer()
        self._timer_end = time.time() + minutes * 60
        self._tick_timer()

    def _stop_timer(self):
        self._timer_end = None
        if self._timer_job:
            try:
                self.win.after_cancel(self._timer_job)
            except Exception:
                pass
            self._timer_job = None
        if hasattr(self, "timer_lbl"):
            self.timer_lbl.config(text="––:––")

    def _tick_timer(self):
        if not self.win.winfo_exists() or self._timer_end is None:
            return
        left = max(0, int(self._timer_end - time.time()))
        self.timer_lbl.config(text=f"{left // 60:02d}:{left % 60:02d}")
        if left <= 0:
            self._timer_end = None
            speak("Timer fertig!")
            act("wave", 80, "Time's up!", 100)
            return
        self._timer_job = self.win.after(500, self._tick_timer)

    def _build_quote(self):
        quotes = cfg.get("nice") or ["Keep going.", "One step at a time.", "You've got this."]
        q = random.choice(quotes)
        tk.Label(self.body, text=q, bg=self.bg, fg=FG, font=("Segoe UI", 11),
                 wraplength=200, justify="center").pack(expand=True, pady=12)
        ttk.Button(self.body, text="Neu", command=lambda: self._refresh_quote()).pack(pady=(0, 4))
        self.win.geometry("230x140")
        self._quote_lbl = self.body.winfo_children()[0]

    def _refresh_quote(self):
        quotes = cfg.get("nice") or ["Keep going."]
        if hasattr(self, "_quote_lbl"):
            self._quote_lbl.config(text=random.choice(quotes))

    def _build_volume(self):
        tk.Label(self.body, text="Spotify Lautstärke", bg=self.bg, fg=MUTED,
                 font=("Segoe UI", 9)).pack()
        self.vol_var = tk.IntVar(value=50)
        scale = ttk.Scale(self.body, from_=0, to=100, variable=self.vol_var, length=180,
                          command=lambda v: None)
        scale.pack(pady=8)
        self.vol_lbl = tk.Label(self.body, text="50 %", bg=self.bg, fg=FG, font=("Segoe UI", 12, "bold"))
        self.vol_lbl.pack()

        def set_vol(v=None):
            val = int(float(self.vol_var.get()))
            self.vol_lbl.config(text=f"{val} %")
            media_set_volume(val)

        scale.configure(command=lambda v: self.vol_lbl.config(text=f"{int(float(v))} %"))
        ttk.Button(self.body, text="Setzen", command=set_vol).pack(pady=6)
        row = ttk.Frame(self.body)
        row.pack()
        ttk.Button(row, text="−10", width=5, command=media_vol_down).pack(side="left", padx=3)
        ttk.Button(row, text="+10", width=5, command=media_vol_up).pack(side="left", padx=3)
        self.win.geometry("220x170")

    def _build_todo(self):
        self.todo_list = tk.Listbox(self.body, height=6, width=28, activestyle="none",
                                    bg=self.panel, fg=FG, relief="flat",
                                    selectbackground=self.accent)
        self.todo_list.pack(fill="both", expand=True)
        for task in pet.get("tasks", [])[:12]:
            self.todo_list.insert("end", task)
        entry = ttk.Entry(self.body)
        entry.pack(fill="x", pady=(6, 2))

        def add(*_):
            t = entry.get().strip()
            if t:
                pet.setdefault("tasks", []).append(t)
                self.todo_list.insert("end", t)
                entry.delete(0, "end")
                save_state()

        entry.bind("<Return>", add)
        row = ttk.Frame(self.body)
        row.pack(fill="x")
        ttk.Button(row, text="Add", command=add).pack(side="left")
        ttk.Button(row, text="✓ Done", command=lambda: self._todo_done()).pack(side="right")
        self.win.geometry("240x220")

    def _todo_done(self):
        sel = self.todo_list.curselection()
        if not sel:
            return
        idx = sel[0]
        self.todo_list.delete(idx)
        tasks = pet.get("tasks", [])
        if 0 <= idx < len(tasks):
            tasks.pop(idx)
            save_state()
            add_xp(3)

    def close(self):
        self._stop_timer()
        if self in widgets:
            widgets.remove(self)
        try:
            self.win.destroy()
        except tk.TclError:
            pass


def create_sticky_note():
    Widget("note", preset="frost")
    speak("Sticky note ready!")


def create_clock_widget():
    Widget("clock", preset="liquid")
    speak("Clock widget!")


def create_media_widget():
    Widget("media", preset="ocean")
    speak("Media controls!")


def create_calendar_widget():
    Widget("calendar", preset="crystal")
    speak("Calendar!")


def create_sysmon_widget():
    Widget("sysmon", preset="smoke")
    speak("System monitor!")


def create_timer_widget():
    Widget("timer", preset="rose")
    speak("Timer ready!")


def create_quote_widget():
    Widget("quote", preset="mist")
    speak("Here's a quote!")


def create_volume_widget():
    Widget("volume", preset="ocean")
    speak("Volume slider!")


def create_todo_widget():
    Widget("todo", preset="aurora")
    speak("Mini tasks!")


def close_all_widgets():
    for w in list(widgets):
        w.close()
    speak("All widgets closed.")


def list_widgets():
    if not widgets:
        speak("No widgets open.")
        return
    count = {}
    for w in widgets:
        count[w.kind] = count.get(w.kind, 0) + 1
    parts = [f"{count[k]}× {WIDGET_KINDS.get(k, k)}" for k in count]
    speak("Open: " + ", ".join(parts))


# ---------- climbing and chilling on windows ----------
perch = climbing = None  # window he stands on; climb in progress
chill_until = 0.0
lying = hidden_full = False
full_window = None


def window_rect(hwnd):
    """The window's edges, or None if it can't be stood on."""
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
        return None
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    width, height = r.right - r.left, r.bottom - r.top
    full = user32.IsZoomed(hwnd) or (width >= area.right - area.left and height >= area.bottom - area.top - 20)
    if full or width < 250 or height < 100 or r.top > area.bottom - 60 or r.top < area.top + 105 * S:
        return None
    if user32.GetWindowLongW(hwnd, -20) & (0x80 | 0x20):  # tool windows and see-through overlays
        return None
    return r


def front_window():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)  # front windows come first
    apps = app_windows()
    return next((h for h in found if h in apps and window_rect(h) is not None), None)


def start_climb(hwnd):
    """hwnd is the window to climb, or None for the side of the screen."""
    global climbing, perch, mode, timer
    r = window_rect(hwnd) if hwnd else None
    middle = x + W / 2
    if r:  # nearest side of the window that is on screen
        side = 1 if abs(middle - r.left) < abs(middle - r.right) else -1
        if r.left < area.left + 40:
            side = -1
        if r.right > area.right - 40:
            side = 1
    else:
        side = -1 if middle < (area.left + area.right) / 2 else 1
    climbing = {"hwnd": hwnd, "side": side, "step": "go", "hang": 90}
    perch = None
    mode, timer = "climb", float("inf")


def climb(quiet=False):
    hwnd = front_window()
    if hwnd:
        cfg["leave"] = False  # he can't climb a window and run from it
        start_climb(hwnd)
    elif not quiet:
        speak("I need a window with some\nroom above it, please!")


def climb_screen():
    start_climb(None)
    say("Spider mode!", 90)


def chill_on_app():
    """Go to a window and sit on its edge until told to jump down."""
    global chill_until
    chill_until = float("inf")
    if perch:
        say("Comfy.", 90)
    else:
        climb()


def jump_down():
    global perch, vy, chill_until, mode, climbing
    perch, climbing, vy, chill_until = None, None, -8, 0
    if mode in ("chill", "climb"):
        mode = "idle"


def towards(value, goal, step):
    return goal if abs(goal - value) <= step else value + math.copysign(step, goal - value)


def climb_step(k):
    global climbing, perch, x, y, vx, vy, mode, timer, target
    side, hwnd, step = climbing["side"], climbing["hwnd"], climbing["step"]
    if hwnd:
        r = window_rect(hwnd)
        if r is None:  # the window was closed
            climbing, mode = None, "idle"
            return
        wall = r.left if side == 1 else r.right
        top = r.top - H + 6
        bottom = min(floor, r.bottom - H + 6)
    else:
        wall = area.right if side == 1 else area.left
        top, bottom = area.top - 60 * S, floor
    edge = wall - W / 2 - side * 26 * S
    vx = vy = 0
    if step == "go":  # fall to the ground if needed, then walk to the wall
        if y < floor:
            y = min(floor, y + 12 * k)
        else:
            target = edge
            x = towards(x, edge, 2.8 * cfg["speed"] * k)
            y = floor
            if x == edge:
                climbing["step"] = "leap" if bottom < floor else "up"
    elif step == "leap":  # the window ends above the ground, so jump for it
        x = edge
        y = towards(y, bottom, 11 * k)
        if y == bottom:
            climbing["step"] = "up"
    elif step == "up":
        x = edge
        y = towards(y, top, 2.4 * cfg["speed"] * k)
        if y == top:
            climbing["step"] = "over" if hwnd else "hang"
    elif step == "over":  # pull himself onto the top
        goal = wall + side * 55 * S - W / 2
        x = towards(x, goal, 4 * k)
        y = top - math.sin(min(1.0, abs(x - edge) / (80 * S)) * math.pi) * 25
        if x == goal:
            climbing, perch, mode, timer, y = None, hwnd, "idle", 0, top
            say("Made it!", 90)
    else:  # hang on the screen edge, then let go
        climbing["hang"] -= k
        x, y = edge, top
        if climbing["hang"] <= 0:
            climbing, mode = None, "idle"
            x -= side * 30
            say("Wheee!", 90)


def covered():
    """True if another window now hides the edge Pip is on."""
    r = window_rect(perch)
    if r is None:
        return True
    px = int(min(max(x + W / 2, r.left + 5), r.right - 5))
    hit = user32.WindowFromPoint(wintypes.POINT(px, r.top + 45))
    top = user32.GetAncestor(hit, 2) if hit else 0
    pid = wintypes.DWORD()
    if top:
        user32.GetWindowThreadProcessId(top, ctypes.byref(pid))
    return bool(top) and top != perch and pid.value != os.getpid()


# ---------- full screen ----------
def fullscreen(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.right - r.left >= root.winfo_screenwidth()
            and r.bottom - r.top >= root.winfo_screenheight())


def check_fullscreen(hwnd, desktop):
    """Lie down quietly (if allowed) or hide while something is full screen."""
    global lying, hidden_full, perch, climbing, chill_until, mode, timer, x, y, vx, vy, next_question, full_window
    full = not desktop and fullscreen(hwnd)
    full_window = hwnd if full else None
    if full and cfg["chill_full"]:
        if hidden_full:
            hidden_full = False
            root.deiconify()
        if not lying:
            lying, perch, climbing, chill_until = True, None, None, 0
            mode, timer, vx, vy = "lie", float("inf"), 0, 0
            x, y = root.winfo_screenwidth() - W - 10, root.winfo_screenheight() - H
            close_question()
            next_question = time.time() + 45
            say("I'll just lie here.", 120)
    else:
        if lying:
            lying, mode, timer = False, "idle", 0
            close_question()
        if full != hidden_full:
            hidden_full = full
            if full:
                close_question()
                close_menu()
                clear_toys()
                root.withdraw()
            elif state == "here":
                root.deiconify()


def full_screen_over():
    w = full_window
    return (not user32.IsWindow(w) or not user32.IsWindowVisible(w)
            or user32.IsIconic(w) or not fullscreen(w))


# ---------- random questions ----------
QUESTIONS = [
    ("Do fish know they are wet?", "Yes", "No", "I knew you'd say that.", "Then who tells them?"),
    ("Is cereal soup?", "Yes", "No", "Bold. I respect it.", "The spoon disagrees."),
    ("Would you rather be tiny\nor giant?", "Tiny", "Giant", "Welcome to the club!", "Don't step on me!"),
    ("Is a hot dog a sandwich?", "Yes", "No", "Chaos. I love it.", "A wise human."),
    ("Have you had water today?", "Yes", "Not yet", "Hydration hero!", "Go on, I'll wait."),
    ("Do you think I have knees?", "Sure", "Nope", "Two excellent ones.", "Then what am I bending?"),
    ("Pineapple on pizza?", "Yum", "Never", "I'll bring the pineapple.", "Phew. Friends forever."),
    ("Could you beat one\nduck-sized horse?", "Easily", "Unsure", "Such confidence!", "They travel in herds..."),
    ("PLA or PETG?", "PLA", "PETG", "Smooth and easy.", "Tough choice. Literally."),
]
FULL_QUESTIONS = [
    ("What are you doing?", "Gaming", "Watching", "Ooh, good luck!", "Enjoy! I'll be quiet."),
    ("Is it going well?", "Yes!", "Not really", "Knew it.", "You've got this."),
    ("Are you comfy too?", "Yes", "No", "Best news.", "Fix that chair!"),
]
asking = None
next_question = time.time() + random.uniform(60, 120)


def close_question():
    global asking
    if asking:
        asking.destroy()
        asking = None


def ask_question():
    global asking, next_question
    close_question()
    question, first, second, reply1, reply2 = random.choice(FULL_QUESTIONS if lying else QUESTIONS)
    next_question = time.time() + (random.uniform(180, 300) if lying else random.uniform(150, 320))
    asking = box = tk.Toplevel(root)
    box.overrideredirect(True)
    box.attributes("-topmost", True)
    box.attributes("-alpha", cfg["glass"])
    px = min(max(x + W / 2 - 125, area.left), area.right - 260)
    py = min(max(y - 60, area.top + 10), area.bottom - 140)
    box.geometry(f"+{int(px)}+{int(py)}")
    frame = tk.Frame(box, bg=BG, highlightbackground=ACCENT, highlightthickness=2)
    frame.pack()
    tk.Label(frame, text=question, bg=BG, fg=FG, font=("Segoe UI", 11)).grid(
        row=0, column=0, columnspan=2, padx=14, pady=8)

    def answer(reply_):
        close_question()
        speak(reply_)

    for column, (label, reply_) in enumerate(((first, reply1), (second, reply2))):
        ttk.Button(frame, text=label, width=9, command=lambda r=reply_: answer(r)).grid(
            row=1, column=column, padx=6, pady=(0, 10))
    root.after(30000, lambda: close_question() if asking is box else None)


# ---------- more things to do ----------
TRICK_LINES = {"jacks": "Jumping jacks!", "stretch": "*yaaawn*", "guitar": "Air guitar!", "hop": "Boing boing!",
               "magic": "Ta-daa!", "meditate": "Ommm..."}
FORTUNES = ["A good idea will find you today.", "Your next print sticks on the first try.",
            "Someone will be glad you asked.", "Save your work. Just saying.",
            "A small break will solve a big problem.", "Luck is on your side after lunch."]


def trick(name=None):
    name = name or random.choice(list(TRICK_LINES))
    act(name, 320 if name == "meditate" else 160, TRICK_LINES[name], 70)


def fishing():
    act("fish", 420, "Shh... the fish.", 80)


def fortune():
    speak("Your fortune cookie:\n" + random.choice(FORTUNES))


sparks = []  # [x, y, vx, vy, life, colour] in window pixels


def burst(count=1):
    for _ in range(count):
        cx, cy = random.uniform(40, W - 40), random.uniform(25, H * 0.45)
        colour = random.choice(("#ff5d73", "#ffd23f", "#4cc9f0", "#80ed99", "#c77dff"))
        for i in range(16):
            a = i * math.pi / 8
            speed = random.uniform(1.5, 3.2)
            sparks.append([cx, cy, math.cos(a) * speed, math.sin(a) * speed, random.uniform(18, 34), colour])


def fireworks():
    burst(6)
    act("hop", 120, "Fireworks!", 70)


flakes = [[random.random(), random.random(), random.uniform(0.5, 1.4)] for _ in range(24)]
sign = 0.0  # how long the break sign stays up


def decorate(k):
    """Weather ambience, optional manual snow, fireworks – drawn over everything."""
    try:
        draw_weather_effects(k)
    except Exception:
        pass
    # Manual snow only if weather effects are off or weather still unknown.
    # Otherwise snow comes solely from Open-Meteo (category "snow").
    live = cfg.get("weather_effects") and weather_category() != "unknown"
    if cfg.get("snow") and not live:
        for f in flakes:
            f[1] += f[2] * k / H
            f[0] = (f[0] + math.sin(t + f[1] * 10) * 0.002) % 1
            if f[1] > 1:
                f[1] = 0.25
            r = 1 + f[2] * 1.5
            fx, fy = f[0] * W, f[1] * H
            c.create_oval(fx - r, fy - r, fx + r, fy + r, fill="white", outline="#8fb8d8")
    for p in sparks:
        p[0] += p[2] * k
        p[1] += p[3] * k
        p[3] += 0.08 * k
        p[4] -= k
        c.create_line(p[0], p[1], p[0] - p[2] * 2, p[1] - p[3] * 2, fill=p[5], width=3, capstyle="round")
    sparks[:] = [p for p in sparks if p[4] > 0]


def extras(k):
    """Everything that happens around Pip. Runs every tick."""
    global sign, mode, timer, target
    sign = max(0, sign - k)
    if perch and not climbing:
        if time.time() < chill_until and mode == "idle":
            mode, timer = "chill", float("inf")
        elif time.time() >= chill_until and mode == "chill":
            mode = "idle"
    if lying:
        clear_toys()
        if not grab and mode in ("idle", "lie", "wave", "walk"):
            mode, timer = "lie", float("inf")
    if state != "here" or hidden_full:
        clear_toys()
        close_question()
        return
    for toy in list(toys.values()):
        toy.move(k)
    for kind, life_ in (("ball", 2000), ("plane", 600)):
        if kind in toys and toys[kind].age > life_:
            remove(kind)
    chatting = any(w.winfo_exists() for w in windows.values())
    if (cfg["questions"] and not asking and not focus and not chatting and not panels
            and mode in ("idle", "walk", "chill", "lie") and time.time() > next_question):
        ask_question()
    if grab or mode not in ("idle", "walk"):
        return
    toy = toys.get("cookie") or toys.get("ball")
    if toy and not toy.held and toy.y > area.bottom - 110:
        if perch:
            jump_down()
            return
        goal = toy.x + 22 - W / 2
        if abs(goal - x) > 30:
            mode, timer, target = "walk", 60, goal
        elif toy.kind == "cookie":
            remove("cookie")
            change("satt", 30)
            add_xp(1)
            speak("Yum! Thank you!")
        elif toy.wait <= 0:
            side = 1 if root.winfo_pointerx() > toy.x else -1
            toy.vx, toy.vy, toy.wait, toy.age = side * 13, -19, 40, 0
            change("spass", 4)
            speak("Catch!")


def press(e):
    global grab, last, moved, vx, vy
    close_menu()
    if mode == "cling":
        fling()
        return
    if mode in ("balloon", "sleep", "skate", "pushup", "climb", "chill", "fish"):  # picking him up ends these
        act("idle", 0)
    grab, last, moved = (e.x, e.y), (e.x_root, e.y_root), False
    vx = vy = 0


def motion(e):
    global x, y, vx, vy, last, moved
    if grab is None:
        return
    dx, dy = e.x_root - last[0], e.y_root - last[1]
    moved = moved or abs(dx) + abs(dy) > 3
    x, y = e.x_root - grab[0], e.y_root - grab[1]
    vx, vy, last = dx, dy, (e.x_root, e.y_root)


def release(e):
    global grab
    clicked = grab is not None and not moved
    grab = None
    if clicked:
        nice()


def toggle(key):
    cfg[key] = not cfg[key]
    save_settings()
    say(("On: " if cfg[key] else "Off: ") + OPTIONS[key], 70)


OPTIONS = {"follow": "Maus folgen", "snow": "Schnee", "leave": "Bei Apps verstecken",
           "chill_apps": "Auf Apps chillen", "questions": "Zufällige Fragen",
           "chill_full": "Im Vollbild mitchillen", "weather_effects": "Wetter-Effekte",
           "weather_auto_snow": "Schnee vom Wetter", "mood_enabled": "Stimmungssystem",
           "night_dim": "Nachts dimmen"}


def cared(*entries):
    return [(label, lambda command=command: care(command)) for label, command in entries]


def menu_items():
    """(icon, label, command or submenu); None is a divider."""
    clip = [("Erklären", lambda: ask_clipboard("Explain this text simply:", "Erklären")),
            ("Zusammenfassen", lambda: ask_clipboard("Summarise this text briefly:", "Zusammenfassen")),
            ("Ins Englische", lambda: ask_clipboard("Translate this text into English:", "Übersetzen")),
            ("Rechtschreibung", lambda: ask_clipboard(
                "Correct this text in its own language and return only the corrected version:", "Korrigieren"))]
    options = [(("✓  " if cfg.get(key) else "○  ") + label, lambda key=key: toggle(key))
               for key, label in OPTIONS.items()]
    return [
        ("💬", "Frag mich was   Ctrl+Alt+P", open_chat),
        ("📋", "Kopierter Text (KI)", clip),
        None,
        ("🗨", "Reden", cared(("Sag was Nettes", nice), ("Witz erzählen", joke), ("Begrüße mich", greet),
                            ("Wie spät ist es?", tell_time), ("Glückskeks", fortune),
                            ("Stell mir eine Frage", ask_question),
                            ("Wie ist das Wetter?", tell_weather))),
        ("★", "Tricks", cared(("Tanzen", dance), ("Salto", flip), ("Jonglieren", juggle), ("Skateboard", skate),
                              ("Ballonfahrt", balloon), ("Liegestütze", pushups),
                              ("Hampelmann", lambda: trick("jacks")), ("Hüpfen", lambda: trick("hop")),
                              ("Luftgitarre", lambda: trick("guitar")), ("Zaubertrick", lambda: trick("magic")),
                              ("Feuerwerk", fireworks))),
        ("☕", "Alltag", cared(("Hinsetzen", sit), ("Schlafen", sleep), ("Essen", eat), ("Lesen", read),
                              ("Musik hören", music), ("Niesen", sneeze),
                              ("Dehnen", lambda: trick("stretch")), ("Meditieren", lambda: trick("meditate")),
                              ("Angeln", fishing), ("Kuscheln", love))),
        ("🎲", "Spielzeug", cared(("Keks geben", give_cookie), ("Ball spielen", play_ball),
                                  ("Papierflieger", paper_plane), ("Spielzeug wegräumen", clear_toys),
                                  ("Würfeln", dice), ("Münze werfen", coin),
                                  ("Ich nehme Schere", lambda: rps("Scissors")),
                                  ("Ich nehme Stein", lambda: rps("Rock")),
                                  ("Ich nehme Papier", lambda: rps("Paper")))),
        ("🎮", T("menu_games"), [
            (T("games_ttt"), open_tictactoe),
            (T("games_memory"), open_memory),
            (T("games_chess"), open_chess),
            (T("games_c4"), open_connect4),
            (T("games_rps"), open_rps_game),
            (T("games_guess"), open_number_guess),
            (T("games_react"), open_reaction),
            (T("games_hang"), open_hangman),
            (T("games_quiz"), open_quiz),
            (T("games_slots"), open_slots),
            (T("games_mines"), open_mines),
            (T("games_snake"), open_snake),
        ]),
        ("▣", "Fenster", cared(("Auf App chillen", chill_on_app), ("Fenster erklimmen", climb),
                               ("Bildschirmrand klettern", climb_screen), ("Runterspringen", jump_down))),
        ("🖱", "Maus", cared(("An Maus hängen", cling), ("Wegschleudern", fling))),
        None,
        ("🎵", "Musik / Spotify", [
            ("Play / Pause", media_play_pause),
            ("Nächster Titel", media_next),
            ("Vorheriger Titel", media_prev),
            ("Stop", media_stop),
            ("Lauter (+10%)", media_vol_up),
            ("Leiser (−10%)", media_vol_down),
            ("Stumm", media_mute),
            ("Was läuft gerade?", spotify_now_playing),
            ("Media-Widget öffnen", create_media_widget),
            ("Spotify verbinden…", spotify_login),
            ("Spotify trennen", spotify_logout),
        ]),
        ("🌤", "Wetter", [
            ("Wetter ansagen", tell_weather),
            ("Wetter neu laden", lambda: (fetch_weather(force=True), speak("Wetter wird geladen…"))),
        ]),
        ("📦", "Widgets (Liquid Glass)", [
            ("Notiz", create_sticky_note),
            ("Uhr", create_clock_widget),
            ("Kalender", create_calendar_widget),
            ("Musik / Media", create_media_widget),
            ("Lautstärke (Spotify)", create_volume_widget),
            ("System-Monitor", create_sysmon_widget),
            ("Timer / Pomodoro", create_timer_widget),
            ("Zitat", create_quote_widget),
            ("Mini-Tasks", create_todo_widget),
            ("Widgets auflisten", list_widgets),
            ("Alle schließen", close_all_widgets),
        ]),
        None,
        ("♥", "Wie geht's dir?", how_are_you),
        ("✔", "Aufgaben", open_tasks),
        ("⏱", "Fokus-Timer", [("Start (25 + 5 min)", start_focus), ("Stop", stop_focus)]),
        ("⏰", "Set an alarm", set_alarm),
        None,
        ("☰", "Options", options),
        ("🌐", T("menu_language"), [
            ("Deutsch", lambda: set_language("de")),
            ("English", lambda: set_language("en")),
        ]),
        ("⚙", T("menu_customize"), open_settings),
        ("✕", "Quit", quit_pip),
    ]


panels = []  # open menu panels, the main one first
mouse_down = True


def close_menu(level=0):
    while len(panels) > level:
        panels.pop()["win"].destroy()


def open_panel(items, px, py, level=0, left_of=None):
    close_menu(level)
    items = [item if item is None or len(item) == 3 else ("", *item) for item in items]
    win, canvas = floating()
    font = tkfont.Font(family="Segoe UI", size=10)
    width = max(font.measure(item[1]) for item in items if item) + 82
    tops, top = [], 8
    for item in items:
        tops.append((top, top + (32 if item else 11), item))
        top = tops[-1][1]
    height = top + 8
    canvas.config(width=width, height=height)
    rounded(canvas, 1, 1, width - 2, height - 2, 16, fill=BG, outline=EDGE)
    glow = rounded(canvas, 6, 0, width - 6, 30, 10, fill=ACCENT, outline="", state="hidden")
    for y1, y2, item in tops:
        if item is None:
            canvas.create_line(16, y1 + 5, width - 16, y1 + 5, fill=EDGE)
            continue
        canvas.create_text(24, y1 + 16, text=item[0], fill=MUTED, font=("Segoe UI Symbol", 10))
        canvas.create_text(44, y1 + 16, text=item[1], fill=FG, font=font, anchor="w")
        if isinstance(item[2], list):
            canvas.create_text(width - 18, y1 + 16, text="›", fill=MUTED, font=("Segoe UI", 13))
    if px + width > area.right:
        px = (left_of if left_of is not None else px) - width
    px, py = max(area.left, int(px)), max(area.top, int(min(py, area.bottom - height)))
    win.geometry(f"{width}x{height}+{px}+{py}")
    panel = {"win": win, "canvas": canvas, "box": (px, py, px + width, py + height), "row": None}
    panels.append(panel)

    def row_at(event):
        return next((i for i, (y1, y2, item) in enumerate(tops) if item and y1 <= event.y < y2), None)

    def hover(event):
        i = row_at(event)
        if i == panel["row"]:
            return
        panel["row"] = i
        close_menu(level + 1)
        if i is None:
            canvas.itemconfig(glow, state="hidden")
            return
        y1, _, item = tops[i]
        top_ = min(canvas.coords(glow)[1::2])
        canvas.move(glow, 0, y1 + 1 - top_)
        canvas.itemconfig(glow, state="normal")
        if isinstance(item[2], list):
            open_panel(item[2], px + width - 4, py + y1 - 8, level + 1, px + 4)

    def click(event):
        i = row_at(event)
        if i is None:
            return
        command = tops[i][2][2]
        if isinstance(command, list):
            panel["row"] = None
            hover(event)
        else:
            close_menu()
            root.after(10, command)

    canvas.bind("<Motion>", hover)
    canvas.bind("<ButtonRelease-1>", click)


def show_menu(px, py):
    global mouse_down
    mouse_down = True
    open_panel(menu_items(), px, py)


def watch_menu():
    """Close the menu on Escape or a click anywhere else."""
    global mouse_down
    down = bool((user32.GetAsyncKeyState(1) | user32.GetAsyncKeyState(2)) & 0x8000)
    if panels:
        px, py = root.winfo_pointerx(), root.winfo_pointery()
        inside = any(x1 <= px < x2 and y1 <= py < y2 for x1, y1, x2, y2 in (p["box"] for p in panels))
        if (down and not mouse_down and not inside) or user32.GetAsyncKeyState(0x1B) & 0x8000:
            close_menu()
    mouse_down = down


c.bind("<ButtonPress-1>", press)
c.bind("<B1-Motion>", motion)
c.bind("<ButtonRelease-1>", release)
c.bind("<ButtonRelease-3>", right_click)
c.bind("<Double-Button-1>", lambda e: care(love) if mode != "cling" else None)


def apply_glass():
    root.attributes("-alpha", cfg["solid"])
    for win in [bubble_win, settings_window, *windows.values()]:
        if win is not None and win.winfo_exists():
            win.attributes("-alpha", cfg["glass"])


def apply_size():
    """Resize the window and keep his feet where they are."""
    global S, W, H, floor, x, y
    cx, feet = x + W / 2, y + H
    S = cfg["size"]
    W, H = size_for(S)
    floor = area.bottom - H
    c.config(width=W, height=H)
    x = min(max(cx - W / 2, area.left), area.right - W)
    y = min(feet - H, floor)


def open_settings():
    global settings_window
    if settings_window is not None and settings_window.winfo_exists():
        settings_window.lift()
        return
    win = settings_window = tk.Toplevel(root)
    win.title(f"Customize {cfg['name']}  ·  Ultimate {VERSION}")
    win.attributes("-topmost", True)
    win.resizable(False, False)
    dress(win)
    tabs = ttk.Notebook(win)
    tabs.pack(fill="both", expand=True, padx=8, pady=8)
    look, behave, texts, ai, weather_tab, spotify_tab = (ttk.Frame(tabs, padding=10) for _ in range(6))
    tabs.add(look, text="Look")
    tabs.add(behave, text="Behaviour")
    tabs.add(texts, text="Sayings")
    tabs.add(ai, text="AI")
    tabs.add(weather_tab, text="Weather")
    tabs.add(spotify_tab, text="Spotify")

    def row(frame, label, widget):
        n = frame.grid_size()[1]
        ttk.Label(frame, text=label).grid(row=n, column=0, sticky="w", pady=3, padx=(0, 10))
        widget.grid(row=n, column=1, sticky="we", pady=3)

    def bind_value(var, key):
        def changed(*_):
            try:
                cfg[key] = var.get()
            except tk.TclError:
                return  # half-typed number
            if key == "size":
                apply_size()
            elif key in ("glass", "solid"):
                apply_glass()
            elif key == "topmost":
                root.attributes("-topmost", cfg["topmost"])
        var.trace_add("write", changed)
        return var

    name = bind_value(tk.StringVar(win, cfg["name"]), "name")
    row(look, "Name", ttk.Entry(look, textvariable=name))

    lang_var = tk.StringVar(win, cfg.get("lang", "en"))
    row(look, T("label_language"), ttk.Combobox(look, textvariable=lang_var, values=["de", "en"],
                                                state="readonly", width=12))
    def _lang_changed(*_):
        if lang_var.get() in ("de", "en"):
            cfg["lang"] = lang_var.get()
            save_settings()
    lang_var.trace_add("write", _lang_changed)

    for label, key, low, high in (("Size", "size", 0.6, 2.0),):
        var = bind_value(tk.DoubleVar(win, cfg[key]), key)
        row(look, label, ttk.Scale(look, from_=low, to=high, variable=var, length=180))
    for label, key, low in (("Menu and window opacity", "glass", 0.5), ("Figure opacity", "solid", 0.3)):
        var = bind_value(tk.DoubleVar(win, cfg[key]), key)
        row(look, label, ttk.Scale(look, from_=low, to=1.0, variable=var, length=180))
    for label, key, choices in (("Hat", "hat", HATS), ("Glasses", "glasses", GLASSES)):
        var = bind_value(tk.StringVar(win, cfg[key]), key)
        row(look, label, ttk.Combobox(look, textvariable=var, values=choices, state="readonly"))
    for label, key in (("Line colour", "ink"), ("Body colour", "body"),
                       ("Scarf colour", "scarf"), ("Hat colour", "hatcolor")):
        button = tk.Button(look, bg=cfg[key], activebackground=cfg[key], width=22, height=1, relief="flat",
                           bd=0, highlightthickness=1, highlightbackground=EDGE, cursor="hand2")

        def pick(key=key, button=button, label=label):
            colour = colorchooser.askcolor(cfg[key], title=label, parent=win)[1]
            if colour and colour.lower() != KEY:  # KEY would be invisible
                cfg[key] = colour
                button.config(bg=colour, activebackground=colour)

        button.config(command=pick)
        row(look, label, button)
    var = bind_value(tk.BooleanVar(win, cfg["show_scarf"]), "show_scarf")
    row(look, "Wear a scarf", ttk.Checkbutton(look, variable=var))

    for label, key, low, high in (("Walking speed", "speed", 0.4, 3.0), ("How active", "activity", 0.0, 3.0)):
        var = bind_value(tk.DoubleVar(win, cfg[key]), key)
        row(behave, label, ttk.Scale(behave, from_=low, to=high, variable=var, length=180))
    for label, key in (("Always on top", "topmost"), ("Hide when I open apps", "leave"), ("Chill on apps", "chill_apps"),
                       ("Random questions", "questions"), ("Chill with me in full screen", "chill_full"),
                       ("Snow", "snow"), ("Follow my mouse", "follow"), ("Food, energy and fun", "needs")):
        var = bind_value(tk.BooleanVar(win, cfg[key]), key)
        row(behave, label, ttk.Checkbutton(behave, variable=var))
    for label, key in (("Water reminder (min, 0 = off)", "water"),
                       ("Break reminder (min, 0 = off)", "pause")):
        var = bind_value(tk.IntVar(win, cfg[key]), key)
        row(behave, label, ttk.Spinbox(behave, from_=0, to=600, textvariable=var, width=8))

    boxes = {}
    for label, key in (("Nice things", "nice"), ("Jokes", "jokes")):
        ttk.Label(texts, text=f"{label} (one per line, | = new line)").pack(anchor="w")
        box = tk.Text(texts, width=48, height=7, wrap="none")
        box.insert("1.0", "\n".join(s.replace("\n", " | ") for s in cfg[key]))
        box.pack(pady=(2, 8))
        boxes[key] = box

    outer = ai
    provider = bind_value(tk.StringVar(win, cfg["provider"]), "provider")
    choice = ttk.Frame(outer)
    choice.pack(anchor="w", pady=(0, 8))
    holder = ttk.Frame(outer)
    holder.pack(fill="x")
    gemini_box, ollama_box = ttk.Frame(holder), ttk.Frame(holder)

    def show_provider():
        gemini_box.pack_forget()
        ollama_box.pack_forget()
        (ollama_box if provider.get() == "ollama" else gemini_box).pack(fill="x")

    for label, value in (("Ollama (on this PC)", "ollama"), ("Gemini (Google)", "gemini")):
        ttk.Radiobutton(choice, text=label, value=value, variable=provider,
                        command=show_provider).pack(side="left", padx=(0, 12))

    ttk.Label(ollama_box, text="Model (empty = the smallest, so fastest)").pack(anchor="w")
    local_model = bind_value(tk.StringVar(win, cfg["ollama_model"]), "ollama_model")
    local_list = ttk.Combobox(ollama_box, textvariable=local_model, values=[])
    local_list.pack(fill="x", pady=(2, 8))
    ttk.Label(ollama_box, text="Ollama address").pack(anchor="w")
    url = bind_value(tk.StringVar(win, cfg["ollama_url"]), "ollama_url")
    ttk.Entry(ollama_box, textvariable=url).pack(fill="x", pady=(2, 8))
    local_status = ttk.Label(ollama_box, text="", wraplength=330)

    def load_local():
        address = url.get().strip()
        local_status.config(text="Connecting...")
        found = queue.Queue()

        def work():
            try:
                found.put((ollama_models(address), None))
            except Exception as e:
                found.put((None, str(e)))

        def wait():
            if not win.winfo_exists():
                return
            try:
                names, error = found.get_nowait()
            except queue.Empty:
                win.after(100, wait)
                return
            if error:
                local_status.config(text=error)
            else:
                local_list.config(values=names)
                local_status.config(text=f"Connected! Found {len(names)} models.")

        threading.Thread(target=work, daemon=True).start()
        wait()

    ttk.Button(ollama_box, text="Load my models", style="Accent.TButton", command=load_local).pack(anchor="w")
    local_status.pack(anchor="w", pady=(6, 8))
    show_provider()
    if cfg["provider"] == "ollama":
        load_local()
    ai = gemini_box
    google = ttk.Button(ai, text="Sign in with Google and get a key", style="Accent.TButton")
    google.pack(fill="x")
    ttk.Label(ai, wraplength=330, foreground=MUTED,
              text="Sign in in the Google window, create or pick a key and click "
                   "Copy. I'll do the rest.").pack(anchor="w", pady=(4, 10))
    ttk.Label(ai, text="API key").pack(anchor="w")
    key_entry = ttk.Entry(ai, width=50, show="•")
    key_entry.insert(0, api_key())
    key_entry.pack(anchor="w", fill="x", pady=(2, 8))
    ttk.Label(ai, text="Model").pack(anchor="w")
    model = bind_value(tk.StringVar(win, cfg["model"]), "model")
    models = ttk.Combobox(ai, textvariable=model, values=["gemini-flash-latest"])
    models.pack(anchor="w", fill="x", pady=(2, 8))
    ttk.Label(outer, text=f"What {cfg['name']} should be like").pack(anchor="w")
    persona = tk.Text(outer, width=48, height=4, wrap="word")
    persona.insert("1.0", cfg["persona"])
    persona.pack(fill="x", pady=(2, 8))
    status = ttk.Label(ai, text="Questions and copied text are sent to Google.", wraplength=330)

    def load_models():
        key = key_entry.get().strip()
        if not key:
            status.config(text="Please enter the key first.")
            return
        status.config(text="Connecting...")
        found = queue.Queue()

        def work():
            try:
                listed = request("models?pageSize=1000", key).get("models", [])
                found.put(([m["name"].split("/", 1)[1] for m in listed
                            if m["name"].startswith("models/gemini")
                            and "generateContent" in m.get("supportedGenerationMethods", [])], None))
            except Exception as e:
                found.put((None, str(e)))

        def wait():
            if not win.winfo_exists():
                return
            try:
                names, error = found.get_nowait()
            except queue.Empty:
                win.after(100, wait)
                return
            if error:
                status.config(text=error)
            else:
                models.config(values=names)
                status.config(text=f"Connected! Found {len(names)} models.")

        threading.Thread(target=work, daemon=True).start()
        wait()

    ttk.Button(ai, text="Test connection / load models", command=load_models).pack(anchor="w")
    waiting = [None]  # id of the running clipboard check

    def watch_clipboard(until):
        """Only while connecting: take the key as soon as it has been copied."""
        waiting[0] = None
        if not win.winfo_exists():
            return
        try:
            copied = root.clipboard_get().strip()
        except tk.TclError:
            copied = ""
        if looks_like_key(copied):
            key_entry.delete(0, "end")
            key_entry.insert(0, copied)
            root.clipboard_clear()  # don't leave the key lying around
            keep_texts()
            win.deiconify()
            win.lift()
            load_models()
            come_back()
            speak("Got the key!")
        elif time.time() < until:
            waiting[0] = win.after(700, watch_clipboard, until)
        else:
            status.config(text="No key copied. Click sign in again.")

    def sign_in():
        if waiting[0]:
            win.after_cancel(waiting[0])
        open_sign_in()
        status.config(text="Waiting for the copied key...")
        watch_clipboard(time.time() + 600)

    google.config(command=sign_in)
    status.pack(anchor="w", pady=(6, 0))

    # ----- Weather tab -----
    ttk.Label(weather_tab, text="Live-Wetter (Open-Meteo)", font=("Segoe UI", 11, "bold")).pack(anchor="w")
    ttk.Label(weather_tab, wraplength=360, foreground=MUTED,
              text="Stadt für Open-Meteo (öffentlich, ohne API-Key). "
                   "Leer = Berlin. Effekte: Regen, Schnee, Sonne, Wolken.").pack(anchor="w", pady=(4, 10))
    ttk.Label(weather_tab, text="Standort (Stadt)").pack(anchor="w")
    loc_var = bind_value(tk.StringVar(win, cfg.get("location", "Berlin")), "location")
    ttk.Entry(weather_tab, textvariable=loc_var, width=40).pack(anchor="w", fill="x", pady=(2, 6))
    for label, key in (("Wetter-Effekte anzeigen", "weather_effects"),
                       ("Schnee vom Wetter steuern", "weather_auto_snow")):
        var = bind_value(tk.BooleanVar(win, cfg.get(key, True)), key)
        ttk.Checkbutton(weather_tab, text=label, variable=var).pack(anchor="w", pady=2)
    wx_status = ttk.Label(weather_tab, text="", wraplength=360, foreground=MUTED)
    wx_status.pack(anchor="w", pady=(8, 4))

    def refresh_wx_status():
        if not win.winfo_exists():
            return
        if weather.get("busy"):
            wx_status.config(text="Lade Wetter …")
        elif weather.get("code") is not None:
            temp = weather.get("temp")
            temp_s = f"{temp:.0f}°C" if temp is not None else "?"
            wx_status.config(text=f"{weather_label()} · {temp_s} · {weather.get('place') or '?'}")
        elif weather.get("error"):
            wx_status.config(text=f"Fehler: {weather['error'][:80]}")
        else:
            wx_status.config(text="Noch kein Wetter geladen.")

    def do_weather_fetch():
        save_settings()
        fetch_weather(force=True)
        wx_status.config(text="Lade Wetter …")

        def poll(n=0):
            if not win.winfo_exists():
                return
            refresh_wx_status()
            if weather.get("busy") and n < 40:
                win.after(250, poll, n + 1)
        win.after(200, poll)

    ttk.Button(weather_tab, text="Wetter jetzt aktualisieren", style="Accent.TButton",
               command=do_weather_fetch).pack(anchor="w", pady=(4, 8))
    refresh_wx_status()

    # ----- Spotify tab -----
    ttk.Label(spotify_tab, text="Spotify Web API (PKCE)", font=("Segoe UI", 11, "bold")).pack(anchor="w")
    ttk.Label(spotify_tab, wraplength=400, foreground=MUTED,
              text="WICHTIG: Redirect URI im Dashboard EXAKT so\n"
                   "(ohne Leerzeichen, ohne / am Ende):").pack(anchor="w", pady=(4, 2))
    uri_row = ttk.Frame(spotify_tab)
    uri_row.pack(anchor="w", fill="x", pady=(0, 6))
    uri_lbl = ttk.Label(uri_row, text="http://127.0.0.1:8899/callback", font=("Consolas", 10))
    uri_lbl.pack(side="left")
    def copy_uri():
        try:
            win.clipboard_clear()
            win.clipboard_append("http://127.0.0.1:8899/callback")
            sp_status.config(text="Redirect URI kopiert – im Dashboard einfügen & speichern.")
        except Exception:
            pass
    ttk.Button(uri_row, text="URI kopieren", command=copy_uri).pack(side="left", padx=8)
    ttk.Label(spotify_tab, wraplength=400, foreground=MUTED,
              text="Dann Client ID eintragen → Verbinden → im Browser erlauben.\n"
                   "Wenn die Adresse ?code= enthält: kopieren und in Pip einfügen.\n"
                   "Fehler „Konfiguration stimmt nicht“ = URI im Dashboard falsch.").pack(anchor="w", pady=(0, 10))
    ttk.Label(spotify_tab, text="Client ID").pack(anchor="w")
    sp_id = bind_value(tk.StringVar(win, cfg.get("spotify_client_id", "") or ""), "spotify_client_id")
    ttk.Entry(spotify_tab, textvariable=sp_id, width=48).pack(anchor="w", fill="x", pady=(2, 8))
    sp_status = ttk.Label(spotify_tab, text="", wraplength=360)
    if spotify_has_token():
        sp_status.config(text="Verbunden (Token vorhanden).")
    else:
        sp_status.config(text="Noch nicht verbunden.")
    sp_status.pack(anchor="w", pady=(0, 8))
    sp_btns = ttk.Frame(spotify_tab)
    sp_btns.pack(anchor="w")
    def do_sp_connect():
        keep_texts()
        # force-save client id from the field
        cfg["spotify_client_id"] = sp_id.get().strip()
        save_settings()
        if not cfg["spotify_client_id"]:
            messagebox.showwarning("Spotify", "Bitte zuerst die Client ID eintragen.", parent=win)
            return
        spotify_login()
    ttk.Button(sp_btns, text="Mit Spotify verbinden", style="Accent.TButton",
               command=do_sp_connect).pack(side="left", padx=(0, 8))
    ttk.Button(sp_btns, text="Trennen", command=lambda: (spotify_logout(),
               sp_status.config(text="Getrennt."))).pack(side="left")

    def keep_texts():
        cfg["persona"] = persona.get("1.0", "end").strip()
        try:
            if key_entry.get().strip():
                with open(KEY_FILE, "w", encoding="utf-8") as f:
                    f.write(key_entry.get().strip())
            elif os.path.exists(KEY_FILE):
                os.remove(KEY_FILE)
        except OSError:
            messagebox.showwarning("Save", "The key could not be saved.", parent=win)
        for key, box in boxes.items():
            lines = box.get("1.0", "end").splitlines()
            cfg[key] = ["\n".join(p.strip() for p in s.split("|")) for s in lines if s.strip()]

    def done():
        keep_texts()
        if not save_settings():
            messagebox.showwarning("Save", f"Could not save:\n{FILE}", parent=win)
        win.destroy()

    def reset():
        if messagebox.askyesno("Reset", "Reset everything to default?", parent=win):
            cfg.update(DEFAULTS)
            apply_size()
            apply_glass()
            root.attributes("-topmost", cfg["topmost"])
            save_settings()
            win.destroy()
            open_settings()

    buttons = ttk.Frame(win)
    buttons.pack(fill="x", padx=8, pady=(0, 8))
    ttk.Button(buttons, text="Save", command=done, style="Accent.TButton").pack(side="right")
    ttk.Button(buttons, text="Default", command=reset).pack(side="left")
    win.protocol("WM_DELETE_WINDOW", done)  # closing also saves


def line(*p, color=None, width=5):
    c.create_line(*p, fill="white", width=width + 4, capstyle="round", joinstyle="round")
    c.create_line(*p, fill=color or cfg["ink"], width=width, capstyle="round", joinstyle="round")


user32 = ctypes.windll.user32


def windows_now():
    found = set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            found.add(hwnd)
        return True

    user32.EnumWindows(each, 0)
    return found


def app_windows():
    """Open app windows, the kind that have a button on the taskbar."""
    found = set()
    for hwnd in windows_now():
        if user32.GetWindowTextLengthW(hwnd) == 0 or user32.GetWindowLongW(hwnd, -20) & 0x80:  # tool window
            continue
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            continue
        cloaked = ctypes.c_int(0)  # Windows hides some closed apps only this way
        try:
            ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        except (AttributeError, OSError):
            pass
        if not cloaked.value:
            found.add(hwnd)
    return found


seen = windows_now()
opened = dict.fromkeys(app_windows(), 0.0)  # window -> when it was first noticed


def closed_an_app():
    """True if a window that was open for a while is gone now."""
    now = time.time()
    current = app_windows()
    gone = [hwnd for hwnd in opened if hwnd not in current]
    real = any(now - opened[hwnd] > 2 for hwnd in gone)  # ignore splash screens
    for hwnd in gone:
        del opened[hwnd]
        seen.discard(hwnd)  # if it shows up again, it counts as new
    for hwnd in current:
        opened.setdefault(hwnd, now)
    return real


def watch():  # say bye when a new app window appears, come back when one is closed
    global state, text, text_timer, mode, timer
    closed = closed_an_app()
    if full_window and full_screen_over():
        check_fullscreen(0, True)
    hwnd = user32.GetForegroundWindow()
    if hwnd:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, name, 256)
        if pid.value != os.getpid() and state == "here":
            check_fullscreen(hwnd, name.value in ("Progman", "WorkerW", "Shell_TrayWnd"))
        if name.value in ("Progman", "WorkerW"):
            if state != "here":
                come_back()
                act("wave", 60, "I'm back!", 80)
        elif (pid.value != os.getpid() and hwnd not in seen
              and user32.GetWindowTextLengthW(hwnd) > 0):
            seen.add(hwnd)
            mine = [settings_window, *windows.values()]
            if (cfg["leave"] and state != "gone" and mode not in ("cling", "think")
                    and not any(w is not None and w.winfo_exists() for w in mine)):
                state = "leaving"
                act("wave", 80, "Bye! See you soon.", 80)
    if closed and state != "here":
        come_back()
        seen.update(windows_now())  # the window behind it is not a new one
        act("wave", 60, "I'm back!", 80)
    root.after(300, watch)


def shape(points, fill, outline=None, width=2):
    c.create_polygon(*points, fill=fill, outline=outline or cfg["ink"], width=width)


def dot(px, py, r, fill, outline=None, width=2):
    c.create_oval(px - r, py - r, px + r, py + r, fill=fill, outline=outline or cfg["ink"], width=width)


def heart(px, py, r):
    shape([px, py + r, px - r, py, px - r, py - r * 0.6, px - r / 2, py - r, px, py - r / 2,
           px + r / 2, py - r, px + r, py - r * 0.6, px + r, py], "#e63962", "#e63962")


def note(px, py):
    dot(px, py, 4, cfg["ink"])
    line(px + 4, py, px + 4, py - 16, px + 11, py - 12, width=2)


def accessories(P):
    """Glasses and hat. P turns points relative to the head centre into canvas points."""
    ink, colour = cfg["ink"], cfg["hatcolor"]
    if cfg["glasses"] != "None":
        for ex in (-8, 8):
            px, py = P(ex, -3)
            dot(px, py, 7, "#222222" if cfg["glasses"] == "Sunglasses" else "")
        line(*P(-2, -3, 2, -3), width=2)
    hat = cfg["hat"]
    if hat == "Cap":
        shape(P(-18, -10, -14, -22, 0, -26, 14, -22, 18, -10), colour)
        line(*P(8, -11, 30, -9), color=colour, width=5)
    elif hat == "Top hat":
        shape(P(-13, -17, -13, -40, 13, -40, 13, -17), ink)
        line(*P(-20, -17, 20, -17), width=5)
        line(*P(-11, -22, 11, -22), color=colour, width=5)
    elif hat == "Crown":
        shape(P(-15, -15, -18, -33, -8, -24, 0, -37, 8, -24, 18, -33, 15, -15), "#f4c430")
    elif hat == "Party hat":
        shape(P(-12, -16, 0, -44, 12, -16), colour)
        dot(*P(0, -45), 5, cfg["scarf"])
    elif hat == "Santa hat":
        shape(P(-17, -12, -6, -34, 10, -38, 24, -22, 12, -26, 17, -12), "#d62828")
        line(*P(-17, -12, 17, -12), color="#f1f1f1", width=8)
        dot(*P(24, -21), 5, "#f1f1f1")
    elif hat == "Headphones":
        line(*P(-20, 0, -17, -17, 0, -24, 17, -17, 20, 0), width=4)
        for ex in (-20, 20):
            dot(*P(ex, 2), 7, colour)


def hanging(px, py, a, drag):
    """Draw Pip from his hands at (px, py), turned by angle a."""
    def turn(*p):
        out = []
        for i in range(0, len(p), 2):
            dx, dy = p[i], p[i + 1]
            out += [px + dx * math.cos(a) + dy * math.sin(a),
                    py - dx * math.sin(a) + dy * math.cos(a)]
        return out

    ink = cfg["ink"]
    kick = math.sin(t * 2) * 4
    line(*turn(0, 75, -9 - drag / 2 + kick, 90, -12 - drag + kick, 105))
    line(*turn(0, 75, 9 - drag / 2 - kick, 90, 12 - drag - kick, 105))
    line(*turn(0, 45, 0, 75))
    for side in (-1, 1):
        line(*turn(0, 48, 27 * side, 26, 0, 0))
    hx, hy = turn(0, 25)
    dot(hx, hy, 19, cfg["body"], width=4)
    for ex in (-7, 7):  # wide eyes
        dot(*turn(ex, 22), 4, ink)
        dot(*turn(ex - 1, 20.5), 1.3, "white", "white", 0)
    for ex in (-12, 12):
        dot(*turn(ex, 31), 3, "#ff9eb0", "#ff9eb0", 0)
    dot(*turn(0, 34), 4, ink)
    if cfg["show_scarf"]:
        flap = math.sin(t * 3) * 6
        line(*turn(-10, 46, 10, 46), color=cfg["scarf"], width=7)
        line(*turn(-6, 46, -20 - drag, 52 + flap, -36 - drag * 2, 48 - flap), color=cfg["scarf"], width=7)
    accessories(lambda *p: turn(*[v + (25 if i % 2 else 0) for i, v in enumerate(p)]))
    dot(px, py, 7, cfg["body"], width=3)


def figure():
    """Draw Pip standing, in base coordinates (220 x 210, feet at y = 204)."""
    # Smoother multi-frequency dance motion
    s = (math.sin(t * 2.2) * 0.7 + math.sin(t * 3.1) * 0.3) if mode == "dance" else 0
    walking = mode == "walk" or bool(mode == "climb" and climbing and climbing["step"] == "go" and y >= floor)
    sitting = mode in ("sit", "read")
    skating, lying, pushing = mode == "skate", mode == "sleep", mode == "pushup"
    face = -1 if (walking or skating) and target < x else 1
    # Slightly softer, continuous walk cycle
    walk_phase = t * 2.15
    swing = math.sin(walk_phase) if walking else 0
    cx, ground = 110, 204
    ink, body, scarf = cfg["ink"], cfg["body"], cfg["scarf"]
    breathe = math.sin(t * 0.55) * 1.8
    # Smoother vertical bob (less abrupt)
    bob = (1 - math.cos(walk_phase * 2)) * 2.2 if walking else abs(s) * 8 if mode == "dance" else breathe
    squash = max(0, dust) * 0.85  # bends his knees when he lands
    somersault = face * (1 - timer / FLIP) * 2 * math.pi if mode == "flip" else 0
    lift = abs(math.sin(somersault / 2)) * 55
    if skating:
        lift, bob, squash = 9, 0, 6
    tuck = math.sin(abs(somersault) / 2) * 16
    low = (math.sin(t * 1.6) + 1) / 2  # push-up depth
    hip = ground - (6 if sitting else 34 + bob - squash)
    neck = hip - 30
    hx = cx + s * 8 + (face * 4 if walking else 0)
    if mode == "sneeze" and timer < 25:
        hx += 10
    hy, ay = neck - 19, neck + 8

    def turn(*p):  # rotate around his middle for the backflip
        out = []
        for i in range(0, len(p), 2):
            dx, dy = p[i] - cx, p[i + 1] - (ground - 48)
            out += [cx + dx * math.cos(somersault) - dy * math.sin(somersault),
                    ground - 48 - lift + dx * math.sin(somersault) + dy * math.cos(somersault)]
        return out

    def limb(*p, color=None, width=5):
        line(*turn(*p), color=color, width=width)

    if lying or pushing:  # both poses are horizontal
        head_y = ground - 20 if lying else ground - 40 + low * 24
        neck_x = cx - 16
        hip_y = ground - 8 if lying else ground - 20 + low * 10
        limb(neck_x, head_y + 4, cx + 14, hip_y, cx + 48, ground - 4)
        if pushing:
            limb(neck_x, head_y + 4, neck_x - 10, (head_y + ground) / 2, neck_x, ground - 2)
        head_x = cx - 34
        dot(head_x, head_y, 19, body, width=4)
        for ex in (-7, 7):
            if lying:
                line(head_x + ex - 4, head_y - 2, head_x + ex + 4, head_y - 2, width=2)
            else:
                dot(head_x + ex, head_y - 3, 3, ink)
        line(head_x - 4, head_y + 8, head_x + 4, head_y + 8, width=2)
        if cfg["show_scarf"]:
            line(neck_x - 2, head_y - 6, neck_x - 2, head_y + 12, color=scarf, width=8)
        accessories(lambda *p: [v + (head_y if i % 2 else head_x) for i, v in enumerate(p)])
        if lying:
            for i in range(3):
                rise = (t * 0.12 + i / 3) % 1
                c.create_text(head_x + 12 + rise * 30, head_y - 28 - rise * 45, text="z", fill=ink,
                              font=("Segoe UI", -max(1, int((10 + rise * 10) * S)), "bold"), tags="label")
        return

    if skating:  # board and wheels
        line(cx - 30, ground - 8, cx + 30, ground - 8, color=cfg["hatcolor"], width=6)
        for wx in (-20, 20):
            dot(cx + wx, ground - 3, 4, ink)
    if mode == "balloon":
        sway = math.sin(t) * 5
        line(cx + 22, ay - 22, cx + 30 + sway, hy - 34, width=1)
        c.create_oval(cx + 12 + sway, hy - 76, cx + 48 + sway, hy - 32,
                      fill=cfg["hatcolor"], outline=ink, width=3)

    if sitting:
        limb(cx, hip, cx + 18, ground - 18, cx + 30, ground)
        limb(cx, hip, cx + 24, ground - 8, cx + 40, ground)
    else:
        for side in (-1, 1):  # two legs with knees
            phase = swing * side
            foot_x = cx + side * (11 - tuck / 2) + face * phase * 16
            foot_y = ground - tuck - (max(0, math.cos(t * 2) * side) * 9 if walking else 0)
            if mode == "dance":
                foot_y -= max(0, s * side) * 14
            if skating:
                foot_y = ground - 2
            bend = face * 7 if walking else side * (3 + squash + tuck / 2 + abs(s) * 6)
            limb(cx, hip, (cx + foot_x) / 2 + bend, (hip + foot_y) / 2, foot_x, foot_y)
    limb(cx, hip, hx, neck)
    bite = max(0, math.sin(t * 2)) if mode == "eat" else 0
    for side in (-1, 1):  # arms with elbows
        elbow, hand = (side * 14, 12), (side * 19, 24 + breathe)
        if mode == "read":
            elbow, hand = (side * 20, 14), (side * 16, 12)
        elif sitting:
            elbow, hand = (side * 17, 12), (side * 20, 28)
        elif grab or mode == "flip":
            elbow, hand = (side * 20, -4), (side * 24, -24)
        elif walking:
            elbow, hand = (-side * swing * 10, 14), (-side * swing * 20 + face * 7, 21)
        elif mode == "dance":
            wave = math.sin(t * 5 + side * 1.5)
            elbow, hand = (side * 22, 2 + wave * 6), (side * 28, -18 * s * side + wave * 8)
        elif mode == "think" and side == 1:
            elbow, hand = (20, 14), (7, -4)
        elif mode == "wave" and side == 1:
            elbow, hand = (22, 2), (26 + math.sin(t * 3.5) * 10, -24)
        elif mode == "juggle":
            elbow, hand = (side * 17, 15), (side * 27, 8 + math.sin(t * 4 + side) * 6)
        elif mode == "eat" and side == 1:
            elbow, hand = (22, 10), (18 - bite * 12, 4 - bite * 12)
        elif mode == "balloon" and side == 1:
            elbow, hand = (18, -10), (22, -30)
        elif skating:
            elbow, hand = (side * 20, 4), (side * 34, 0)
        limb(hx, ay, hx + elbow[0], ay + elbow[1], hx + hand[0], ay + hand[1])

    px, py = turn(hx, hy)
    dot(px, py, 19, body, width=4)
    blink = mode == "sit" or t % 14 < 0.6 or (mode == "sneeze" and timer < 45)
    look = face * 3 if walking or skating else max(-3, min(3, (root.winfo_pointerx() - x - W / 2) / 80))
    if mode == "read":
        look = math.sin(t * 0.8) * 2
    for ex in (-7, 7):
        if mode == "love":
            heart(*turn(hx + ex, hy - 3), 5)
        elif blink or mode in ("dance", "music"):
            happy = -3 if mode in ("dance", "music") else 0
            limb(hx + ex - 4, hy - 2, hx + ex, hy - 2 + happy, hx + ex + 4, hy - 2, width=2)
        else:
            dot(*turn(hx + ex + look, hy - 3), 3.5, ink)
            dot(*turn(hx + ex + look - 1, hy - 4.5), 1.2, "white", "white", 0)
    for ex in (-12, 12):  # rosy cheeks
        dot(*turn(hx + ex + look / 2, hy + 5), 3, "#ff9eb0", "#ff9eb0", 0)
    if mode in ("eat", "sneeze"):
        dot(*turn(hx + look, hy + 8), 3 + bite * 2 if mode == "eat" else 5, ink)
    else:
        limb(hx - 7 + look, hy + 6, hx + look, hy + 11, hx + 7 + look, hy + 6, width=2)
    if cfg["show_scarf"]:
        limb(hx - 10, neck, hx + 10, neck, color=scarf, width=8)
        speed, flap = (16 if walking or skating else 0), math.sin(t * 2)
        limb(hx - 8 * face, neck, hx - (22 + speed) * face, neck + 9 - speed / 3 + flap * 5,
             hx - (36 + speed) * face, neck + 14 - speed * 0.8 - flap * 6, color=scarf, width=7)
    accessories(lambda *p: turn(*[v + (hy if i % 2 else hx) for i, v in enumerate(p)]))

    if mode == "think":
        for i in range(3):
            dot(cx + 30 + i * 11, hy - 8 - i * 7 - max(0, math.sin(t * 2 - i)) * 4, 3 + i, "white")
    elif mode == "music":
        if cfg["hat"] != "Headphones":
            for ex in (-20, 20):
                dot(hx + ex, hy + 2, 7, cfg["hatcolor"])
        for i in range(3):
            rise = (t * 0.15 + i / 3) % 1
            note(cx + (-1) ** i * (32 + rise * 20), hy + 20 - rise * 50)
    elif mode == "love":
        for i in range(4):
            rise = (t * 0.2 + i / 4) % 1
            heart(cx + (-1) ** i * (28 + i * 6), hy + 10 - rise * 45, 7)
    elif mode == "juggle":
        for i, colour in enumerate(("#e63962", "#2a9d8f", "#f4c430")):
            a = t * 1.8 + i * 2 * math.pi / 3
            dot(cx + math.cos(a) * 28, ay - 22 - math.sin(a) * 30, 7, colour)
    elif mode == "eat":
        fx, fy = hx + 18 - bite * 12, ay + 4 - bite * 12
        shape([fx - 9, fy - 9, fx + 13, fy - 9, fx, fy + 10], "#f4c430")
        dot(fx + 1, fy - 3, 3, "#d62828", "#d62828")
    elif mode == "read":
        top = ay - 1
        shape([cx - 20, top, cx, top + 6, cx + 20, top, cx + 20, top + 24,
               cx, top + 30, cx - 20, top + 24], cfg["hatcolor"], width=3)
        line(cx, top + 6, cx, top + 30, width=2)
    elif mode == "sneeze" and timer < 25:
        for dy in (-8, 2, 12):
            line(hx + 28, hy + 6 + dy / 3, hx + 44, hy + 6 + dy, width=2)

    if dust > 0:  # little puffs on landing
        spread = 22 + (8 - dust) * 4
        for side in (-1, 1):
            r = dust / 2 + 1
            dot(cx + side * spread, ground - r, r, "white")


def pixels(size):
    """A font size that grows with Pip."""
    return ("Segoe UI", -max(1, int(size * 1.33 * S)), "bold")


def head(hx, hy, closed=False, yawn=False):
    ink = cfg["ink"]
    dot(hx, hy, 19, cfg["body"], width=4)
    for ex in (-7, 7):
        if closed or t % 14 < 0.6:
            line(hx + ex - 4, hy - 3, hx + ex + 4, hy - 3, width=2)
        else:
            dot(hx + ex, hy - 3, 3.5, ink)
            dot(hx + ex - 1, hy - 4.5, 1.2, "white", "white", 0)
    for ex in (-12, 12):
        dot(hx + ex, hy + 5, 3, "#ff9eb0", "#ff9eb0", 0)
    if yawn:
        dot(hx, hy + 9, 5, ink)
    else:
        line(hx - 7, hy + 6, hx, hy + 11, hx + 7, hy + 6, width=2)
    accessories(lambda *p: [v + (hy if i % 2 else hx) for i, v in enumerate(p)])


def scarf_line(*p, width=7):
    if cfg["show_scarf"]:
        line(*p, color=cfg["scarf"], width=width)


def draw_climber():
    """Side view: hands and feet take turns on the wall."""
    side, moving = climbing["side"], climbing["step"] == "up"
    cx, ground = 110, 204
    wall = cx + side * 26
    reach = math.sin(t * 1.6) * 12 if moving else 0
    hip, neck = ground - 36, ground - 66
    for k, away in ((1, -1), (-1, 1)):
        foot = ground - 8 - max(0, reach * k)
        line(cx, hip, cx + side * (18 + away * 4), hip + 6 - reach * k / 2, wall, foot)
    line(cx, hip, cx + side * 4, neck)
    for k in (1, -1):
        line(cx + side * 4, neck + 8, cx + side * (8 - k * 14), neck + 2 - reach * k,
             wall, neck - 22 - reach * k * 1.4)
    hx, hy = cx - side * 3, neck - 19
    head(hx, hy)
    scarf_line(hx - 9, neck, hx + 11, neck)
    scarf_line(hx, neck, hx - side * 20, neck + 12 + math.sin(t) * 4, hx - side * 30, neck + 28)


def draw_chill():
    """Sitting on the edge, swinging his feet."""
    cx, edge = 110, 170
    for k in (-1, 1):
        swing = math.sin(t * 0.9 + k * 1.3) * 11
        line(cx, edge - 3, cx + k * 13, edge + 3, cx + k * 12 + swing, edge + 30 - abs(swing) / 3)
    neck = edge - 33
    line(cx, edge - 3, cx, neck)
    doing = int(t / 40) % 3
    line(cx, neck + 8, cx - 17, neck + 19, cx - 24, edge - 2)
    if doing == 1:
        line(cx, neck + 8, cx + 24, neck + 4, cx + 28 + math.sin(t * 3) * 10, neck - 22)
    else:
        line(cx, neck + 8, cx + 17, neck + 19, cx + 24, edge - 2)
    head(cx + math.sin(t * 0.3) * (8 if doing == 2 else 2), neck - 19)
    scarf_line(cx - 10, neck, cx + 10, neck, width=8)
    scarf_line(cx - 8, neck, cx - 25, neck + 8 + math.sin(t) * 4, cx - 40, neck + 13)


def draw_nap():
    """Asleep on a pillow under a blanket."""
    ground = 202
    breathe = math.sin(t * 0.35) * 3
    c.create_oval(128, ground - 20, 196, ground + 2, fill="white", outline=cfg["ink"], width=3)
    line(62, ground - 10, 40, ground - 6)
    line(62, ground - 6, 44, ground)
    head(160, ground - 30 + breathe / 3, closed=True)
    c.create_polygon(54, ground + 2, 58, ground - 22, 96, ground - 34 - breathe,
                     132, ground - 32 - breathe, 146, ground - 16, 148, ground + 2,
                     fill="#4a78c9", outline=cfg["ink"], width=3, smooth=True)
    scarf_line(130, ground - 28 - breathe, 144, ground - 8)
    for i in range(3):
        rise = (t * 5 + i * 24) % 72
        c.create_text(168 + math.sin(rise / 12) * 6 + rise / 6, ground - 56 - rise, text="z",
                      fill=cfg["ink"], font=pixels(9 + rise / 9))


def draw_lie():
    """On his tummy: kicking his feet, waving, or having a nap."""
    doing = int(t / 45) % 4
    if doing == 3:
        draw_nap()
        return
    ground = 202
    hx, hy = 78, ground - 48 - math.sin(t * 0.5) * 1.5
    chest, hip = (88, ground - 17), (136, ground - 4)
    for k, knee in ((1, (164, ground - 2)), (-1, (156, ground - 3))):
        kick = math.sin(t * (1.4 if doing == 1 else 0.7)) * 12 * k
        line(*hip, *knee, knee[0] + kick + 2, ground - 36 + abs(kick) / 3)
    line(*chest, 110, ground - 6, *hip)
    head(hx, hy)
    scarf_line(chest[0] - 9, chest[1] - 10, chest[0] + 6, chest[1] - 8, width=8)
    scarf_line(chest[0] + 4, chest[1] - 9, 112, ground - 25 + math.sin(t) * 3, 128, ground - 20 - math.sin(t) * 3)
    line(*chest, 62, ground, hx - 14, hy + 18)
    if doing == 2:
        line(*chest, 110, ground - 34, 112 + math.sin(t * 3) * 10, ground - 62)
    else:
        line(*chest, 100, ground, hx + 14, hy + 18)


def draw_trick():
    cx, ground, ink = 110, 204, cfg["ink"]
    jump = abs(math.sin(t * 1.8)) * 26 if mode in ("hop", "jacks") else 0
    rock = math.sin(t * 2.2) * 6 if mode == "guitar" else 0
    hip, neck = ground - 34 - jump, ground - 64 - jump
    hx = cx + rock
    spread = 11 + (abs(math.sin(t * 1.8)) * 20 if mode == "jacks" else 6 if mode == "guitar" else 0)
    line(cx - spread, ground - jump, cx, hip, cx + spread, ground - jump)
    line(cx, hip, hx, neck)
    ay = neck + 8
    head(hx, neck - 19, closed=mode == "stretch", yawn=mode == "stretch")
    if mode == "jacks":
        up = math.sin(t * 1.8)
        for k in (-1, 1):
            line(hx, ay, hx + k * 30, ay - up * 14, hx + k * (40 - abs(up) * 20), ay - up * 40)
    elif mode == "stretch":
        reach = math.sin(t * 0.7) * 6
        for k in (-1, 1):
            line(hx, ay, hx + k * 30, ay - 14, hx + k * (26 + reach), ay - 46 - reach)
    elif mode == "guitar":
        strum = math.sin(t * 6) * 6
        line(hx, ay, hx - 26, ay + 6, hx - 34, ay - 8)
        line(hx, ay, hx + 24, ay + 6, hx + 8, ay + 24 + strum)
        line(hx - 40, ay - 12, hx + 4, ay + 22, color="#8a5a2b", width=6)
        c.create_oval(hx - 6, ay + 12, hx + 22, ay + 36, fill="#c98a45", outline=ink, width=3)
        for i in range(2):
            rise = (t * 8 + i * 30) % 60
            c.create_text(hx + 42 + i * 8, ay - rise, text="\u266a", fill=ink, font=pixels(14))
    elif mode == "magic":
        line(hx, ay, hx - 22, ay + 12, hx - 34, ay + 16)
        line(hx, ay, hx + 24, ay + 2, hx + 40, ay - 8)
        line(hx + 40, ay - 8, hx + 58, ay - 26, width=3)  # wand
        for i in range(5):
            a = t * 1.3 + i * 1.26
            dot(hx + 58 + math.cos(a) * 12, ay - 26 + math.sin(a) * 12, 2.5, "#ffd23f", "#ffd23f", 0)
        rise = min(26, max(0, (150 - timer) * 0.5))  # the rabbit comes out
        bx, by = hx - 46, ground - 24 - rise
        for ex in (-5, 5):
            c.create_oval(bx + ex - 4, by - 24, bx + ex + 4, by - 4, fill="white", outline=ink, width=2)
        dot(bx, by, 10, "white")
        dot(bx - 3, by - 2, 1.5, ink)
        dot(bx + 3, by - 2, 1.5, ink)
        shape([bx - 16, ground - 26, bx + 16, ground - 26, bx + 12, ground, bx - 12, ground], "#222222")
    else:
        for k in (-1, 1):
            line(hx, ay, hx + k * 16, ay + 14, hx + k * 22, ay + 24 - jump)
    scarf_line(hx - 10, neck, hx + 10, neck, width=8)
    scarf_line(hx - 8, neck, hx - 26, neck + 8 - jump / 3, hx - 42, neck + 12 - jump / 1.5 + math.sin(t) * 5)


def draw_meditate():
    """Floating cross-legged."""
    cx = 110
    seat = 172 + math.sin(t * 0.6) * 6
    for i in range(3):
        r = (t * 2 + i * 20) % 60
        c.create_oval(cx - 24 - r, 200 - r / 8, cx + 24 + r, 204 + r / 10, outline="#8ecbff", width=2)
    line(cx, seat, cx - 34, seat + 6, cx + 6, seat + 14)
    line(cx, seat, cx + 34, seat + 6, cx - 6, seat + 14)
    neck = seat - 32
    line(cx, seat, cx, neck)
    for k in (-1, 1):
        line(cx, neck + 8, cx + k * 22, neck + 22, cx + k * 34, seat - 2)
    head(cx, neck - 19, closed=True)
    scarf_line(cx - 10, neck, cx + 10, neck, width=8)


def draw_fishing():
    cx, ground = 80, 204
    hip, neck = ground - 8, ground - 40
    line(cx, hip, cx + 20, ground - 22, cx + 36, ground)
    line(cx, hip, cx + 28, ground - 12, cx + 46, ground)
    line(cx, hip, cx, neck)
    line(cx, neck + 8, cx + 14, neck + 20, cx + 30, neck + 8)
    head(cx, neck - 19)
    scarf_line(cx - 10, neck, cx + 10, neck, width=8)
    line(cx + 22, neck + 14, cx + 92, neck - 46, color="#8a5a2b", width=4)
    catch = (t % 40) > 33  # something bites every now and then
    bob = ground - 8 + math.sin(t * (6 if catch else 1)) * (5 if catch else 2)
    c.create_oval(cx + 66, ground - 6, cx + 122, ground + 4, fill="#4cc9f0", outline="#2a7f9e", width=2)
    line(cx + 92, neck - 46, cx + 94, bob, width=1)
    dot(cx + 94, bob, 4, "#e5383b")
    if catch:
        fx, fy = cx + 112, ground - 34 - abs(math.sin(t * 2)) * 14
        c.create_oval(fx - 10, fy - 6, fx + 10, fy + 6, fill="#ffa62b", outline=cfg["ink"], width=2)
        shape([fx + 9, fy, fx + 18, fy - 7, fx + 18, fy + 7], "#ffa62b")


def draw_sign():
    line(154, 72, 154, 150, color="#7a4a1f", width=6)
    c.create_rectangle(18, 8, 202, 74, fill="#ffe9a8", outline="#7a4a1f", width=4)
    c.create_text(110, 41, text="Break time!\nStretch and drink water", font=pixels(11),
                  fill="#1d3340", justify="center")


def shrink(factor):
    """Make the lying pose about as big as standing Pip."""
    for item in c.find_all():
        if c.type(item) != "text":
            c.itemconfig(item, width=max(1, float(c.itemcget(item, "width")) * factor))
    c.scale("all", 110, 204, factor, factor)


def scale_figure():
    """Scale everything from base coordinates to the chosen size."""
    c.scale("all", 110, 204, S, S)
    c.move("all", W / 2 - 110, H - 6 - 204)
    for item in c.find_all():
        if c.type(item) != "text":
            c.itemconfig(item, width=float(c.itemcget(item, "width")) * S)


def bubble():
    global bubble_shown
    if text_timer <= 0 or state == "gone" or hidden_full or sign > 0:
        if bubble_shown:
            bubble_shown = None
            bubble_win.geometry(PARKED)
        return
    if not bubble_shown or bubble_shown[0] != text:
        bubble_canvas.delete("all")
        label = bubble_canvas.create_text(0, 0, text=text, font=bubble_font, fill=FG,
                                          justify="center", anchor="nw", width=260)
        x1, y1, x2, y2 = bubble_canvas.bbox(label)
        bw, bh = max(60, x2 - x1 + 30), y2 - y1 + 20
        bubble_canvas.config(width=bw, height=bh + 11)
        bubble_canvas.coords(label, (bw - (x2 - x1)) / 2, 10)
        mid = bw / 2
        rounded(bubble_canvas, 1, 1, bw - 2, bh, 14, fill=BG, outline=ACCENT, width=2)
        bubble_canvas.create_polygon(mid - 9, bh - 1, mid, bh + 10, mid + 9, bh - 1, fill=BG, outline="")
        bubble_canvas.create_line(mid - 9, bh, mid, bh + 10, mid + 9, bh, fill=ACCENT, width=2)
        bubble_canvas.tag_raise(label)
        bubble_shown = (text, bw, bh + 11)
    # sit just above his head (lower when he lies down, higher for props)
    height = {"cling": 124, "fling": 124, "sleep": 75, "pushup": 70, "balloon": 164,
              "juggle": 124, "love": 130, "music": 130, "think": 124, "climb": 125, "chill": 116, "lie": 80,
              "meditate": 130, "fish": 100, "jacks": 150, "stretch": 156, "hop": 140, "guitar": 120,
              "magic": 130}.get(mode, 112)
    if cfg["hat"] != "None" and mode not in ("sleep", "pushup", "balloon", "cling", "fling"):
        height += 18
    _, bw, bh = bubble_shown
    bx = min(max(x + W / 2 - bw / 2, area.left), area.right - bw)
    # Extra Abstand nach oben bei Wolken, damit Text nicht in den Wolken steckt
    cat = weather_category() if cfg.get("weather_effects") else "unknown"
    cloud_lift = 28 if cat in ("mostly_clear", "partly_cloudy", "overcast", "fog", "rain", "storm", "snow") else 0
    by = max(area.top, y + H - 6 - height * S - bh - cloud_lift) + sink * sink * (3 - 2 * sink) * H
    try:
        bubble_win.attributes("-topmost", True)
        bubble_win.lift()
    except Exception:
        pass
    bubble_win.geometry(f"{bw}x{bh}+{int(bx)}+{int(by)}")


def draw(k=1.0):
    c.delete("all")
    if mode == "cling":
        hanging(110, GY, angle, max(-18, min(18, spin * 120)))
    elif mode == "fling":  # tumble around his middle
        hanging(110 - 55 * math.sin(angle), 140 - 55 * math.cos(angle), angle, 8)
    elif mode == "climb" and climbing and climbing["step"] not in ("go", "leap"):
        draw_climber()
    elif mode == "chill":
        draw_chill()
    elif mode == "lie":
        draw_lie()
        shrink(0.72)
    elif mode == "meditate":
        draw_meditate()
    elif mode == "fish":
        draw_fishing()
    elif mode in TRICK_LINES:
        draw_trick()
    else:
        figure()
    if sign > 0 and mode not in ("cling", "fling", "climb", "lie"):
        draw_sign()
    scale_figure()
    decorate(k)
    bubble()
    c.move("all", 0, sink * sink * (3 - 2 * sink) * H)  # ease below the taskbar


def reminders():
    global alarm, last_water, last_pause
    if mode in ("cling", "fling") or grab:
        return
    now = time.time()
    message = None
    if alarm and now >= alarm[0]:
        message, alarm = "⏰ " + alarm[1], None
    elif cfg["water"] > 0 and now - last_water >= cfg["water"] * 60:
        message, last_water = "Have a sip\nof water!", now
    elif cfg["pause"] > 0 and now - last_pause >= cfg["pause"] * 60:
        global sign
        sign, last_pause = 330, now
        come_back()
    if message:
        come_back()
        act("wave", 200, message, 330)


def surprise():
    """Something Pip does on his own."""
    global target, last_sit, chill_until
    if perch:
        what = random.choices(["walk", "sit", "talk", "wave", "down"], [50, 20, 15, 10, 8])[0]
    else:
        what = random.choices(
            ["walk", "chill", "edge", "trick", "flip", "dance", "juggle", "eat", "read", "music", "sneeze",
             "skate", "pushup", "fish", "plane", "talk"],
            [50, 5 if cfg["chill_apps"] else 0, 1, 10, 4, 5, 3, 4, 3, 4, 3, 2, 2, 2, 1, 3])[0]
    if not perch and time.time() - last_sit > 600 and random.random() < 0.05:
        last_sit = time.time()
        sit()  # at most once every ten minutes
    elif what == "walk":
        target = random.uniform(area.left, area.right - W)
        act("walk", 200)
    elif what == "chill":
        chill_until = time.time() + 70
        climb(quiet=True)
    elif what == "sit":
        act("sit", 300, "Nice view up here.")
    elif what == "down":
        jump_down()
    elif what == "talk":
        nice()
    else:
        {"edge": climb_screen, "trick": trick, "wave": lambda: act("wave", 60), "flip": flip, "dance": dance,
         "juggle": juggle, "eat": eat, "read": read, "music": music, "sneeze": sneeze, "skate": skate,
         "pushup": pushups, "fish": fishing, "plane": paper_plane}[what]()


hotkey_down = False


def hotkey():  # Ctrl+Alt+P opens the chat from anywhere
    global hotkey_down
    down = all(user32.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x50))
    if down and not hotkey_down:
        open_chat()
    hotkey_down = down


def tick():
    global x, y, vx, vy, t, mode, timer, target, text_timer, sink, state, clock, angle, spin, dust
    global perch, climbing, chill_until
    start = time.perf_counter()
    # Target ~60 fps, smooth delta. Cap so big lags don't teleport him.
    dt = start - clock
    k = min(dt / (1 / 60), 2.5)
    clock = start
    t += 0.10 * k          # slightly slower global phase for smoother look
    dust = max(0, dust - 0.55 * k)
    text_timer -= k * 1.1
    timer -= k * 1.1
    # Night dim: slightly lower opacity late at night
    if cfg.get("night_dim") and state == "here":
        hour = time.localtime().tm_hour
        if hour >= 23 or hour < 6:
            target_a = max(0.45, cfg["solid"] * 0.7)
        else:
            target_a = cfg["solid"]
        try:
            cur = float(root.attributes("-alpha") or cfg["solid"])
            if abs(cur - target_a) > 0.02:
                root.attributes("-alpha", cur + (target_a - cur) * 0.05 * k)
        except Exception:
            pass
    if state == "leaving":
        if mode != "wave":  # wave first, then slide down
            sink = min(1.0, sink + 0.02 * k)
        if sink == 1.0:
            state = "gone"
            close_menu()
            root.withdraw()
    elif state == "rising":
        sink = max(0.0, sink - 0.03 * k)
        if sink == 0.0:
            state = "here"
    reminders()
    check_focus()
    check_answers()
    hotkey()
    watch_menu()
    if mode == "sneeze" and timer <= 20 and timer + k > 20:
        say("ACHOO!", 50)
        dust = 8
    if timer <= 0:
        mode = "idle"
    if mode == "cling" and user32.GetAsyncKeyState(0x1B):
        let_go()
    extras(k)
    if climbing and (mode != "climb" or grab or state != "here"):
        climbing = None  # something interrupted him
        if mode == "climb":
            mode = "idle"
    level, lo, hi = floor, area.left, area.right - W
    if perch:
        r = window_rect(perch)
        if r is None or (grab and moved) or mode in ("cling", "fling") or state != "here" or covered():
            perch, chill_until = None, 0
            if mode == "chill":
                mode = "idle"  # window closed or he was taken off it
        else:
            level = r.top - H + 6 + (34 * S if mode == "chill" else 0)  # chilling: legs hang over the edge
            lo, hi = r.left - W / 2 + 30 * S, r.right - W / 2 - 30 * S
    if lying:
        level = root.winfo_screenheight() - H
    if climbing:
        climb_step(k)
    elif mode == "cling":
        hands_x, hands_y = W / 2, H - 6 + (GY - 204) * S
        nx, ny = root.winfo_pointerx() - hands_x, root.winfo_pointery() - hands_y
        # pendulum: gravity pulls down, moving the mouse sets him swinging
        spin += (-0.03 * math.sin(angle) - (nx - x - vx) * math.cos(angle) / 250) * k
        spin *= 0.95 ** k
        angle = max(-1.3, min(1.3, angle + spin * k))
        vx, x, y = nx - x, nx, ny
    elif mode == "balloon" and not grab:
        # up first, then drift; gravity brings him down softly afterwards
        vy = -2.0 if y > area.top + 150 and timer > 80 else 0.0 if timer > 80 else 1.6
        x += math.sin(t * 0.5) * 1.2 * k
        y = min(floor, y + vy * k)
        if y >= floor and timer <= 80:
            mode, dust = "idle", 5
    elif not grab:
        vy += 1.2 * k
        x += vx * k
        y += vy * k
        if y >= level:
            if vy > 6:
                dust = 8
            y = level
            vy = -vy * 0.4 if vy > 12 else 0
            vx *= 0.8 ** k
        if state == "here" and mode == "idle" and y >= level and not hidden_full:
            mouse = root.winfo_pointerx() - W / 2
            if cfg["follow"] and abs(mouse - x) > 120:
                target = min(max(mouse, area.left), area.right - W)
                perch = None
                act("walk", 200)
            elif not cfg["follow"] and not focus and random.random() < 0.012 * cfg["activity"] * k:
                surprise()
        if perch:
            x = min(max(x, lo), hi)
        if mode in ("walk", "skate"):
            d = (min(max(target, lo), hi) if perch else target) - x
            step = (7.0 if mode == "skate" else 2.5) * cfg["speed"] * k
            if abs(d) < 4:
                mode = "idle"
            else:
                x += math.copysign(min(step, abs(d)), d)
    if mode == "fling":
        angle += vx * 0.012 * k
        if y < area.top - 60:
            y, vy = area.top - 60, abs(vy) * 0.6
        if y >= level and abs(vy) < 1 and abs(vx) < 3:
            mode, angle = "idle", 0.0
            speak("Ha! Again!")
    if mode not in ("cling", "climb") and (x < area.left or x > area.right - W):
        x = min(max(x, area.left), area.right - W)
        vx = -vx
    root.geometry(f"{W}x{H}+{int(x)}+{int(y)}")
    draw(k)
    spent = int((time.perf_counter() - start) * 1000)
    # Aim for ~60 fps; spend a little less time sleeping on fast machines
    root.after(max(1, 14 - spent), tick)


ctypes.windll.winmm.timeBeginPeriod(1)  # precise timer, less stutter
clock = time.perf_counter()
tick()
watch()
life()
try:
    fetch_weather(force=True)
except Exception:
    pass


def weather_loop():
    try:
        fetch_weather(force=False)
    except Exception:
        pass
    root.after(30 * 60 * 1000, weather_loop)


root.after(12_000, weather_loop)
root.mainloop()
