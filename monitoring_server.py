from flask import Flask, request, jsonify, Response
from datetime import datetime
from pymongo import MongoClient
import base64

app = Flask(__name__)


def connect_to_db():
    """Connect to MongoDB Atlas and return (client, database, collection)."""
    url = (
        "mongodb+srv://hannahmekaru:ddTWTeYS6kPZCIbK@"
        "hannah-mekaru.dtesx.mongodb.net/?retryWrites=true&w=majority"
    )
    client = MongoClient(url)
    db = client["FinalProject"]
    coll = db["CPAP_Patients"]
    return client, db, coll


client, db, collection = connect_to_db()


@app.route("/", methods=["GET"])
def server_status():
    return "Final project monitoring server is running!"


@app.route("/api/rooms", methods=["GET"])
def list_rooms():
    """
    Return a JSON list of all distinct room numbers that have
    been uploaded by patient-side clients.
    """
    rooms = collection.distinct("room_number")
    return jsonify(rooms), 200


@app.route("/api/rooms/<int:room>/patient/latest", methods=["GET"])
def get_latest_patient(room: int):
    """
    Return the most recent CPAP data for the patient in the given room.
    Fields: mrn, name, pressure, breathing_rate, apnea_count, timestamp.
    """
    doc = collection.find_one({"room_number": room})
    if not doc:
        return jsonify({"error": "Room not found"}), 404

    # Get last CPAP measurement
    cpap_list = doc.get("cpap_data") or []
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]
    if cpap_list:
        last = cpap_list[-1]
        timestamp = last.get("timestamp_received")
        ts_iso = timestamp.isoformat() if isinstance(timestamp, datetime) else ""
        breathing = last.get("breathing_rate")
        apnea = last.get("apnea_events")  # convert to apnea_count
    else:
        ts_iso = ""
        breathing = None
        apnea = None

    response = {
        "mrn": doc.get("mrn"),
        "name": doc.get("name"),
        "pressure": doc.get("cpap_pressure"),
        "breathing_rate": breathing,
        "apnea_count": apnea,
        "timestamp": ts_iso,
    }
    return jsonify(response), 200


@app.route("/api/rooms/<int:room>/patient/data", methods=["GET"])
def list_history_timestamps(room: int):
    """
    Return a JSON list of ISO‐formatted timestamps for all CPAP data
    records for the current patient in the given room.
    """
    doc = collection.find_one({"room_number": room})
    if not doc:
        return jsonify([]), 200

    cpap_list = doc.get("cpap_data") or []
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    timestamps = []
    for entry in cpap_list:
        ts = entry.get("timestamp_received")
        if isinstance(ts, datetime):
            timestamps.append(ts.isoformat())
    return jsonify(timestamps), 200


@app.route("/api/rooms/<int:room>/patient/data/<timestamp>", methods=["GET"])
def get_flow_image(room: int, timestamp: str):
    """
    Return the PNG flow image for a given room and timestamp.
    If timestamp == "latest", return the most recent image.
    """
    doc = collection.find_one({"room_number": room})
    if not doc or not doc.get("cpap_data"):
        return jsonify({"error": "No data"}), 404

    cpap_list = doc["cpap_data"]
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    # select entry
    if timestamp == "latest":
        entry = cpap_list[-1]
    else:
        entry = next(
            (e for e in cpap_list
             if isinstance(e.get("timestamp_received"), datetime)
             and e["timestamp_received"].isoformat() == timestamp),
            None
        )
    if not entry or not entry.get("flow_image"):
        return jsonify({"error": "Image not found"}), 404

    # flow_image stored as base64 string
    b64 = entry["flow_image"]
    try:
        img_data = base64.b64decode(b64)
    except Exception:
        return jsonify({"error": "Invalid image data"}), 500

    return Response(img_data, mimetype="image/png")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5013)