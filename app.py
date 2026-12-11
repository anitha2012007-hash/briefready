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
                "item": f"Requested feature/section: {s}",
                "quote": s
            })
            deliverables.append(f"Implement: {s}")

    if not confirmed and sentences:
        confirmed.append({"item": sentences[0], "quote": sentences[0]})
        deliverables.append(f"Initial deliverable based on request: {sentences[0]}")

    # Check common missing project decisions
    missing = []
    if not any(w in lower_text for w in ["by ", "deadline", "week", "month", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "202"]):
        missing.append("Exact target deadline and milestone dates")
        questions.append("What is your exact target launch date or milestone schedule?")

    if not any(w in lower_text for w in ["budget", "cost", "price", "rs", "inr", "usd", "$", "₹"]):
        missing.append("Estimated project budget and payment structure")
        questions.append("What is your planned budget range for this project?")

    if not any(w in lower_text for w in ["logo", "image", "photo", "text", "content", "copy", "branding"]):
        missing.append("Responsibility for text content, images, and branding assets")
        questions.append("Will you provide the final text content, logo, and photos, or should we prepare placeholders?")

    if not any(w in lower_text for w in ["page", "pages", "screen", "screens", "mobile", "android", "ios", "web"]):
        missing.append("Exact list of pages/screens and target platforms")
        questions.append("Which specific pages or screens must be included in version 1?")

    if not any(w in lower_text for w in ["host", "domain", "server", "deploy", "login", "admin"]):
        missing.append("Hosting, domain ownership, and admin access requirements")
        questions.append("Do you already have a domain and hosting setup, or do you need deployment support?")

    if unclear:
        questions.insert(0, "Could you share 2–3 reference links or examples for the look and feel you have in mind?")

    if not deliverables:
        deliverables = [
            "Confirmed project scope summary",
            "Core functional prototype / pages",
            "Final testing and deployment handoff"
        ]

    draft_lines = [
        "PROJECT BRIEF (DRAFT - TO BE CONFIRMED WITH CLIENT)",
        "",
        "1. Confirmed Scope:",
    ]
    for c in confirmed:
        draft_lines.append(f"   - {c['item']}")
    draft_lines.append("")
    draft_lines.append("2. Items Requiring Clarification (To Be Confirmed):")
    for u in unclear:
        draft_lines.append(f"   - {u['item']} ({u['reason']})")
    for m in missing:
        draft_lines.append(f"   - [To be confirmed] {m}")

    return {
        "original_request": raw_text,
        "confirmed": confirmed,
        "unclear": unclear,
        "missing": missing,
        "deliverables": deliverables,
        "questions": questions,
        "draft_brief": "\n".join(draft_lines)
    }


def analyze_with_ai(raw_text):
    if not client:
        return fallback_analyze(raw_text)

    prompt = f"""
You are BriefReady, a careful project brief review assistant.
Analyze the following client project request WITHOUT inventing requirements or assuming unstated facts.

Client Request:
\"\"\"{raw_text}\"\"\"

Return ONLY valid JSON with this exact structure:
{{
  "original_request": "exact original request text",
  "confirmed": [
    {{"item": "clearly stated requirement", "quote": "exact supporting phrase from request"}}
  ],
  "unclear": [
    {{"item": "vague phrase or ambiguous requirement", "quote": "exact supporting phrase", "reason": "why it needs clarification"}}
  ],
  "missing": [
    "important project decision not mentioned in the request"
  ],
  "deliverables": [
    "actionable deliverable item based strictly on confirmed scope"
  ],
  "questions": [
    "clear, polite question to ask the client to resolve unclear or missing items"
  ],
  "draft_brief": "A clean, structured draft brief text separating confirmed requirements from items marked [To be confirmed]."
}}
"""
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.DOTALL).strip()
        data = json.loads(text)
        data["original_request"] = raw_text
        return data
    except Exception:
        return fallback_analyze(raw_text)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    body = request.get_json(silent=True) or {}
    raw_text = (body.get("request_text") or "").strip()
    if not raw_text:
        return jsonify({"error": "Please paste a project request first."}), 400
    result = analyze_with_ai(raw_text)
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
