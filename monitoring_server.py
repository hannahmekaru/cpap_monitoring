from flask import Flask, request, jsonify, Response
from datetime import datetime
from pymongo import MongoClient
import base64

app = Flask(__name__)

