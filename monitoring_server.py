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