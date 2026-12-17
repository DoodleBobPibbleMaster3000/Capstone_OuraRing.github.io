from __future__ import annotations

import os
from datetime import date, timedelta

from flask import Flask, jsonify, request, send_from_directory

from Oura import OuraAPIError, OuraClient

app = Flask(__name__, static_folder=".", static_url_path="")


def parse_dates() -> tuple[str, str]:
    today = date.today()
    default_start = today - timedelta(days=7)

    start_date = request.args.get("start_date", default_start.isoformat())
    end_date = request.args.get("end_date", today.isoformat())

    try:
        date.fromisoformat(start_date)
        date.fromisoformat(end_date)
    except ValueError:
        raise ValueError("start_date and end_date must use YYYY-MM-DD format")

    return start_date, end_date


@app.errorhandler(ValueError)
def invalid_request(error: ValueError):
    return jsonify({"error": str(error)}), 400


@app.errorhandler(OuraAPIError)
def oura_api_error(error: OuraAPIError):
    return jsonify({"error": str(error)}), error.status_code


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/<path:filename>.html")
def html_page(filename: str):
    return send_from_directory(app.static_folder, f"{filename}.html")


@app.route("/api/oura/<collection>")
def oura_collection(collection: str):
    if not os.getenv("OURA_ACCESS_TOKEN"):
        return jsonify(
            {"error": "OURA_ACCESS_TOKEN is not configured on the server"}
        ), 503

    start_date, end_date = parse_dates()

    getters = {
        "daily_sleep": lambda client: client.get_daily_sleep(start_date, end_date),
        "daily_activity": lambda client: client.get_daily_activity(start_date, end_date),
        "daily_readiness": lambda client: client.get_daily_readiness(start_date, end_date),
        "daily_spo2": lambda client: client.get_daily_spo2(start_date, end_date),
        "daily_stress": lambda client: client.get_daily_stress(start_date, end_date),
    }

    if collection not in getters:
        return jsonify({"error": f"Unsupported collection: {collection}"}), 404

    with OuraClient() as oura:
        return jsonify(getters[collection](oura))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
