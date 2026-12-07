import json
import os
import re
import logging
from flask import Blueprint, request, Response, jsonify
from groq import Groq
from services.system_prompt import build_system_prompt
from data.products import PRODUCTS

chat_bp = Blueprint("chat", __name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"
MAX_HISTORY_MESSAGES = 10

logger = logging.getLogger("hallucination_watch")
logging.basicConfig(level=logging.INFO)

# Set of real product names, used to verify the model didn't invent products.
VALID_PRODUCT_NAMES = {p.get("name", "").strip().lower() for p in PRODUCTS if p.get("name")}


def extract_bolded_names(text):
    """Extract everything wrapped in **bold** markdown, which is where the
    system prompt instructs the model to put product names."""
    return [m.strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def find_hallucinated_names(text):
    """Return the list of bolded names that don't match a real product
    (case-insensitive exact match). Empty list = response looks grounded."""
    bolded = extract_bolded_names(text)
    return [name for name in bolded if name.lower() not in VALID_PRODUCT_NAMES]


@chat_bp.route("/chat/message", methods=["POST"])
def chat_message():
    data = request.get_json(silent=True) or {}
    message = data.get("message")
    history = data.get("conversation_history", [])

    if not message or not isinstance(message, str):
        return jsonify({"error": "Le champ 'message' est requis (string)."}), 400

    trimmed_history = history[-MAX_HISTORY_MESSAGES:]

    messages = [{"role": "system", "content": build_system_prompt()}]
    messages += [
        {"role": h.get("role"), "content": h.get("content")} for h in trimmed_history
    ]
    messages.append({"role": "user", "content": message})

    def generate():
        full_text_parts = []
        try:
            stream = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                stream=True,
                max_tokens=1024,
                temperature=0.15,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    full_text_parts.append(delta)
                    yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"

            yield f"data: {json.dumps({'done': True})}\n\n"

            # Post-stream verification: doesn't block or alter what the user
            # already saw, but flags/logs any hallucinated product names so
            # they can be reviewed (and used to improve the prompt/catalog).
            full_text = "".join(full_text_parts)
            bad_names = find_hallucinated_names(full_text)
            if bad_names:
                logger.warning(
                    "HALLUCINATION DETECTED | user_message=%r | invented_products=%r | full_response=%r",
                    message, bad_names, full_text,
                )
        except Exception as e:
            import traceback
            traceback.print_exc()  # Affiche l'erreur dans le terminal pour debug

            is_rate_limit = "429" in str(e) or "rate limit" in str(e).lower()
            error_msg = (
                "Le service est temporairement surchargé, réessaie dans quelques secondes."
                if is_rate_limit
                else "Une erreur est survenue, réessaie plus tard."
            )
            yield f"data: {json.dumps({'error': error_msg})}\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )