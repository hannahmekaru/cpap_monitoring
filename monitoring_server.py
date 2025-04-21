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