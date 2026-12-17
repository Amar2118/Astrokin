# AstroKin

A Streamlit app that takes a family's birth details, calculates each member's Vedic Moon sign and birth star, and asks a language model to describe how the family works together.

## What it does

You enter a name, gender, date of birth, time of birth and place of birth for at least two family members. The app then:

1. Converts each birth moment into a UTC timestamp.
2. Calculates the Moon's sidereal longitude and derives the Rashi (Moon sign) and Nakshatra (birth star).
3. Sends the family's signs to a language model, which gives each member one traditional role (The Dominant, Kula Deepam, Whose Words Matter Most, or The Silent Guardian) and writes a short Markdown reading.
4. Draws a "Family Orbit" map in SVG: members sit on a ring around a Family Core, with thread thickness showing argument power, thread glow showing blackmail resistance, and node size showing secret-keeping.
5. Opens a detail card for any member with their Rashi, Nakshatra, birth details, role, and a quoted line from the reading.

## How it works

- **Place of birth to coordinates:** an offline table of about 60 cities (`CITY_INFO`) maps a place name to latitude, longitude and UTC offset. Unrecognised places fall back to New Delhi with IST. There are no geocoding network calls.
- **Astronomy:** the Swiss Ephemeris (`pyswisseph`) gives the Moon's sidereal longitude using the Lahiri ayanamsa. Rashi is the 30 degree division, Nakshatra the 13 degree 20 minute division.
- **Reading:** a POST to Gemini's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`, models `gemini-3.8-flash`, falling back to `gemini-3.6-flash` if the first reply carries no text, both on Google's free tier) with a system prompt that fixes the role list and a user message holding the family's signs, at `temperature=0.0`, `max_tokens=2048` and `reasoning_effort="low"`, since thinking tokens count against that cap on Gemini 3 and 4 and low effort keeps a plain text completion quick. Each attempt gets a 180 second read timeout, and an attempt that times out is retried once. The call uses `urllib` from the standard library, so the app needs no model SDK.
- **Role detection:** the returned Markdown is scanned for each member's name and the text after it; the role phrase found there selects that member's stats.
- **Local reading:** when there is no Gemini key, or the call is rejected, times out, comes back empty or is rate limited, the app writes its own reading instead: one of the same four roles per member and one short paragraph each, derived deterministically from the Rashi and Nakshatra already calculated. It is labelled as a local reading in the page, never as model output, and it feeds the same role detection, stats, orbit map and detail cards.
- **State:** everything lives in Streamlit session state. Pressing the button again reuses the cached reading until a field changes.

## Stack

Python, Streamlit and pyswisseph. The model call uses only the standard library.

## Run it locally

```bash
pip install -r requirements.txt
```

For the AI reading, create `.streamlit/secrets.toml` in the project root with a free Gemini API key:

```toml
GEMINI_API_KEY = "your_key_here"
```

Get the key from Google AI Studio at https://aistudio.google.com/apikey. It is free, needs no card, and this app fits comfortably inside the free tier; Google does rate limit free keys per minute and per day. While a key is set, the sidebar says in one line that pressing the button sends each member's name, birth details and place of birth to Google's Gemini API.

Then start the app:

```bash
streamlit run app.py
```

The key is optional. Without it, submitting the form still gives a complete result: each member's Rashi and Nakshatra, a local reading with roles, the orbit map and the detail cards. That reading is labelled as the app's own, not an AI one. With a working key you get the AI reading instead, and if the AI call fails for any reason the app falls back to the local reading and says why in one line.

## Files

- `app.py` contains the whole application: styling, the city table, the ephemeris calculation, the model call, the SVG map and the detail card.
- `requirements.txt` lists the dependencies.
- `.devcontainer/` sets up a Codespaces environment that installs the requirements and starts the app on port 8501.
- `.gitignore` keeps `.streamlit/secrets.toml` and local scratch files out of git.

## Limitations

- Place of birth only resolves for the cities in the built-in table. Anything else silently uses New Delhi and IST, so the timing, and with it the Moon position, can be off.
- International cities use standard time offsets, so daylight saving is not accounted for.
- Roles and stats come from parsing the model's Markdown with regular expressions. If the model words a role differently, that member falls back to Silent Guardian and its default stats.
- Family details are not saved anywhere. Reloading the page clears them.
