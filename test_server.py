import base64
from datetime import datetime
import pytest
import server
from unittest.mock import patch, MagicMock
from server import app
from datetime import timedelta
from flask import Response
import uuid


@patch("server.MongoClient")
def test_connect_to_db_success(mock_mongo):
    """Test that connect_to_db establishes
    connection and returns expected handles."""
    fake_client = MagicMock()
    fake_db = MagicMock()
    fake_collection = MagicMock()

    fake_client.__getitem__.return_value = fake_db
    fake_db.__getitem__.return_value = fake_collection
    mock_mongo.return_value = fake_client

    client, db, collection = server.connect_to_db()

    assert client is fake_client
    assert db is fake_db
    assert collection is fake_collection

    mock_mongo.assert_called_once()
    fake_client.__getitem__.assert_called_with("FinalProject")
    fake_db.__getitem__.assert_called_with("CPAP_Patients")


@patch("server.collection")
def test_get_most_recent_room_doc_found(mock_collection):
    """Test get_most_recent_room_doc returns the latest document when found."""
    room_number = 101
    expected_doc = {"mrn": 123, "room_number":
                    room_number, "time_patient_upload":
                    "2025-04-24T12:00:00"}

    mock_collection.find_one.return_value = expected_doc

    result = server.get_most_recent_room_doc(room_number)

    assert result == expected_doc
    mock_collection.find_one.assert_called_once_with(
        {"room_number": room_number},
        sort=[("time_patient_upload", server.DESCENDING)]
    )


@patch("server.collection")
def test_get_most_recent_room_doc_not_found(mock_collection):
    """Test get_most_recent_room_doc returns
    None if no document exists for the room."""
    room_number = 999
    mock_collection.find_one.return_value = None

    result = server.get_most_recent_room_doc(room_number)

    assert result is None
    mock_collection.find_one.assert_called_once_with(
        {"room_number": room_number},
        sort=[("time_patient_upload", server.DESCENDING)]
    )


@pytest.fixture
def client(monkeypatch):
    """Create a test client and patch the
    Mongo collection with an in‑memory dummy."""
    server.app.config['TESTING'] = True
    test_client = server.app.test_client()

    class TestingCollection:
        def __init__(self):
            """ This function initiates attributes
            of instances of the class.

            This function creates a temporary
            document for each instance during
            testing so data can be correctly stored.

            This function does not return anything.
            Its only parameter is self.
            """
            self.docs = {}

        def distinct(self, key):
            """ This function returns all unique
            documents in a collection.

            This function is a stand in for
            collection.distinct(field) which
            returns all unique documents in a collection.

            :param key: tuple containing the
            document's mrn and room number
            :return: list containing all unique
            documents in the collection
            """
            return list({doc[key] for doc in self.docs.values() if key in doc})

        def find_one(self, query, projection=None):
            """ This function returns a specific
            document based on a key.

            This function locates and returns
            a specific document using
            the room number within the key.

            :param query: Dictionary that is
            used to locate desired
            document by finding equality.
            :param projection: Value of 1 or 0
            for each document variable
            that determines whether it is
            included or excluded.
            :return: If match: doc - dictionary
            of patient of interest give
            room number. If no match: None
            """
            for doc in self.docs.values():
                if doc.get('room_number') == query.get('room_number'):
                    if projection:
                        return {k: doc.get(k) for k in projection.keys()}
                    return doc
            return None

        def insert_one(self, doc):
            """ This function creates a new
            temporary patient for testing.

            This function will add a new patient
            to the testing database using
            mrn and room number as the key.

            :param doc: Dictionary storing
            information about class instance
            """
            key = (doc['mrn'], doc['room_number'])
            self.docs[key] = dict(doc)

    testing_data = TestingCollection()
    monkeypatch.setattr(server, 'collection', testing_data, raising=False)
    return test_client, testing_data


def test_server_status(client):
    """Verify that the root endpoint returns
    the correct server status message."""
    test_client, _ = client
    response = test_client.get("/")
    assert response.status_code == 200
    assert b"Final project server is running!" in response.data


def test_room_pressure_get_success(client):
    test_client, db = client
    db.insert_one({
        "mrn": 123,
        "room_number": 101,
        "cpap_pressure": 15,
        "time_patient_upload": datetime.now()
    })

    res = test_client.get("/api/rooms/101/pressure")
    assert res.status_code == 200
    assert res.get_json() == {"pressure": 15}


