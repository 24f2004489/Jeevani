"""All 22 scheduled languages of India + English.

stt: Sarvam Saaras v3 understands every language below natively.
tts: Sarvam Bulbul v3 speaks 11 natively. For the rest we speak the sentence with the
     closest-script voice after writing it in that script (`tts_via`), and always show
     the text on screen.
"""

LANGUAGES = [
    # code, English name, native name, script, native TTS?, fallback TTS voice, browser locale
    ("en-IN", "English", "English", "Latin", True, None, "en-IN"),
    ("hi-IN", "Hindi", "हिन्दी", "Devanagari", True, None, "hi-IN"),
    ("bn-IN", "Bengali", "বাংলা", "Bengali", True, None, "bn-IN"),
    ("ta-IN", "Tamil", "தமிழ்", "Tamil", True, None, "ta-IN"),
    ("te-IN", "Telugu", "తెలుగు", "Telugu", True, None, "te-IN"),
    ("mr-IN", "Marathi", "मराठी", "Devanagari", True, None, "mr-IN"),
    ("gu-IN", "Gujarati", "ગુજરાતી", "Gujarati", True, None, "gu-IN"),
    ("kn-IN", "Kannada", "ಕನ್ನಡ", "Kannada", True, None, "kn-IN"),
    ("ml-IN", "Malayalam", "മലയാളം", "Malayalam", True, None, "ml-IN"),
    ("od-IN", "Odia", "ଓଡ଼ିଆ", "Odia", True, None, "or-IN"),
    ("pa-IN", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi", True, None, "pa-IN"),
    ("as-IN", "Assamese", "অসমীয়া", "Bengali-Assamese", False, "bn-IN", "as-IN"),
    ("ur-IN", "Urdu", "اردو", "Perso-Arabic", False, "hi-IN", "ur-IN"),
    ("ne-IN", "Nepali", "नेपाली", "Devanagari", False, "hi-IN", "ne-NP"),
    ("kok-IN", "Konkani", "कोंकणी", "Devanagari", False, "mr-IN", "kok-IN"),
    ("mai-IN", "Maithili", "मैथिली", "Devanagari", False, "hi-IN", "mai-IN"),
    ("doi-IN", "Dogri", "डोगरी", "Devanagari", False, "hi-IN", "doi-IN"),
    ("brx-IN", "Bodo", "बड़ो", "Devanagari", False, "hi-IN", "brx-IN"),
    ("sa-IN", "Sanskrit", "संस्कृतम्", "Devanagari", False, "hi-IN", "sa-IN"),
    ("ks-IN", "Kashmiri", "کٲشُر", "Perso-Arabic", False, "hi-IN", "ks-IN"),
    ("sd-IN", "Sindhi", "سنڌي", "Perso-Arabic", False, "hi-IN", "sd-IN"),
    ("mni-IN", "Manipuri", "ꯃꯤꯇꯩꯂꯣꯟ", "Meitei", False, "bn-IN", "mni-IN"),
    ("sat-IN", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "Ol Chiki", False, "hi-IN", "sat-IN"),
]

FIELDS = ("code", "name", "native", "script", "native_tts", "tts_via", "browser")
LANG = {row[0]: dict(zip(FIELDS, row, strict=True)) for row in LANGUAGES}

VIA_SCRIPT = {"hi-IN": "Devanagari", "bn-IN": "Bengali", "mr-IN": "Devanagari"}


def get(code: str) -> dict:
    return LANG.get(code, LANG["en-IN"])
