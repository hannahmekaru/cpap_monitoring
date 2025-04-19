import os
import pytest
import requests
from io import BytesIO
from PIL import Image
from unittest.mock import patch, Mock
import tempfile

import monitoring_gui as mg  # adjust if your module has a different name


class DummyResponse:
    """Minimal stand‑in for requests.Response."""
    def __init__(self, status_code=200, json_data=None, content=b"", text=""):
        self.status_code = status_code
        self._json = json_data
        self.content = content
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


@pytest.mark.parametrize("status,json_data,should_raise", [
    (200, [101, 102, 103], False),
    (403, None, True),
])
@patch("monitoring_gui.requests.get")
def test_fetch_rooms(mock_get, status, json_data, should_raise):
    """Test fetch_rooms for success and HTTP error."""
    mock_get.return_value = DummyResponse(status, json_data)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.fetch_rooms()
    else:
        assert mg.fetch_rooms() == json_data