def test_room_pressure_get_none_if_not_found(client):
    test_client, _ = client
    res = test_client.get("/api/rooms/999/pressure")
    assert res.status_code == 200
    assert res.get_json() == {"pressure": None}


def test_room_pressure_post_success(client):
    test_client, db = client
    db.insert_one({
        "mrn": 456,
        "room_number": 202,
        "cpap_pressure": 10,
        "time_patient_upload": datetime.now()
    })

    res = test_client.post("/api/rooms/202/pressure",
                           json={"new_pressure": 20})
    assert res.status_code == 200
    assert res.get_json() == {"status": "pressure updated"}

    updated = db.find_one({"room_number": 202})
    assert updated["cpap_pressure"] == 20


def test_room_pressure_post_invalid_type(client):
    test_client, _ = client
    res = test_client.post("/api/rooms/101/pressure",
                           json={"new_pressure": "hi"})
    assert res.status_code == 400
    assert "must be an integer" in res.get_json()["error"]


@pytest.mark.parametrize("bad_val", [3, 26, -1, 999])
def test_room_pressure_post_out_of_bounds(client, bad_val):
    test_client, _ = client
    res = test_client.post("/api/rooms/101/pressure",
                           json={"new_pressure": bad_val})
    assert res.status_code == 400
    assert "Pressure must be 4–25" in res.get_json()["error"]


def test_room_pressure_post_room_not_found(client):
    test_client, _ = client
    res = test_client.post("/api/rooms/404/pressure",
                           json={"new_pressure": 10})
    assert res.status_code == 404
    assert "Room not found" in res.get_json()["error"]


@pytest.fixture
def client(monkeypatch):
    app.config['TESTING'] = True
    test_client = app.test_client()

    class DummyCollection:
        def update_one(self, query, update):
            """Mock update_one using _id and $set updates."""
            for key, doc in self.docs.items():
                if doc.get("_id") == query.get("_id"):
                    if "$set" in update:
                        doc.update(update["$set"])
                    break

        def __init__(self):
            self.docs = {}

        def distinct(self, key):
            return sorted(set(doc[key] for doc in
                              self.docs.values() if key in doc))

        def find_one(self, query, projection=None, sort=None):
            matches = [doc for doc in self.docs.values()
                       if all(doc.get(k) == v for k, v in query.items())]
            if not matches:
                return None
            latest = sorted(matches, key=lambda x:
                            x.get("time_patient_upload",
                                  datetime.min), reverse=True)[0]
            if projection:
                return {k: latest.get(k) for k in projection}
            return latest

        def insert_one(self, doc):
            """Mock insert_one that assigns a fake _id and stores the doc."""
            doc["_id"] = len(self.docs) + 1
            key = (doc["mrn"], doc["room_number"])
            self.docs[key] = dict(doc)

    dummy = DummyCollection()
    monkeypatch.setattr(server, 'collection', dummy)
    return test_client, dummy


def test_list_rooms(client):
    test_client, db = client
    db.insert_one({"mrn": 1, "room_number": 100})
    db.insert_one({"mrn": 2, "room_number": 101})
    db.insert_one({"mrn": 3, "room_number": 100})
    res = test_client.get("/api/rooms")
    assert res.status_code == 200
    assert res.get_json() == [100, 101]


def test_get_latest_patient_success(client):
    test_client, db = client
    now = datetime.now()
    db.insert_one({
        "mrn": 7,
        "name": "Test Patient",
        "room_number": 777,
        "cpap_pressure": 8,
        "time_patient_upload": now,
        "cpap_data": [{"breathing_rate": 11.0,
                       "apnea_events": 3, "timestamp_received": now}]
    })
    res = test_client.get("/api/rooms/777/patient/latest")
    assert res.status_code == 200
    data = res.get_json()
    assert data["mrn"] == 7
    assert data["name"] == "Test Patient"
    assert data["pressure"] == 8
    assert data["breathing_rate"] == 11.0
    assert data["apnea_count"] == 3
    assert data["timestamp"] == now.isoformat()


def test_get_latest_patient_not_found(client):
    test_client, _ = client
    res = test_client.get("/api/rooms/999/patient/latest")
    assert res.status_code == 404
    assert "error" in res.get_json()


