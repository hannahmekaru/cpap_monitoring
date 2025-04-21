import base64
from datetime import datetime
import pytest
import server


@pytest.fixture
def client(monkeypatch):
    """Create a test client and patch the Mongo collection with an in‑memory dummy."""
    server.app.config['TESTING'] = True
    test_client = server.app.test_client()

    class TestingCollection:
        def __init__(self):
            self.docs = {}

        def distinct(self, key):
            return list({doc[key] for doc in self.docs.values() if key in doc})

        def find_one(self, query, projection=None):
            for doc in self.docs.values():
                if doc.get('room_number') == query.get('room_number'):
                    if projection:
                        return {k: doc.get(k) for k in projection.keys()}
                    return doc
            return None

    testing_data = TestingCollection()
    monkeypatch.setattr(server, 'collection', testing_data, raising=False)
    return test_client, testing_data


def test_list_rooms_empty_and_nonempty(client):
    test_client, coll = client

    # no rooms, so empty list
    resp = test_client.get('/api/rooms')
    assert resp.status_code == 200
    assert resp.get_json() == []

    # add some rooms (with a duplicate)
    coll.docs['a'] = {'room_number': 101}
    coll.docs['b'] = {'room_number': 102}
    coll.docs['c'] = {'room_number': 101}

    resp = test_client.get('/api/rooms')
    assert resp.status_code == 200
    assert sorted(resp.get_json()) == [101, 102]


@pytest.mark.parametrize(
    "docs, room, status, expected",
    [
        # room not found
        ({}, 999, 404, {"error": "Room not found"}),

        # cpap_data as list
        ({
            'r1': {
                'room_number': 1,
                'mrn': 'M123',
                'name': 'Alice',
                'cpap_pressure': 10,
                'cpap_data': [
                    {
                        'timestamp_received': datetime(2025, 4, 21, 10, 0, 0),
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

        # cpap_data as single dict
        ({
            'r2': {
                'room_number': 2,
                'mrn': 'M456',
                'name': 'Bob',
                'cpap_pressure': 12,
                'cpap_data': {
                    'timestamp_received': datetime(2025, 4, 21, 11, 0, 0),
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
        # no document, so empty history list
        ({}, 3, []),

        # two timestamps present
        ({
            'r3': {
                'room_number': 3,
                'cpap_data': [
                    {'timestamp_received': datetime(2025, 4, 21, 9, 0, 0)},
                    {'timestamp_received': datetime(2025, 4, 21, 9, 5, 0)}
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
        # missing room or no cpap_data, so no data
        ({}, 4, 'latest', 404, {"error": "No data"}),
        ({'r4': {'room_number': 4, 'cpap_data': []}}, 4, 'latest', 404, {"error": "No data"}),

        # entry exists but missing flow_image, so image not found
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

        # valid latest flow_image
        ({
            'r6': {
                'room_number': 6,
                'cpap_data': [
                    {
                        'flow_image': base64.b64encode(b'PNG_DATA').decode('ascii'),
                        'timestamp_received': datetime(2025, 4, 21, 13, 0, 0)
                    }
                ]
            }
        }, 6, 'latest', 200, b'PNG_DATA'),

        # invalid base64 data, so 500
        ({
            'r7': {
                'room_number': 7,
                'cpap_data': [
                    {
                        'flow_image': 'not-base64!',
                        'timestamp_received': datetime(2025, 4, 21, 14, 0, 0)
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
