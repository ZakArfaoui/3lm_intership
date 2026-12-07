import json
import os
from flask import Blueprint, request, jsonify
from groq import Groq

ai_bp = Blueprint("ai", __name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"

@ai_bp.route("/ai/generate-description", methods=["POST"])
def generate_description():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    category = data.get("category")
    tags = data.get("tags", [])

    if not name or not category:
        return jsonify({"error": "Les champs 'name' et 'category' sont requis."}), 400

    prompt = f"""Écris une description produit e-commerce courte et vendeuse (2-3 phrases) en français pour :
Nom: {name}
Catégorie: {category}
Tags: {', '.join(tags) if tags else 'aucun'}
Réponds uniquement avec la description, sans préambule."""

    try:
        completion = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.7,
        )
        description = completion.choices[0].message.content.strip()
        return jsonify({"description": description})
    except Exception:
        return jsonify({"error": "Impossible de générer la description."}), 500

@ai_bp.route("/ai/summarize-reviews", methods=["POST"])
def summarize_reviews():
    data = request.get_json(silent=True) or {}
    reviews = data.get("reviews")

    if not reviews or not isinstance(reviews, list):
        return jsonify({"error": "Le champ 'reviews' doit être un tableau non vide."}), 400

    reviews_block = "\n---\n".join(reviews)
    prompt = f"""Résume ces avis clients en deux listes "pros" et "cons" en français.
Réponds UNIQUEMENT avec un JSON valide de la forme {{"pros": ["..."], "cons": ["..."]}}, sans texte autour.
Avis :
{reviews_block}"""

    try:
        completion = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=400,
            temperature=0.3,
        )
        raw = completion.choices[0].message.content.strip()
        try:
            summary = json.loads(raw)
        except json.JSONDecodeError:
            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end != -1:
                summary = json.loads(raw[start:end + 1])
            else:
                summary = {"pros": [], "cons": [], "raw": raw}
        return jsonify({"summary": summary})
    except Exception:
        return jsonify({"error": "Impossible de résumer les avis."}), 500