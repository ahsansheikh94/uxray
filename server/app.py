import os
import json
import time
import logging
from typing import Any, Dict

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

from figma_service import extract_file_key, fetch_figma_file, parse_figma_document
from report_generator import generate_ux_report, save_report


load_dotenv()

# Logging setup
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("uxray")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(BASE_DIR, "reports")


def create_app() -> Flask:
    app = Flask("uxray-poc")
    # Enable CORS for web frontend (Next.js dev server)
    allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    allowed_origins = [o.strip() for o in allowed_origins if o.strip()]
    CORS(
        app,
        resources={
            r"/analyze": {"origins": allowed_origins},
            r"/": {"origins": allowed_origins},
            r"/reports/*": {"origins": allowed_origins},
        },
        supports_credentials=False,
    )

    @app.route("/analyze", methods=["POST"])
    def analyze():
        try:
            logger.info("/analyze: received request")
            data: Dict[str, Any] = request.get_json(silent=True) or {}
            figma_url: str = (data.get("figma_url") or "").strip()
            if not figma_url:
                return jsonify({
                    "error": "Missing 'figma_url' in request body"
                }), 400

            try:
                logger.info("/analyze: extracting file key from URL")
                file_key = extract_file_key(figma_url)
                logger.info(f"/analyze: found Figma file key '{file_key}'")
            except ValueError as e:
                return jsonify({"error": str(e)}), 400

            figma_api_key = os.getenv("FIGMA_API_KEY", "").strip()
            if not figma_api_key:
                return jsonify({
                    "error": "FIGMA_API_KEY is not set. Please configure your .env file."
                }), 500

            openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
            if not openai_api_key:
                return jsonify({
                    "error": "OPENAI_API_KEY is not set. Please configure your .env file."
                }), 500

            # Fetch file data from Figma
            logger.info(f"/analyze: fetching Figma file '{file_key}' from API")
            file_json = fetch_figma_file(file_key=file_key, api_key=figma_api_key)
            logger.info("/analyze: Figma file fetched successfully")

            # Parse and prepare a cleaned summary
            logger.info("/analyze: starting document traversal and summarization")
            cleaned_summary = parse_figma_document(file_json)
            logger.info("/analyze: summarization complete")

            # Generate UX report via OpenAI
            logger.info("/analyze: generating UX report via OpenAI")
            report_md = generate_ux_report(
                cleaned_summary=cleaned_summary,
                file_key=file_key,
                openai_api_key=openai_api_key,
            )
            logger.info("/analyze: received UX report from OpenAI")

            # Persist report to disk
            logger.info("/analyze: saving report to disk")
            report_path = save_report(report_md, file_key)
            logger.info(f"/analyze: report saved at {report_path}")

            # Prepare a preview snippet
            # Attempt to extract the Summary section for preview
            preview = report_md
            try:
                if "## Summary" in report_md:
                    after_summary = report_md.split("## Summary", 1)[1]
                    # take up to the next section header or first 500 chars
                    next_header_idx = after_summary.find("\n## ")
                    preview_section = (
                        after_summary[:next_header_idx].strip()
                        if next_header_idx != -1
                        else after_summary.strip()
                    )
                    preview = preview_section[:500]
                else:
                    preview = report_md[:500]
            except Exception:
                preview = report_md[:500]

            response_payload = {
                "file_key": file_key,
                "report_path": report_path,
                "preview": preview
            }
            logger.info("/analyze: completed successfully")
            return jsonify(response_payload), 200

        except Exception as e:
            logger.exception("/analyze: unexpected error")
            return jsonify({"error": f"Unexpected error: {str(e)}"}), 500

    @app.route("/", methods=["GET"])
    def root():
        return jsonify({
            "name": "uxray-poc",
            "status": "ok",
            "endpoints": ["POST /analyze"],
        })

    @app.route("/reports/<path:filename>", methods=["GET"])
    def get_report(filename: str):
        safe_name = os.path.basename(filename)
        logger.info(f"/reports: serving {safe_name}")
        return send_from_directory(REPORTS_DIR, safe_name, mimetype="text/markdown")

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)


