#!/usr/bin/env python3
"""GQA Web Server - 政府表格檢索系統 Web 介面

用法:
    python app.py
    python app.py --port 8080
    python app.py --device cpu
"""

import argparse
import json
import sys
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config.settings import Settings
from src.api.service import GQAService

app = Flask(__name__, static_folder="public", static_url_path="")

service: GQAService = None
DEFAULT_RAG_TOP_K = 10


# ── 靜態頁面 ──────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("public", "index.html")


# ── API ───────────────────────────────────────────────────

@app.route("/api/query", methods=["POST"])
def api_query():
    """單一查詢

    Request:  {"question": "...", "top_k": 5}
    Response: {"results": [...]}
    """
    data = request.get_json(force=True)
    question = data.get("question", "").strip()
    top_k = data.get("top_k", DEFAULT_RAG_TOP_K)

    if not question:
        return jsonify({"error": "question is required"}), 400

    rag_result = service.answer_question(question, top_k=top_k)
    return jsonify(rag_result)


@app.route("/api/batch", methods=["POST"])
def api_batch():
    """批次查詢

    Request:  {"questions": ["Q1", "Q2"], "top_k": 5}
    Response: {"results": [[...], [...]]}
    """
    data = request.get_json(force=True)
    questions = data.get("questions", [])
    top_k = data.get("top_k", DEFAULT_RAG_TOP_K)

    if not questions:
        return jsonify({"error": "questions is required"}), 400

    results = service.batch_query(questions, top_k=top_k)
    return jsonify({"results": results})


@app.route("/api/status", methods=["GET"])
def api_status():
    """系統狀態"""
    return jsonify({
        "status": "running" if service.is_running else "stopped",
        "dataset": service.cfg.dataset,
    })


# ── 啟動 ──────────────────────────────────────────────────

def main():
    global service

    parser = argparse.ArgumentParser(description="GQA Web Server")
    parser.add_argument("--port", type=int, default=5000, help="伺服器埠號")
    parser.add_argument("--host", default="0.0.0.0", help="綁定位址")
    parser.add_argument("--device", default="cuda", help="運算裝置")
    parser.add_argument("--dataset", default="datagov", help="資料集")
    parser.add_argument("--split", default="all", help="使用的圖 split")
    parser.add_argument("--top-k", type=int, default=DEFAULT_RAG_TOP_K, help="RAG 使用的檢索表格數量")
    args = parser.parse_args()

    cfg = Settings(device=args.device, dataset=args.dataset, rag_retrieve_top_k=args.top_k)
    service = GQAService(cfg)

    print("正在載入模型與圖結構...")
    service.start(split=args.split)
    print(f"GQA Web Server 啟動於 http://localhost:{args.port}")

    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
