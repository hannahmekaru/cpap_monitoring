import pytest
import requests
from types import SimpleNamespace
from io import BytesIO
from PIL import Image

import monitoring_gui as mg

class DummyResponse:
    def __init__(self, status_code=200, json_data=None, content=b''):
        self.status_code = status_code
        self._json = json_data if json_data is not None else {}
        self.content = content
        self.text = getattr(self, "text", "")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"Status {self.status_code}")

    def json(self):
        return self._json

