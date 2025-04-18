from flask import Flask, request, jsonify
from datetime import datetime, time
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

    identify     = {"mrn": mrn, "room_number": room}
    patient   = collection.find_one(identify)
    new_name  = data.get("name")
    new_pressure = data.get("cpap_pressure")
    new_cpap  = data.get("cpap_data")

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

    # (a) name
    if new_name not in (None, "", patient.get("name", "")):
        updates["name"] = new_name

    # (b) cpap_pressure (overwrite with newest value)
    if (new_pressure is not None
            and new_pressure != patient.get("cpap_pressure")):
        updates["cpap_pressure"] = new_pressure

    # (c) cpap_data (append a new measurement)
    if new_cpap:
        if isinstance(patient.get("cpap_data"), dict):
            collection.update_one(
                identify,
                {"$set": {"cpap_data": [patient["cpap_data"]]}}
            )
        collection.update_one(
            identify,
            {
                "$set" : updates,
                "$push": {"cpap_data": new_cpap}
            }
        )
    elif updates:
        collection.update_one(identify, {"$set": updates})

    return jsonify({"status": "updated"}), 200
    
@app.route("/", methods=["GET"])
def server_status():
    return "Final project server is running!"

if __name__ == "__main__":
    client, db, collection = connect_to_db()
    app.run(host="0.0.0.0", port=5000)
