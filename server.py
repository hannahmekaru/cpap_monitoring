from flask import Flask, request, jsonify
from datetime import datetime
from pymongo import MongoClient
from flask import Response
import base64

app = Flask(__name__)


def connect_to_db():
    """Connect to MongoDB and return collection."""
    print("Connecting to database...")
    url = ("mongodb+srv://hannahmekaru:ddTWTeYS6kPZCIbK@hannah-mekaru.dtesx."
           "mongodb.net/?retryWrites=true&w=majority&appName=Hannah-Mekaru")
    client = MongoClient(url)
    database = client["FinalProject"]
    collection = database["CPAP_Patients"]
    print("Connection done")
    return client, database, collection


client, db, collection = connect_to_db()


@app.route("/upload", methods=["POST"])
def upload_data():
    data = request.get_json()
    mrn = data["mrn"]
    room = data["room_number"]

    identify = {"mrn": mrn, "room_number": room}
    patient = collection.find_one(identify)
    new_name = data.get("name")
    new_pressure = data.get("cpap_pressure")
    new_cpap = data.get("cpap_data")
    if new_cpap is not None:
        new_cpap = dict(new_cpap)
        new_cpap["timestamp_received"] = datetime.now()

    if patient is None:
        doc = {"mrn": mrn, "room_number": room}
        if new_name:
            doc["name"] = new_name
        if new_pressure is not None:
            doc["cpap_pressure"] = new_pressure
        if new_cpap:
            doc["cpap_data"] = [new_cpap]
        collection.insert_one(doc)
        return jsonify({"status": "inserted"}), 200

    updates = {}

    if new_name not in (None, "", patient.get("name", "")):
        updates["name"] = new_name

    if (new_pressure is not None
            and new_pressure != patient.get("cpap_pressure")):
        updates["cpap_pressure"] = new_pressure

    if new_cpap:
        if isinstance(patient.get("cpap_data"), dict):
            collection.update_one(
                identify,
                {"$set": {"cpap_data": [patient["cpap_data"]]}})
        collection.update_one(
            identify,
            {"$set": updates, "$push": {"cpap_data": new_cpap}})
    elif updates:
        collection.update_one(identify, {"$set": updates})

    return jsonify({"status": "updated"}), 200


@app.route("/api/rooms/<int:room>/pressure", methods=["POST", "GET"])
def room_pressure(room: int):
    """
    POST:  monitoring station sends {"new_pressure": int}
    GET :  patient GUI polls for latest commanded pressure
    """
    identify = {"room_number": room}

    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        try:
            new_p = int(payload["new_pressure"])
        except (KeyError, ValueError):
            return jsonify({"error": "`new_pressure` must be int"}), 400

        if new_p not in range(4, 26):
            return jsonify({"error": "Pressure must be 4‑25 cm H₂O"}), 400

        result = collection.update_one(identify, {"$set": {"cpap_pressure": new_p}})
        if result.matched_count == 0:
            return jsonify({"error": "Room not found"}), 404

        return "Updated", 200

    patient = collection.find_one(identify, {"cpap_pressure": 1})
    pressure = patient.get("cpap_pressure") if patient else None
    return jsonify({"pressure": pressure})


@app.route("/", methods=["GET"])
def server_status():
    return "Final project server is running!"


# DIVIDER - Kimi's routes - associated with monitoring station
@app.route("/api/rooms", methods=["GET"])
def list_rooms():
    """Return a JSON list of all distinct room numbers."""
    rooms = collection.distinct("room_number")
    return jsonify(rooms), 200


@app.route("/api/rooms/<int:room>/patient/latest", methods=["GET"])
def get_latest_patient(room: int):
    """
    Return the most recent CPAP measurement for the patient in `room`.
    Fields: mrn, name, pressure, breathing_rate, apnea_count, timestamp.
    """
    doc = collection.find_one({"room_number": room})
    if not doc:
        return jsonify({"error": "Room not found"}), 404

    cpap_list = doc.get("cpap_data") or []
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    if cpap_list:
        last = cpap_list[-1]
        ts = last.get("timestamp_received") #Kimi change this line since datatime only associated with cpap data
        ts_iso = ts.isoformat() if isinstance(ts, datetime) else ""
        breathing = last.get("breathing_rate")
        apnea    = last.get("apnea_events")
    else:
        ts_iso = ""
        breathing = None
        apnea = None

    return jsonify({
        "mrn":            doc.get("mrn"),
        "name":           doc.get("name"),
        "pressure":       doc.get("cpap_pressure"),
        "breathing_rate": breathing,
        "apnea_count":    apnea,
        "timestamp":      ts_iso,
    }), 200


@app.route("/api/rooms/<int:room>/patient/data", methods=["GET"])
def list_history_timestamps(room: int):
    """
    Return a JSON list of ISO‐formatted timestamps for all CPAP data
    records in `room`.
    """
    doc = collection.find_one({"room_number": room})
    if not doc:
        return jsonify([]), 200

    cpap_list = doc.get("cpap_data") or []
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    timestamps = [
        entry["timestamp_received"].isoformat()
        for entry in cpap_list
        if isinstance(entry.get("timestamp_received"), datetime)
    ]
    return jsonify(timestamps), 200


@app.route("/api/rooms/<int:room>/patient/data/<timestamp>", methods=["GET"])
def get_flow_image(room: int, timestamp: str):
    """
    Return the PNG flow image for a given room and timestamp.
    If timestamp == "latest", returns the most recent entry.
    """
    doc = collection.find_one({"room_number": room})
    if not doc or not doc.get("cpap_data"):
        return jsonify({"error": "No data"}), 404

    cpap_list = doc["cpap_data"]
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    if timestamp == "latest":
        entry = cpap_list[-1]
    else:
        entry = next(
            (e for e in cpap_list
             if e.get("timestamp_received") and
                e["timestamp_received"].isoformat() == timestamp),
            None
        )

    if not entry or not entry.get("flow_image"):
        return jsonify({"error": "Image not found"}), 404

    try:
        img_data = base64.b64decode(entry["flow_image"])
    except Exception:
        return jsonify({"error": "Invalid image data"}), 500

    return Response(img_data, mimetype="image/png")


if __name__ == "__main__":
    client, db, collection = connect_to_db()
    app.run(host="0.0.0.0", port=5000)