def test_list_history_timestamps(client):
    test_client, db = client
    ts1 = datetime.now() - timedelta(hours=1)
    ts2 = datetime.now()
    db.insert_one({
        "mrn": 9,
        "room_number": 900,
        "time_patient_upload": ts2,
        "cpap_data": [
            {"breathing_rate": 10.0, "apnea_events": 1,
             "timestamp_received": ts1},
            {"breathing_rate": 12.0, "apnea_events": 2,
             "timestamp_received": ts2}
        ]
    })
    res = test_client.get("/api/rooms/900/patient/data")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data) == 2
    assert ts1.isoformat() in data
    assert ts2.isoformat() in data


def test_list_history_timestamps_empty(client):
    test_client, _ = client
    res = test_client.get("/api/rooms/404/patient/data")
    assert res.status_code == 200
    assert res.get_json() == []


def test_get_flow_image_latest_success(client):
    test_client, db = client
    now = datetime.now()
    encoded_img = base64.b64encode(b"fakepngdata").decode()
    db.insert_one({
        "mrn": 123,
        "room_number": 456,
        "time_patient_upload": now,
        "cpap_data": [{"timestamp_received": now,
                       "flow_image": encoded_img}]
    })
    res = test_client.get(f"/api/rooms/456/patient/data/latest")
    assert res.status_code == 200
    assert isinstance(res, Response)
    assert res.mimetype == "image/png"
    assert res.data == base64.b64decode(encoded_img)


def test_get_flow_image_by_timestamp_success(client):
    test_client, db = client
    now = datetime.now()
    encoded_img = base64.b64encode(b"testimagebytes").decode()
    db.insert_one({
        "mrn": 222,
        "room_number": 999,
        "time_patient_upload": now,
        "cpap_data": [{"timestamp_received": now,
                       "flow_image": encoded_img}]
    })
    res = test_client.get(f"/api/rooms/999/patient/data/{now.isoformat()}")
    assert res.status_code == 200
    assert res.mimetype == "image/png"
    assert res.data == base64.b64decode(encoded_img)


def test_get_flow_image_room_not_found(client):
    test_client, _ = client
    res = test_client.get(f"/api/rooms/404/patient/data/latest")
    assert res.status_code == 404
    assert res.get_json()["error"] == "No data"


def test_get_flow_image_timestamp_not_found(client):
    test_client, db = client
    now = datetime.now()
    encoded_img = base64.b64encode(b"something").decode()
    db.insert_one({
        "mrn": 999,
        "room_number": 111,
        "time_patient_upload": now,
        "cpap_data": [{"timestamp_received": now, "flow_image": encoded_img}]
    })
    wrong_ts = (now.replace(microsecond=0) - timedelta(days=1)).isoformat()
    res = test_client.get(f"/api/rooms/111/patient/data/{wrong_ts}")
    assert res.status_code == 404
    assert res.get_json()["error"] == "Image not found"


def test_get_flow_image_invalid_base64(client):
    test_client, db = client
    now = datetime.now()
    db.insert_one({
        "mrn": 888,
        "room_number": 777,
        "time_patient_upload": now,
        "cpap_data": [{"timestamp_received": now,
                       "flow_image": "!!! not base64"}]
    })
    res = test_client.get(f"/api/rooms/777/patient/data/latest")
    assert res.status_code == 500
    assert res.get_json()["error"] == "Invalid image data"


def test_list_rooms_empty_and_nonempty(client):
    test_client, coll = client

    resp = test_client.get('/api/rooms')
    assert resp.status_code == 200
    assert resp.get_json() == []

    coll.docs['a'] = {'room_number': 101}
    coll.docs['b'] = {'room_number': 102}
    coll.docs['c'] = {'room_number': 101}

    resp = test_client.get('/api/rooms')
    assert resp.status_code == 200
    assert sorted(resp.get_json()) == [101, 102]


@pytest.mark.parametrize(
    "docs, room, status, expected",
    [
        ({}, 999, 404, {"error": "Room not found"}),

        ({
            'r1': {
                'room_number': 1,
                'mrn': 'M123',
                'name': 'Alice',
                'cpap_pressure': 10,
                'cpap_data': [
                    {
                        'timestamp_received':
                        datetime(2025, 4, 21, 10, 0, 0),
                        'breathing_rate': 15,
                        'apnea_events': 2
                    }
                ]
            }
        }, 1, 200, {
            "mrn": "M123",
            "name": "Alice",
            "pressure": 10,
            "breathing_rate": 15,
            "apnea_count": 2,
            "timestamp": "2025-04-21T10:00:00"
        }),

        ({
            'r2': {
                'room_number': 2,
                'mrn': 'M456',
                'name': 'Bob',
                'cpap_pressure': 12,
                'cpap_data': {
                    'timestamp_received':
                    datetime(2025, 4, 21, 11, 0, 0),
                    'breathing_rate': 8,
                    'apnea_events': 0
                }
            }
        }, 2, 200, {
            "mrn": "M456",
            "name": "Bob",
            "pressure": 12,
            "breathing_rate": 8,
            "apnea_count": 0,
            "timestamp": "2025-04-21T11:00:00"
        }),
    ]
)
def test_get_latest_patient(docs, room, status, expected, client):
    test_client, coll = client
    coll.docs = docs

    resp = test_client.get(f'/api/rooms/{room}/patient/latest')
    assert resp.status_code == status
    assert resp.get_json() == expected


