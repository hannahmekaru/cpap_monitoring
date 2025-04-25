from flask import Flask, request, jsonify
from datetime import datetime
from pymongo import MongoClient, DESCENDING
from flask import Response
import base64
import patient_gui

app = Flask(__name__)


def connect_to_db():
    """Establish a connection to the MongoDB Atlas database and return handles.

    This function creates a connection to the MongoDB Atlas cluster using
    a specified connection URI, then accesses the "FinalProject" database
    and the "CPAP_Patients" collection within it.

    Returns:
        tuple: A tuple of (client, database, collection) where:
            - client (MongoClient): The active MongoDB client object.
            - database (Database): The connected
            "FinalProject" database object.
            - collection (Collection): The "CPAP_Patients" collection used to
              store and retrieve patient CPAP data.

    Side Effects:
        - Prints connection status messages to the console.
    """
    print("Connecting to database...")
    url = ("mongodb+srv://hannahmekaru:ddTWTeYS6kPZCIbK@hannah-mekaru.dtesx."
           "mongodb.net/?retryWrites=true&w=majority&appName=Hannah-Mekaru")
    client = MongoClient(url)
    database = client["FinalProject"]
    collection = database["CPAP_Patients"]
    print("Connection done")
    return client, database, collection


client, db, collection = connect_to_db()


def get_most_recent_room_doc(room: int):
    """Retrieve the most recent database document for a given room number.

    This function queries the MongoDB collection for documents associated with
    the specified room number and returns the one with the latest
    `time_patient_upload` timestamp. This ensures that only the most current
    patient entry is used for data display and pressure updates.

    Args:
        room (int): The room number to query (e.g., 101).

    Returns:
        dict or None: The most recent patient document for the specified room,
        or None if no such document exists.
    """
    return collection.find_one(
        {"room_number": room},
        sort=[("time_patient_upload", DESCENDING)]
    )


