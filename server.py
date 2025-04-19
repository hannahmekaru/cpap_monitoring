from flask import Flask, request, jsonify
from datetime import datetime
from pymongo import MongoClient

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
    elif request.method == "GET":
        patient = collection.find_one(identify, {"cpap_pressure": 1})
        pressure = patient.get("cpap_pressure") if patient else None
        return jsonify({"pressure": pressure})


@app.route("/", methods=["GET"])
def server_status():
    return "Final project server is running!"


if __name__ == "__main__":
    client, db, collection = connect_to_db()
    app.run(host="0.0.0.0", port=5000)
