import os
import json
import re
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# Optional Gemini SDK setup (uses GEMINI_API_KEY from environment variables)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
client = None
if GEMINI_API_KEY:
    try:
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception:
        client = None


def fallback_analyze(raw_text):
    """
    Lightweight student-built heuristic fallback so the app always works
    even without an external API key or during offline testing.
    """
    sentences = [s.strip() for s in re.split(r'[.!?\n]+', raw_text) if s.strip()]
    vague_terms = {
        "modern": "Does not define specific colors, layout style, or design references.",
        "simple": "Does not clarify exact user flow or feature limits.",
        "clean": "Visual style and UI components are not specified.",
        "fast": "No target page-load speed or performance metric stated.",
        "asap": "No exact calendar deadline or milestone date provided.",
        "soon": "Timeline is open-ended and lacks a fixed delivery date.",
        "user-friendly": "No specific accessibility or UX criteria defined.",
        "basic": "Exact scope of included vs. excluded features is unclear.",
        "good": "Quality expectations are subjective and unmeasurable."
    }

    confirmed = []
    unclear = []
    deliverables = []
    questions = []

    lower_text = raw_text.lower()

    # Detect vague phrases with supporting quotes
    for word, reason in vague_terms.items():
        if re.search(r'\b' + re.escape(word) + r'\b', lower_text):
            quote = next((s for s in sentences if word in s.lower()), raw_text[:120])
            unclear.append({
                "item": f'Vague term: "{word}"',
                "quote": quote,
                "reason": reason
            })

    # Extract concrete stated items from sentences
    for s in sentences:
        s_low = s.lower()
        if re.fullmatch(r"(i|we) need (it|this) (asap|soon|urgently|quickly)", s_low):
            continue
        if any(k in s_low for k in ["build", "create", "make", "need", "want", "website", "app", "portal", "system"]):
            confirmed.append({
                "item": s,
                "quote": s
            })
            deliverables.append(f"Core build: {s}")
        elif any(k in s_low for k in ["include", "feature", "menu", "login", "payment", "contact", "order", "dashboard", "search", "booking"]):
            confirmed.append({