@app.route("/upload", methods=["POST"])
def upload_data():
    """ This route enables the patient GUI to post patient CPAP data
    to the external database.

    When a user clicks the 'Upload Data to Server Button' with valid data on
    the patient GUI (note validation is done in the patient GUI, not here),
    the patient GUI makes a POST request to this route which adds the data
    to the external MongoDB database. If the patient already exists, then new
    variables are updated (name/CPAP pressure) if available, and new CPAP
    data is appended to existing CPAP data (if available). If there are
    duplicates of the same CPAP data, then this function does not add the
    duplicate CPAP data to the external database.

    :returns json, status code: Specifies if there is an error or if
    data was successfully uploaded to the database.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "No JSON"}), 400

    mrn = data["mrn"]
    room = data["room_number"]
    time_received = datetime.now()

    validate = patient_gui.check_mrn_room(mrn, room)
    if validate is not True:
        return jsonify({"error": "MRN and Room Number must both exist and be"
                        " integers."})

    ident = {"mrn": mrn, "room_number": room}
    patient = collection.find_one(ident)

    new_name = data.get("name")
    new_pressure = data.get("cpap_pressure")
    new_cpap = data.get("cpap_data")

    if new_cpap is not None:
        new_cpap = dict(new_cpap)
        new_cpap["timestamp_received"] = datetime.now()

    if patient is None:
        doc = {"mrn": mrn, "room_number":
               room, "time_patient_upload": time_received}
        if new_name:
            doc["name"] = new_name
        if new_pressure is not None:
            if patient_gui.check_pressure(new_pressure) is not True:
                return jsonify({"error": "CPAP Pressure must be an integer" +
                               " between 4 and 25, inclusive"})
            doc["cpap_pressure"] = new_pressure
        if new_cpap:
            doc["cpap_data"] = [new_cpap]
        collection.insert_one(doc)
        return jsonify({"status": "inserted"}), 200

    updates = {}
    if new_name not in (None, "", patient.get("name", "")):
        updates["name"] = new_name

    if (
        new_pressure is not None
        and new_pressure != patient.get("cpap_pressure")
        and patient_gui.check_pressure(new_pressure) is True
    ):
        updates["cpap_pressure"] = new_pressure

    should_push = False
    if new_cpap:
        if isinstance(patient.get("cpap_data"), dict):
            collection.update_one(
                ident, {"$set": {"cpap_data": [patient["cpap_data"]]}}
            )
            patient = collection.find_one(ident, {"cpap_data": 1})

        existing_rates = {
            e.get("breathing_rate")
            for e in patient.get("cpap_data", [])
            if isinstance(e, dict)
        }
        if new_cpap.get("breathing_rate") not in existing_rates:
            should_push = True

    if should_push:
        collection.update_one(
            ident,
            {"$set": updates, "$push": {"cpap_data": new_cpap}},
        )
        return jsonify(
            {"status": "updated", "cpap_data": "appended"}
        ), 200

    if updates:
        collection.update_one(ident, {"$set": updates})
        return jsonify({"status": "updated"}), 200

    return jsonify({"status": "duplicate_skipped"}), 200


@app.route("/", methods=["GET"])
def server_status():
    """ This function tells a user if the server is running.

    When a user starts up the program,
    this function will indicate
    whether the server is actually running.


    :returns str: Tells the user if the final project server is running

    """
    return "Final project server is running!"


# DIVIDER - associated with monitoring station
@app.route("/api/rooms/<int:room>/pressure", methods=["POST", "GET"])
def room_pressure(room: int):
    """Handle getting and setting the CPAP pressure for a specific room.

    GET: Retrieve the most recent CPAP pressure for the room.
    POST: Update the CPAP pressure for the latest patient in the room.

    Args:
        room (int): Room number for which
        the pressure is being requested or updated.

    Returns:
        Response: JSON object containing
        either the pressure value (GET),
        a success message (POST), or an error
        message with the appropriate HTTP status code.

    Status Codes:
        200 – Success.
        400 – Invalid input for pressure (not an integer or out of bounds).
        404 – Room not found when trying to update pressure.
    """
    identify = {"room_number": room}
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        try:
            new_p = int(payload["new_pressure"])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "`new_pressure` must be an integer"}), 400

        if not 4 <= new_p <= 25:
            return jsonify({"error": "Pressure must be 4–25 cm H₂O"}), 400

        doc = collection.find_one(
            identify,
            sort=[("time_patient_upload", DESCENDING)]
        )
        if not doc:
            return jsonify({"error": "Room not found"}), 404

        collection.update_one(
            {"_id": doc["_id"]},
            {"$set": {"cpap_pressure": new_p}}
        )
        return jsonify({"status": "pressure updated"}), 200

    else:
        doc = collection.find_one(
            identify,
            sort=[("time_patient_upload", DESCENDING)]
        )
        if not doc:
            return jsonify({"pressure": None}), 200

        return jsonify({"pressure": doc.get("cpap_pressure")}), 200


@app.route("/api/rooms", methods=["GET"])
def list_rooms():
    """Return a list of all distinct
    room numbers with patient records.

    This route is used to populate the room
    dropdown menu in the monitoring GUI.

    Returns:
        Response: JSON array of room numbers, sorted in ascending order.
    """
    rooms = sorted(collection.distinct("room_number"))
    return jsonify(rooms), 200


@app.route("/api/rooms/<int:room>/patient/latest", methods=["GET"])
def get_latest_patient(room: int):
    """Retrieve the most recent CPAP data
    and patient info for a given room.

    This route returns the latest breathing
    rate, apnea event count, timestamp,
    and other relevant patient metadata for
    the most recently uploaded record
    in the specified room.

    Args:
        room (int): Room number for which to
        fetch the latest patient data.

    Returns:
        Response: JSON object containing the
        latest patient info, or an error message.

    Status Codes:
        200 – Success with patient data.
        404 – Room not found.
    """
    doc = get_most_recent_room_doc(room)
    if not doc:
        return jsonify({"error": "Room not found"}), 404

    cpap_list = doc.get("cpap_data") or []
    if not isinstance(cpap_list, list):
        cpap_list = [cpap_list]

    if cpap_list:
        last = cpap_list[-1]
        ts = last.get("timestamp_received")
        ts_iso = ts.isoformat() if isinstance(ts, datetime) else ""
        breathing = last.get("breathing_rate")
        apnea = last.get("apnea_events")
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
    """Return a list of timestamps for all CPAP
    data uploaded by the latest patient in a room.

    Args:
        room (int): Room number for which
        to fetch historical timestamps.

    Returns:
        Response: JSON array of ISO-formatted
        timestamp strings.

    Status Codes:
        200 – Always returned, empty array
        if no patient exists in room.
    """
    doc = get_most_recent_room_doc(room)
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
    """Return the flow-vs-time image for a
    specific timestamp (or latest) in a given room.

    Args:
        room (int): Room number to look up.
        timestamp (str): ISO timestamp string
        or "latest" for the most recent data.

    Returns:
        Response: PNG image of the flow-vs-time
        data for the requested record,
        or an error message with appropriate
        HTTP status code.

    Status Codes:
        200 – Image successfully returned.
        404 – No data or image not found.
        500 – Invalid image data (e.g., base64 decode failed).
    """
    doc = get_most_recent_room_doc(room)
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
