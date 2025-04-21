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
