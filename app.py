# app.py
import streamlit as st
import time
import re
import math
import html
import json
import urllib.error
import urllib.request
import swisseph as swe
from datetime import time as dtime, date, datetime, timedelta

# 1. Page Configuration & Modern Theme Styling
st.set_page_config(page_title="AstroKin", page_icon="🔮", layout="centered")

st.markdown("""
    <style>
    .stApp {
        background: linear-gradient(135deg, #0f0c20 0%, #15102a 50%, #060410 100%);
        color: #e2e8f0;
    }
    .main-title {
        text-align: center;
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #a78bfa, #f472b6, #38bdf8);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0px;
    }
    .sub-title {
        text-align: center;
        color: #94a3b8;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    .stButton>button {
        width: 100%;
        border-radius: 12px;
        font-weight: bold;
        background: linear-gradient(90deg, #6366f1, #8b5cf6);
        color: white;
        border: none;
        padding: 0.6rem 1rem;
        transition: all 0.3s ease;
    }
    .stButton>button:hover {
        background: linear-gradient(90deg, #4f46e5, #7c3aed);
        box-shadow: 0 0 15px rgba(139, 92, 246, 0.5);
    }
    </style>
""", unsafe_allow_html=True)

st.markdown("<h1 class='main-title'>🔮 AstroKin</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>Authentic Indian Vedic Family Matrix Analysis</p>", unsafe_allow_html=True)

def read_secret(name):
    """Read one value from Streamlit secrets.

    A missing .streamlit/secrets.toml makes st.secrets raise
    StreamlitSecretNotFoundError. That is treated exactly like a missing
    value: it becomes an empty string and the page still loads.
    """
    try:
        return st.secrets.get(name, "")
    except Exception:
        return ""

gemini_api_key = read_secret("GEMINI_API_KEY")

# With a key set, the AI reading sends family details to Google. Say so where
# the person can see it, in one plain line, and only when a key is present.
if gemini_api_key:
    st.sidebar.caption(
        "A Gemini key is set, so pressing Reveal Cosmic Dynamics sends each member's "
        "name, birth details and place of birth to Google's Gemini API. Remove "
        "GEMINI_API_KEY from .streamlit/secrets.toml to keep everything on this machine."
    )

# Callback logic to wipe out stale AI calculations if user mutates parameters
def clear_stale_analysis():
    st.session_state.analysis_results = None
    st.session_state.last_analysis_key = None
    st.session_state.selected_member = None
    # The Vedic signs are stale too, so they go with the reading.
    st.session_state.astrology_results = None
    st.session_state.analysis_source = None
    st.session_state.analysis_problem = None

def build_family_key(members):
    """Stable, hashable snapshot of the data an analysis was generated from -
    used only within a single running session, to avoid re-calling the AI
    when 'Reveal Cosmic Dynamics' is clicked again with unchanged data."""
    valid = [m for m in members if m["name"].strip() != ""]
    return tuple(
        (m["name"], m["gender"], m["dob"].isoformat(), m["tob"].isoformat(), m["pob"])
        for m in valid
    )

# 2. Initialize Permanent Session State Keys
# No file-based persistence: family data and analysis results always start
# blank on every restart, living only in memory for the current session.
if "family_members" not in st.session_state:
    st.session_state.family_members = [
        {"name": "", "gender": "Male", "dob": date(2000, 1, 1), "tob": dtime(12, 0), "pob": ""},
        {"name": "", "gender": "Male", "dob": date(1975, 1, 1), "tob": dtime(12, 0), "pob": ""}
    ]

if "analysis_results" not in st.session_state:
    st.session_state.analysis_results = None

if "last_analysis_key" not in st.session_state:
    st.session_state.last_analysis_key = None

if "astrology_results" not in st.session_state:
    st.session_state.astrology_results = None

if "selected_member" not in st.session_state:
    st.session_state.selected_member = None

if "analysis_source" not in st.session_state:
    st.session_state.analysis_source = None

if "analysis_problem" not in st.session_state:
    st.session_state.analysis_problem = None

def add_member():
    st.session_state.family_members.append(
        {"name": "", "gender": "Male", "dob": date(2000, 1, 1), "tob": dtime(12, 0), "pob": ""}
    )
    clear_stale_analysis()

