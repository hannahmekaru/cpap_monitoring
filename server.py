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


@app.route("/", methods=["GET"])
def server_status():
    return "Final project server is running!"

if __name__ == "__main__":
    client, db, collection = connect_to_db()
    result = collection.insert_one({"name": "Hannah", "status": "Connected!"})
    app.run(host="0.0.0.0", port=5000)
