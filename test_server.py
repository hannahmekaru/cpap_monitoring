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
    monkeypatch.setattr(server, 'collection', testing_data)
    return test_client, testing_data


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
        # no document, so empty list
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