# --- Offline Birthplace Lookup -----------------------------------
# Replaces geopy (Nominatim) + timezonefinder + pytz entirely. Those made
# a LIVE network call to OpenStreetMap on every single Rashi calculation -
# any timeout, rate-limit, or flaky connection would silently fall back to
# a different code path, which is exactly what made results look
# inconsistent run-to-run despite the underlying astronomy being
# deterministic. This table has no network dependency at all: the same
# input always resolves to the exact same coordinates and UTC offset,
# every time, on every machine, forever.
#
# Format: "city key" -> (latitude, longitude, utc_offset_hours)
# Indian cities use a fixed +5.5 (IST never observes DST). International
# entries use STANDARD time offset (not adjusted for daylight saving) -
# an acceptable approximation for a fallback table; this app's primary
# audience is Indian Vedic astrology use cases.
CITY_INFO = {
    "bangalore": (12.9716, 77.5946, 5.5),
    "bengaluru": (12.9716, 77.5946, 5.5),
    "mumbai": (19.0760, 72.8777, 5.5),
    "bombay": (19.0760, 72.8777, 5.5),
    "delhi": (28.7041, 77.1025, 5.5),
    "new delhi": (28.6139, 77.2090, 5.5),
    "chennai": (13.0827, 80.2707, 5.5),
    "madras": (13.0827, 80.2707, 5.5),
    "kolkata": (22.5726, 88.3639, 5.5),
    "calcutta": (22.5726, 88.3639, 5.5),
    "hyderabad": (17.3850, 78.4867, 5.5),
    "pune": (18.5204, 73.8567, 5.5),
    "ahmedabad": (23.0225, 72.5714, 5.5),
    "jaipur": (26.9124, 75.7873, 5.5),
    "lucknow": (26.8467, 80.9462, 5.5),
    "kanpur": (26.4499, 80.3319, 5.5),
    "nagpur": (21.1458, 79.0882, 5.5),
    "indore": (22.7196, 75.8577, 5.5),
    "thane": (19.2183, 72.9781, 5.5),
    "bhopal": (23.2599, 77.4126, 5.5),
    "visakhapatnam": (17.6868, 83.2185, 5.5),
    "patna": (25.5941, 85.1376, 5.5),
    "vadodara": (22.3072, 73.1812, 5.5),
    "ghaziabad": (28.6692, 77.4538, 5.5),
    "ludhiana": (30.9010, 75.8573, 5.5),
    "agra": (27.1767, 78.0081, 5.5),
    "nashik": (19.9975, 73.7898, 5.5),
    "faridabad": (28.4089, 77.3178, 5.5),
    "meerut": (28.9845, 77.7064, 5.5),
    "rajkot": (22.3039, 70.8022, 5.5),
    "varanasi": (25.3176, 82.9739, 5.5),
    "srinagar": (34.0837, 74.7973, 5.5),
    "amritsar": (31.6340, 74.8723, 5.5),
    "belagavi": (15.8497, 74.4977, 5.5),
    "belgaum": (15.8497, 74.4977, 5.5),
    "mysore": (12.2958, 76.6394, 5.5),
    "mysuru": (12.2958, 76.6394, 5.5),
    "mangalore": (12.9141, 74.8560, 5.5),
    "coimbatore": (11.0168, 76.9558, 5.5),
    "kochi": (9.9312, 76.2673, 5.5),
    "cochin": (9.9312, 76.2673, 5.5),
    "thiruvananthapuram": (8.5241, 76.9366, 5.5),
    "trivandrum": (8.5241, 76.9366, 5.5),
    "chandigarh": (30.7333, 76.7794, 5.5),
    "gurgaon": (28.4595, 77.0266, 5.5),
    "gurugram": (28.4595, 77.0266, 5.5),
    "noida": (28.5355, 77.3910, 5.5),
    "surat": (21.1702, 72.8311, 5.5),
    "guwahati": (26.1445, 91.7362, 5.5),
    "bhubaneswar": (20.2961, 85.8245, 5.5),
    "raipur": (21.2514, 81.6296, 5.5),
    "dehradun": (30.3165, 78.0322, 5.5),
    "ranchi": (23.3441, 85.3096, 5.5),
    # A handful of common international cities (standard time offsets)
    "new york": (40.7128, -74.0060, -5.0),
    "london": (51.5072, -0.1276, 0.0),
    "singapore": (1.3521, 103.8198, 8.0),
    "dubai": (25.2048, 55.2708, 4.0),
    "toronto": (43.6532, -79.3832, -5.0),
    "sydney": (-33.8688, 151.2093, 10.0),
    "san francisco": (37.7749, -122.4194, -8.0),
    "los angeles": (34.0522, -118.2437, -8.0),
    "chicago": (41.8781, -87.6298, -6.0),
    # Fallback used when the entered place isn't recognized - defaults to
    # New Delhi / IST, which is the most reasonable default for this app's
    # primary use case, rather than crashing or giving a random result.
    "_default": (28.6139, 77.2090, 5.5),
}

def resolve_birthplace(pob_text):
    """
    Offline city lookup - zero network calls, so it can never be flaky or
    give a different answer between runs due to connectivity. Tries an
    exact match, then the text before the first comma (e.g. "Bangalore,
    India" -> "bangalore"), then a loose substring match, before falling
    back to the default entry. Returns (lat, lon, utc_offset_hours).
    """
    if not pob_text or not pob_text.strip():
        return CITY_INFO["_default"]

    normalized = pob_text.strip().lower()

    if normalized in CITY_INFO:
        return CITY_INFO[normalized]

    first_segment = normalized.split(",")[0].strip()
    if first_segment in CITY_INFO:
        return CITY_INFO[first_segment]

    for key, info in CITY_INFO.items():
        if key == "_default":
            continue
        if key in normalized or normalized in key:
            return info

    return CITY_INFO["_default"]

