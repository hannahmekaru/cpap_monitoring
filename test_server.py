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