from flask import Flask, request, jsonify
import os
import requests
import logging
import json

# -------------------------------------------------
# APP SETUP
# -------------------------------------------------
app = Flask(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# -------------------------------------------------
# CONFIG
# -------------------------------------------------
OUTPUT_DIR = "/shared/output"
PAPERLESS_URL = os.getenv("PAPERLESS_URL")
PAPERLESS_TOKEN = os.getenv("PAPERLESS_TOKEN")

os.makedirs(OUTPUT_DIR, exist_ok=True)

if not PAPERLESS_URL or not PAPERLESS_TOKEN:
    raise RuntimeError("PAPERLESS_URL dan PAPERLESS_TOKEN wajib diset")

# -------------------------------------------------
# HEALTH CHECK
# -------------------------------------------------
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "service": "spiff_service_paperless"
    }), 200

# -------------------------------------------------
# SPIFF SERVICE TASK - UPLOAD PDF
# -------------------------------------------------
@app.route("/v1/do/upload_to_paperless", methods=["POST"])
def upload_to_paperless():
    payload = request.get_json(silent=True) or {}
    spiff_data = payload.get("spiff__task_data", {})

    # =================================================
    # FIX 1: spiff__task_data bisa string
    # =================================================
    if isinstance(spiff_data, str):
        try:
            spiff_data = json.loads(spiff_data)
        except Exception:
            return jsonify({
                "status": "error",
                "message": "spiff__task_data bukan JSON valid"
            }), 400

    pdf_path = spiff_data.get("pdf_path")
    title = spiff_data.get("title", "Laporan APD")

    if not pdf_path:
        return jsonify({"error": "pdf_path wajib diisi"}), 400

    if not os.path.isfile(pdf_path):
        return jsonify({"error": f"File tidak ditemukan: {pdf_path}"}), 404

    headers = {
        "Authorization": f"Token {PAPERLESS_TOKEN}"
    }

    data = {
        "title": title
    }

    logging.info("Uploading PDF to Paperless: %s", pdf_path)

    try:
        with open(pdf_path, "rb") as pdf_file:
            files = {
                "document": pdf_file
            }

            response = requests.post(
                PAPERLESS_URL,
                headers=headers,
                files=files,
                data=data,
                timeout=60
            )

        response.raise_for_status()

        # =================================================
        # FIX 2: response Paperless TIDAK selalu dict
        # =================================================
        try:
            result = response.json()
        except Exception:
            result = response.text

        paperless_id = None
        if isinstance(result, dict):
            paperless_id = result.get("id")
        elif isinstance(result, str) and result.isdigit():
            paperless_id = int(result)

        return jsonify({
            "status": "success",
            "paperless_document_id": paperless_id,
            "raw_response": result,
            "pdf_path": pdf_path
        })

    except Exception as e:
        logging.exception("Upload ke Paperless gagal")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500