# --- Astronomical Precision Engine ------------------------
def get_utc_datetime(dob_date, tob_time, pob_text):
    """Converts local birth date/time + place into a precise UTC timestamp, entirely offline."""
    lat, lon, utc_offset_hours = resolve_birthplace(pob_text)
    local_dt = datetime.combine(dob_date, tob_time)
    utc_dt = local_dt - timedelta(hours=utc_offset_hours)
    return utc_dt

def calculate_vedic_astrology(dob_date, tob_time, pob_text):
    """Calculates true Sidereal Moon longitude via Swiss Ephemeris (Lahiri Ayanamsa)."""
    utc_dt = get_utc_datetime(dob_date, tob_time, pob_text)
    decimal_hours_utc = utc_dt.hour + (utc_dt.minute / 60.0) + (utc_dt.second / 3600.0)

    julian_day = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, decimal_hours_utc, swe.GREG_CAL)
    swe.set_sid_mode(swe.SIDM_LAHIRI)

    calc_result, _ = swe.calc_ut(julian_day, swe.MOON, swe.FLG_SIDEREAL)
    moon_sidereal_longitude = calc_result[0]

    rashis = [
        "Mesha (Aries)", "Vrishabha (Taurus)", "Mithuna (Gemini)", "Karka (Cancer)",
        "Simha (Leo)", "Kanya (Virgo)", "Tula (Libra)", "Vrishchika (Scorpio)",
        "Dhanu (Sagittarius)", "Makara (Capricorn)", "Kumbha (Aquarius)", "Meena (Pisces)"
    ]
    rashi_index = int(moon_sidereal_longitude // 30) % 12
    detected_rashi = rashis[rashi_index]

    nakshatras = [
        "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
        "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni",
        "Hasta", "Chitra", "Swati", "Visakha", "Anuradha", "Jyeshtha",
        "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha",
        "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"
    ]
    nakshatra_index = int(moon_sidereal_longitude // (13 + 1/3)) % 27
    detected_nakshatra = nakshatras[nakshatra_index]

    return {"rashi": detected_rashi, "nakshatra": detected_nakshatra}

def calculate_age(dob_date):
    today = date.today()
    age = today.year - dob_date.year
    if (today.month, today.day) < (dob_date.month, dob_date.day):
        age -= 1
    return age

# --- Gemini transport --------------------------------------
# Gemini's OpenAI-compatible endpoint, called with urllib from the standard
# library so the app needs no model SDK at all. Only the transport lives
# here: the prompt, the role list and the parsing of the reply are the same
# as they always were.
GEMINI_CHAT_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
# Both of these are on Google's free tier. The primary is a Flash model
# because this is a plain chat completion: Flash is built for that, it thinks
# less, and thinking tokens count against max_tokens on Gemini 3 and 4.
GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_FALLBACK_MODEL = "gemini-3.6-flash"
# Room for the model's thinking plus a short Markdown reading.
GEMINI_MAX_TOKENS = 2048
# A free-tier reply can take a while when the model thinks before it answers,
# so the read timeout is generous and is set explicitly on every request.
GEMINI_TIMEOUT_SECONDS = 180

def extract_reading(body):
    """Pull the reading text out of a chat completion without assuming its
    shape. Returns (reading, problem): reading is None when the reply carries
    no usable text, and problem then describes what did come back, so the next
    failure names the reason instead of raising KeyError('content')."""
    if not isinstance(body, dict):
        return None, "the reply was a %s, not an object" % type(body).__name__

    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        return None, "no choices in the reply (top-level fields: %s)" % ", ".join(sorted(body.keys()))

    choice = choices[0] if isinstance(choices[0], dict) else {}
    finish = choice.get("finish_reason") or "not given"
    message = choice.get("message")
    message = message if isinstance(message, dict) else {}

    for candidate in (message.get("content"), choice.get("text")):
        if isinstance(candidate, str) and candidate.strip():
            return candidate, None

    fields = sorted(message.keys()) or sorted(choice.keys())
    return None, "finish_reason was %s and the reply had these fields: %s" % (
        finish, ", ".join(fields) if fields else "none")

def request_gemini(api_key, model, system_instruction, user_message):
    """One chat completion for one model. Returns (reading, kind, detail):
    kind is None on success, otherwise "content" (the reply carried no text),
    "timeout", "http", "network" or "other"."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": user_message},
        ],
        "max_tokens": GEMINI_MAX_TOKENS,
        "temperature": 0.0,
        # Less thinking keeps a plain text completion quick. The role list is
        # a pattern to follow, not a puzzle to solve.
        "reasoning_effort": "low",
    }
    request = urllib.request.Request(
        GEMINI_CHAT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
            raw = response.read()
        body = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            parsed = json.loads(e.read().decode("utf-8"))
            detail = " ".join(str((parsed.get("error") or {}).get("message") or "").split())[:200]
        except Exception:
            detail = ""
        if e.code in (400, 401, 403):
            return None, "http", "Gemini rejected the API key (HTTP %d). Check GEMINI_API_KEY in .streamlit/secrets.toml, then try again." % e.code
        if e.code == 429:
            return None, "http", "Gemini's free tier is busy or rate limited right now (HTTP 429). Wait a minute and try again."
        if e.code == 404:
            return None, "http", "Gemini does not offer %s to this key (HTTP 404)." % model
        return None, "http", "Gemini returned HTTP %d%s" % (e.code, (": " + detail) if detail else ".")
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), TimeoutError):
            return None, "timeout", "the read timed out after %d seconds" % GEMINI_TIMEOUT_SECONDS
        return None, "network", "Could not reach Gemini (%s). Check the connection and try again." % getattr(e, "reason", "network error")
    except TimeoutError:
        return None, "timeout", "the read timed out after %d seconds" % GEMINI_TIMEOUT_SECONDS
    except Exception as e:
        return None, "other", "Gemini call failed: %s" % e

    reading, problem = extract_reading(body)
    if reading:
        return reading, None, None
    return None, "content", problem

def ask_once(api_key, model, system_instruction, user_message):
    """One model, with a single retry when the read times out. A slow free
    tier often answers on the second try."""
    reading, kind, detail = request_gemini(api_key, model, system_instruction, user_message)
    if kind == "timeout":
        reading, kind, detail = request_gemini(api_key, model, system_instruction, user_message)
        if kind == "timeout":
            detail = "it took longer than %d seconds to answer, twice" % GEMINI_TIMEOUT_SECONDS
    return reading, kind, detail

def timeout_message(model, detail):
    return "Gemini took too long: %s on %s. The free tier is slow when it is busy, so try again in a minute." % (detail, model)

def ask_gemini(api_key, system_instruction, user_message):
    """Try the primary model, then the fallback once, and only then report.

    A reply with no text is worth the other model. A rejected key or a network
    failure is not, because the second model would fail the same way. A read
    timeout is retried once on the same model first. Returns (reading, error)
    with exactly one of the two set, and the error is always one readable
    line."""
    reading, kind, detail = ask_once(api_key, GEMINI_MODEL, system_instruction, user_message)
    if reading:
        return reading, None
    if kind == "timeout":
        return None, timeout_message(GEMINI_MODEL, detail)
    if kind != "content":
        return None, detail

    first_problem = "%s: %s" % (GEMINI_MODEL, detail)
    reading, kind, detail = ask_once(api_key, GEMINI_FALLBACK_MODEL, system_instruction, user_message)
    if reading:
        return reading, None
    if kind == "timeout":
        return None, timeout_message(GEMINI_FALLBACK_MODEL, detail)
    if kind != "content":
        return None, detail
    return None, "Gemini returned no reading text. %s; %s: %s. Please try again." % (
        first_problem, GEMINI_FALLBACK_MODEL, detail)

# --- Local reading -----------------------------------------
# The app's own reading, for when there is no key or the model cannot answer.
# It is deterministic: the same signs always give the same roles and the same
# sentences. It uses the same four roles the prompt asks for, and the same
# "### Name - Role" shape the model returns, so the role detection, the stats
# behind the orbit map and the detail cards all work exactly as they do for a
# model reply. The UI labels it as a local reading, never as model output.
LOCAL_ROLES = ["The Dominant", "Kula Deepam", "Words Matter Most", "Silent Guardian"]

LOCAL_ROLE_SENTENCES = {
    "The Dominant": "{name} carries {rashi} with {nakshatra}, and in this family that reads as the one who sets the tone: decisions tend to land with them first.",
    "Kula Deepam": "{name} carries {rashi} with {nakshatra}, and in this family that reads as the lamp at the centre: they keep the household warm and steady.",
    "Words Matter Most": "{name} carries {rashi} with {nakshatra}, and in this family that reads as the one whose words settle a room.",
    "Silent Guardian": "{name} carries {rashi} with {nakshatra}, and in this family that reads as the quiet guard: they notice what others miss and hold it.",
}

def sign_score(text):
    """A stable score for a sign name. Summed character codes, not hash(),
    because hash() is salted per process and the reading has to be the same
    every run."""
    return sum(ord(ch) for ch in text)

def build_local_reading(astrology_results):
    """Build the local reading: one role per member, one section each, in the
    Markdown shape the model returns."""
    used = set()
    sections = []
    for entry in astrology_results:
        start = (sign_score(entry["rashi"]) + sign_score(entry["nakshatra"])) % len(LOCAL_ROLES)
        role = LOCAL_ROLES[start]
        for step in range(len(LOCAL_ROLES)):
            candidate = LOCAL_ROLES[(start + step) % len(LOCAL_ROLES)]
            if candidate not in used:
                role = candidate
                break
        used.add(role)
        sentence = LOCAL_ROLE_SENTENCES[role].format(
            name=entry["name"], rashi=entry["rashi"], nakshatra=entry["nakshatra"])
        sections.append("### %s - %s\n%s" % (entry["name"], role, sentence))
    return "\n\n".join(sections)

# --- Visual UI Mappings -----------------------------------
ROLE_STYLES = {
    "Silent Guardian":  {"color": "#a78bfa", "glow": "rgba(167,139,250,0.55)", "glyph": "🛡️", "short": "Guardian"},
    "The Dominant":      {"color": "#f97362", "glow": "rgba(249,115,98,0.55)",  "glyph": "⚡", "short": "Dominant"},
    "Kula Deepam":       {"color": "#f472b6", "glow": "rgba(244,114,182,0.55)", "glyph": "🕯️", "short": "Kula Deepam"},
    "Words Matter Most": {"color": "#38bdf8", "glow": "rgba(56,189,248,0.55)",  "glyph": "🗣️", "short": "Words Matter"},
    "Cosmic Toddler":    {"color": "#34d399", "glow": "rgba(52,211,153,0.55)",  "glyph": "🍼", "short": "Toddler"},
}

def detect_role_for_member(analysis_lower, name, all_names):
    escaped_name = re.escape(name.lower())
    match = re.search(escaped_name, analysis_lower)
    if not match:
        return None

    search_from = match.end()
    end_candidates = [min(len(analysis_lower), search_from + 500)]

    heading_match = re.search(r"\n#{1,6}\s", analysis_lower[search_from:])
    if heading_match:
        end_candidates.append(search_from + heading_match.start())

    for other_name in all_names:
        if other_name.lower() == name.lower():
            continue
        other_match = re.search(re.escape(other_name.lower()), analysis_lower[search_from:])
        if other_match:
            end_candidates.append(search_from + other_match.start())

    window_end = min(end_candidates)
    window = analysis_lower[search_from:window_end]

    if "dominant" in window: return "The Dominant"
    if "kula deepam" in window: return "Kula Deepam"
    if "words matter" in window: return "Words Matter Most"
    if "silent guardian" in window: return "Silent Guardian"
    if re.search(r"\blight\b", window): return "Kula Deepam"

    return None

def get_context_snippet(analysis_original, analysis_lower, name, all_names, max_len=220):
    escaped_name = re.escape(name.lower())
    match = re.search(escaped_name, analysis_lower)
    if not match:
        return None

    search_from = match.end()
    end_candidates = [min(len(analysis_lower), search_from + max_len)]
    heading_match = re.search(r"\n#{1,6}\s", analysis_lower[search_from:])
    if heading_match:
        end_candidates.append(search_from + heading_match.start())
    for other_name in all_names:
        if other_name.lower() == name.lower():
            continue
        other_match = re.search(re.escape(other_name.lower()), analysis_lower[search_from:])
        if other_match:
            end_candidates.append(search_from + other_match.start())
    window_end = min(end_candidates)

    snippet = analysis_original[search_from:window_end]
    snippet = re.sub(r"[#*_`]", "", snippet)
    snippet = re.sub(r"\s+", " ", snippet).strip(" -:\n")
    return snippet[:max_len].strip() if snippet else None

def fit_orbit_label(name, inner_radius, base_font_size=13, min_font_size=7):
    """Keep a member's name inside their orbit node.

    The label is drawn centred in the node's inner circle, so it may be at
    most about one inner diameter wide. Shrink the font to fit first; if the
    name is still too wide at the minimum size, truncate it with an ellipsis.
    The full name stays visible in the detail card.
    """
    # Rough width of a bold sans-serif glyph, as a fraction of the font size.
    char_width_ratio = 0.62
    max_width = inner_radius * 2 * 0.9

    def width_of(text, font_size):
        return len(text) * char_width_ratio * font_size

    font_size = base_font_size
    if width_of(name, font_size) > max_width:
        font_size = max(min_font_size, font_size * (max_width / width_of(name, font_size)))

    label = name
    if width_of(label, font_size) > max_width:
        ellipsis = "\u2026"
        trimmed = name
        while trimmed and width_of(trimmed + ellipsis, font_size) > max_width:
            trimmed = trimmed[:-1]
        label = (trimmed.rstrip() + ellipsis) if trimmed else ""

    return label, font_size

def build_orbit_svg(members_with_stats, selected_name=None):
    n = len(members_with_stats)
    if n == 0: return ""

    width, height = 700, 700
    cx, cy = width / 2, height / 2
    orbit_radius = 240
    selected_lower = selected_name.lower() if selected_name else None

    threads = []
    nodes = []

    for i, m in enumerate(members_with_stats):
        angle = (2 * math.pi * i / n) - (math.pi / 2)
        nx = cx + orbit_radius * math.cos(angle)
        ny = cy + orbit_radius * math.sin(angle)

        style = ROLE_STYLES.get(m["role_key"], ROLE_STYLES["Silent Guardian"])
        node_radius = 28 + (m["secret_level"] / 100) * 22
        thread_width = 1.5 + (m["arg_power"] / 100) * 5.5
        thread_opacity = 0.2 + (m["blackmail_res"] / 100) * 0.6

        is_selected = selected_lower is not None and m["name"].lower() == selected_lower
        has_selection = selected_lower is not None

        if is_selected:
            thread_width += 3
            thread_opacity = min(1.0, thread_opacity + 0.35)
        elif has_selection:
            thread_opacity *= 0.25

        threads.append(f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{style["color"]}" stroke-width="{thread_width:.1f}" stroke-linecap="round" opacity="{thread_opacity:.2f}" />')

        label_text, label_font_size = fit_orbit_label(m["name"], node_radius - 6)
        safe_name_text = html.escape(label_text)
        ring_stroke_width = 4 if is_selected else 2
        node_opacity = 1.0 if (not has_selection or is_selected) else 0.45
        selection_ring = f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{node_radius + 8:.1f}" fill="none" stroke="{style["color"]}" stroke-width="2" opacity="0.9" />' if is_selected else ""
        label_dy = node_radius + 18

        node_group = (
            f'<g class="orbit-node" opacity="{node_opacity}">'
            f'{selection_ring}'
            f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{node_radius:.1f}" fill="{style["color"]}" opacity="0.18" />'
            f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="{node_radius - 6:.1f}" fill="#0f172a" stroke="{style["color"]}" stroke-width="{ring_stroke_width}" />'
            f'<text x="{nx:.1f}" y="{ny - 4:.1f}" text-anchor="middle" font-size="{label_font_size:.1f}" font-weight="700" fill="#e2e8f0">{safe_name_text}</text>'
            f'<text x="{nx:.1f}" y="{ny + 12:.1f}" text-anchor="middle" font-size="16">{style["glyph"]}</text>'
            f'<text x="{nx:.1f}" y="{ny + label_dy:.1f}" text-anchor="middle" font-size="11" fill="{style["color"]}" font-weight="600">{style["short"]}</text>'
            f'</g>'
        )
        nodes.append(node_group)

    threads_str = "".join(threads)
    nodes_str = "".join(nodes)

    svg = (
        f'<div style="width: 100%; display: flex; justify-content: center; background: transparent;">'
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<defs><radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="rgba(167,139,250,0.55)" /><stop offset="100%" stop-color="rgba(167,139,250,0)" />'
        f'</radialGradient></defs>'
        f'<circle cx="{cx}" cy="{cy}" r="{orbit_radius}" fill="none" stroke="rgba(148,163,184,0.25)" stroke-width="1" stroke-dasharray="4 6" />'
        f'{threads_str}'
        f'<circle cx="{cx}" cy="{cy}" r="70" fill="url(#coreGlow)" />'
        f'<circle cx="{cx}" cy="{cy}" r="38" fill="#15102a" stroke="#a78bfa" stroke-width="2" />'
        f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-size="14" font-weight="700" fill="#e2e8f0">Family</text>'
        f'<text x="{cx}" y="{cy + 14}" text-anchor="middle" font-size="14" font-weight="700" fill="#e2e8f0">Core</text>'
        f'{nodes_str}'
        f'</svg></div>'
        f'<p style="text-align:center; color:#94a3b8; font-size:0.8rem; margin-top: 8px;">Thread thickness = argument power &nbsp;·&nbsp; thread glow = blackmail resistance &nbsp;·&nbsp; node size = secret-keeping level</p>'
    )
    return svg

def build_detail_card(member, stats, astro_data, context_snippet):
    # stats is None when there is no AI reading yet: the card then shows only
    # the birth details and Vedic signs, which need no model.
    style = ROLE_STYLES.get(stats["role_key"], ROLE_STYLES["Silent Guardian"]) if stats else ROLE_STYLES["Silent Guardian"]
    role_badge = (
        f'<span style="background: {style["color"]}22; color: {style["color"]}; padding: 3px 10px; border-radius: 20px; font-size: 0.8rem; font-weight: bold;">{stats["role_key"]}</span>'
        if stats else ""
    )
    stats_html = (
        f'<div style="display:flex; gap:16px; flex-wrap:wrap; font-size:0.85rem;">'
        f'<span>🗣️ Argument power: <b style="color:#38bdf8;">{stats["arg_power"]}%</b></span>'
        f'<span>🎭 Blackmail resist: <b style="color:#f472b6;">{stats["blackmail_res"]}%</b></span>'
        f'<span>🤫 Secret keeper: <b style="color:#34d399;">{stats["secret_level"]}%</b></span>'
        f'</div>'
        if stats else ""
    )
    safe_name = html.escape(member["name"])
    safe_pob = html.escape(member["pob"]) if member["pob"] else "Not specified"
    safe_gender = html.escape(member["gender"])
    dob_display = member["dob"].strftime("%d %b %Y")
    tob_display = member["tob"].strftime("%I:%M %p")

    context_html = ""
    if context_snippet:
        safe_context = html.escape(context_snippet)
        context_html = f'<p style="color:#cbd5e1; font-size:0.9rem; font-style:italic; margin-top:14px; border-left: 3px solid {style["color"]}; padding-left:12px;">"{safe_context}"</p>'

    card_html = f"""<div style="background: linear-gradient(145deg, #1e1b4b 0%, #0f172a 100%); border: 2px solid {style['color']}66; border-radius: 16px; padding: 22px; margin-top: 10px; box-shadow: 0 8px 24px rgba(0,0,0,0.4);">
<div style="display:flex; align-items:center; gap:12px; margin-bottom:14px;">
<span style="font-size:2rem;">{style['glyph']}</span>
<div>
<h3 style="margin:0; color:#e2e8f0; font-size:1.5rem;">{safe_name}</h3>
{role_badge}
</div>
</div>
<div style="display:grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size:0.9rem; color:#cbd5e1; margin-bottom: 14px;">
<div>🌙 <b>Rashi:</b> {astro_data['rashi']}</div>
<div>✨ <b>Nakshatra:</b> {astro_data['nakshatra']}</div>
<div>🎂 <b>Born:</b> {dob_display}</div>
<div>🕐 <b>Time:</b> {tob_display}</div>
<div style="grid-column: span 2;">📍 <b>Place:</b> {safe_pob}</div>
</div>
{stats_html}
{context_html}
</div>"""
    return card_html

# 3. Input UI Component Panel
st.subheader("👨‍👩‍👧‍👦 Family Details")
for i, member in enumerate(st.session_state.family_members):
    st.markdown(f"**Member #{i+1}**")
    col1, col2, col3, col4, col5 = st.columns([2, 1.2, 1.8, 1.5, 2.3])
    with col1:
        member["name"] = st.text_input("Name", value=member["name"], key=f"name_{i}", placeholder="Enter name", on_change=clear_stale_analysis)
    with col2:
        member["gender"] = st.selectbox("Gender", ["Male", "Female", "Other"], key=f"gender_{i}", on_change=clear_stale_analysis)
    with col3:
        member["dob"] = st.date_input("Date of Birth", value=member["dob"], key=f"dob_{i}", min_value=date(1940, 1, 1), max_value=date.today(), on_change=clear_stale_analysis)
    with col4:
        member["tob"] = st.time_input("Time of Birth", value=member["tob"], key=f"tob_{i}", on_change=clear_stale_analysis)
    with col5:
        member["pob"] = st.text_input("Place of Birth", value=member["pob"], key=f"pob_{i}", placeholder="City, Country", on_change=clear_stale_analysis)

st.button("➕ Add Another Member", on_click=add_member)
st.divider()

# 4. Core Processing Engine
if st.button("🔮 Reveal Cosmic Dynamics", type="primary"):
    valid_members = [m for m in st.session_state.family_members if m["name"].strip() != ""]

    if len(valid_members) < 2:
        st.warning("Please enter details for at least 2 family members!")
    else:
        # Uses the same key format as build_family_key() (see section 2) so
        # a persisted analysis loaded at startup and one generated fresh
        # here are always compared on equal footing.
        current_key = build_family_key(st.session_state.family_members)

        family_astrology_summary = ""
        astrology_results = []
        for m in valid_members:
            astro = calculate_vedic_astrology(m['dob'], m['tob'], m['pob'])
            astrology_results.append({"name": m["name"], "rashi": astro["rashi"], "nakshatra": astro["nakshatra"]})
            family_astrology_summary += f"- {m['name']} ({m['gender']}): Vedic Rashi is {astro['rashi']}, Nakshatra is {astro['nakshatra']}. Born at {m['tob'].strftime('%H:%M')} in {m['pob']}.\n"

        # The Vedic signs need no token, so they are stored on their own and
        # shown whether or not the model call below happens.
        st.session_state.astrology_results = astrology_results

        if st.session_state.last_analysis_key == current_key and st.session_state.analysis_results:
            st.info("Family details unchanged since last analysis - showing cached result.")
        else:
            reading = None
            source = None
            ai_problem = None

            if gemini_api_key:
                system_instruction = """You are an expert Indian Vedic Astrologer. Analyze the interactions between these Rashis and Nakshatras.
Strictly assign ONE traditional role per member from this list: 'The Dominant', 'The Light / Kula Deepam', 'Whose Words Matter Most', or 'The Silent Guardian'.
Provide brief, uplifting explanations in Markdown."""

                with st.spinner("Calculating Ephemeris Positions & Matrix Dynamics... 🌌"):
                    reading, ai_problem = ask_gemini(gemini_api_key, system_instruction, family_astrology_summary)
                if reading:
                    source = "gemini"

            if reading is None:
                # No key, a rejected key, a timeout, an empty reply or a rate
                # limit: the app still gives a complete reading of its own.
                reading = build_local_reading(astrology_results)
                source = "local"

            st.session_state.analysis_results = reading
            st.session_state.analysis_source = source
            st.session_state.analysis_problem = ai_problem
            st.session_state.last_analysis_key = current_key

# 5. Output Layer & Dashboard Display
if st.session_state.astrology_results:
    st.markdown("### 🌙 Vedic Signs")
    for entry in st.session_state.astrology_results:
        st.markdown(
            f"**{html.escape(entry['name'])}** &nbsp;·&nbsp; Rashi: **{entry['rashi']}** &nbsp;·&nbsp; Nakshatra: **{entry['nakshatra']}**",
            unsafe_allow_html=True,
        )

    st.divider()

    if st.session_state.analysis_source == "local":
        st.markdown("### 📜 Family Cosmic Matrix Analysis (local reading)")
        st.info("This reading was written by the app itself from the Rashi and Nakshatra above. It is not a language model's work. Add a free Gemini API key in .streamlit/secrets.toml (aistudio.google.com/apikey, no card needed) to get the AI version instead.")
        if st.session_state.analysis_problem:
            st.warning("The AI reading was not available: " + st.session_state.analysis_problem)
    else:
        st.markdown("### 📜 Family Cosmic Matrix Analysis")
        st.success("Analysis Complete! ✨")

    st.write(st.session_state.analysis_results)

    current_active_members = [m for m in st.session_state.family_members if m["name"].strip() != ""]
    analysis_lower = st.session_state.analysis_results.lower() if st.session_state.analysis_results else ""
    all_names = [m["name"] for m in current_active_members]

    members_with_stats = []
    for member in current_active_members:
        if not st.session_state.analysis_results:
            # No reading to take a role from: the detail card then shows only
            # the birth details and Vedic signs, which need no model.
            members_with_stats.append({
                "name": member["name"], "role_key": None, "arg_power": None,
                "blackmail_res": None, "secret_level": None, "member": member,
            })
            continue

        name = member["name"]
        role_key = "Silent Guardian"
        arg_power, blackmail_res, secret_level = 65, 85, 95

        detected_role = detect_role_for_member(analysis_lower, name, all_names)
        if detected_role == "The Dominant":
            role_key, arg_power, blackmail_res, secret_level = "The Dominant", 98, 40, 30
        elif detected_role == "Kula Deepam":
            role_key, arg_power, blackmail_res, secret_level = "Kula Deepam", 75, 90, 70
        elif detected_role == "Words Matter Most":
            role_key, arg_power, blackmail_res, secret_level = "Words Matter Most", 95, 60, 80
        elif detected_role == "Silent Guardian":
            role_key, arg_power, blackmail_res, secret_level = "Silent Guardian", 65, 85, 95

        age = calculate_age(member["dob"])
        if age <= 3:
            role_key, arg_power, blackmail_res, secret_level = "Cosmic Toddler", 99, 100, 5
        elif age > 50:
            arg_power += 5
            blackmail_res += 10

        arg_power = min(100, max(0, arg_power))
        blackmail_res = min(100, max(0, blackmail_res))
        secret_level = min(100, max(0, secret_level))

        members_with_stats.append({
            "name": name, "role_key": role_key, "arg_power": arg_power,
            "blackmail_res": blackmail_res, "secret_level": secret_level, "member": member,
        })

    if st.session_state.analysis_results:
        st.divider()
        st.markdown("### 🌌 Cosmic Constellation: Family Orbit Map")
        st.info("Each family member orbits the shared Family Core. Thread thickness shows argument power, thread glow shows blackmail resistance, and node size shows how well they keep secrets.")

        orbit_html = build_orbit_svg(members_with_stats, selected_name=st.session_state.selected_member)
        st.markdown(orbit_html, unsafe_allow_html=True)

    st.markdown("**Select a family member to view their full astrology profile:**")

    # Grid Layout to prevent column squishing
    grid_columns_count = 3
    for chunk_idx in range(0, len(members_with_stats), grid_columns_count):
        chunk = members_with_stats[chunk_idx:chunk_idx + grid_columns_count]
        cols = st.columns(grid_columns_count)
        for i, entry in enumerate(chunk):
            style = ROLE_STYLES.get(entry["role_key"], ROLE_STYLES["Silent Guardian"])
            with cols[i]:
                if st.button(f"{style['glyph']} {entry['name']}", key=f"select_member_{chunk_idx + i}", use_container_width=True):
                    st.session_state.selected_member = entry["name"]
                    st.rerun()

    if st.session_state.selected_member:
        selected_lower = st.session_state.selected_member.lower()
        selected_entry = next((m for m in members_with_stats if m["name"].lower() == selected_lower), None)

        if selected_entry:
            astro_data = calculate_vedic_astrology(selected_entry["member"]["dob"], selected_entry["member"]["tob"], selected_entry["member"]["pob"])
            context_snippet = None
            if st.session_state.analysis_results:
                context_snippet = get_context_snippet(st.session_state.analysis_results, analysis_lower, selected_entry["name"], all_names)

            stats_for_card = selected_entry if st.session_state.analysis_results else None
            st.markdown(build_detail_card(selected_entry["member"], stats_for_card, astro_data, context_snippet), unsafe_allow_html=True)
            if st.button("✕ Clear selection"):
                st.session_state.selected_member = None
                st.rerun()
        else:
            st.session_state.selected_member = None
