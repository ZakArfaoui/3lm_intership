from pathlib import Path
from dotenv import load_dotenv
import os

# Charger les variables d'environnement
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from flask import Flask, jsonify
from flask_cors import CORS
from routes.chat import chat_bp
from routes.ai import ai_bp

# Vérification de la clé Groq
print("GROQ API KEY LOADED:", os.getenv("GROQ_API_KEY") is not None)

app = Flask(__name__)
CORS(app)

app.register_blueprint(chat_bp)
app.register_blueprint(ai_bp)

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)