@pytest.mark.parametrize(
    "docs, room, expected",
    [
        ({}, 3, []),

        ({
            'r3': {
                'room_number': 3,
                'cpap_data': [
                    {'timestamp_received':
                     datetime(2025, 4, 21, 9, 0, 0)},
                    {'timestamp_received':
                     datetime(2025, 4, 21, 9, 5, 0)}
                ]
            }
        }, 3, ['2025-04-21T09:00:00', '2025-04-21T09:05:00'])
    ]
)
def test_list_history_timestamps(docs, room, expected, client):
    test_client, coll = client
    coll.docs = docs

    resp = test_client.get(f'/api/rooms/{room}/patient/data')
    assert resp.status_code == 200
    assert resp.get_json() == expected


@pytest.mark.parametrize(
    "docs, room, ts, status, expected",
    [
        ({}, 4, 'latest', 404, {"error": "No data"}),
        ({'r4': {'room_number': 4, 'cpap_data': []}}, 4,
         'latest', 404, {"error": "No data"}),
        ({
            'r5': {
                'room_number': 5,
                'cpap_data': [
                    {
                        'timestamp_received': datetime(2025, 4, 21, 12, 0, 0)
                    }
                ]
            }
        }, 5, 'latest', 404, {"error": "Image not found"}),
        ({
            'r6': {
                'room_number': 6,
                'cpap_data': [
                    {
                        'flow_image':
                        base64.b64encode(b'PNG_DATA').decode('ascii'),
                        'timestamp_received':
                        datetime(2025, 4, 21, 13, 0, 0)
                    }
                ]
            }
        }, 6, 'latest', 200, b'PNG_DATA'),

        ({
            'r7': {
                'room_number': 7,
                'cpap_data': [
                    {
                        'flow_image': 'not-base64!',
                        'timestamp_received':
                        datetime(2025, 4, 21, 14, 0, 0)
                    }
                ]
            }
        }, 7, 'latest', 500, {"error": "Invalid image data"}),
    ]
)
def test_get_flow_image(docs, room, ts, status, expected, client):
    test_client, coll = client
    coll.docs = docs

    resp = test_client.get(f'/api/rooms/{room}/patient/data/{ts}')
    assert resp.status_code == status
    if status == 200:
        assert resp.data == expected
    else:
        assert resp.get_json() == expected


# testing upload_data()
def test_upload_no_payload(client):
    client_app, _ = client
    resp = client_app.post("/upload")
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "No JSON"}


def test_upload_invalid_mrn_room(client):
    client_app, _ = client
    payload = {"mrn": "", "room_number": "abc"}
    resp = client_app.post("/upload", json=payload)
    assert resp.status_code == 200
    assert "error" in resp.get_json()


def test_upload_insert_minimal_patient(client):
    client_app, store = client
    payload = {"mrn": 1, "room_number": 101}
    resp = client_app.post("/upload", json=payload)
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "inserted"
    assert (1, 101) in store.docs
    doc = store.docs[(1, 101)]
    assert doc["mrn"] == 1
    assert doc["room_number"] == 101


def test_upload_invalid_pressure_on_insert(client):
    client_app, store = client
    payload = {"mrn": 2, "room_number": 202, "cpap_pressure": 100}
    resp = client_app.post("/upload", json=payload)
    assert resp.status_code == 200
    assert "error" in resp.get_json()
    assert (2, 202) not in store.docs


def test_upload_valid_pressure_on_insert(client):
    client_app, store = client
    payload = {"mrn": 3, "room_number": 303, "cpap_pressure": 10}
    resp = client_app.post("/upload", json=payload)
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "inserted"
    doc = store.docs[(3, 303)]
    assert doc["cpap_pressure"] == 10
