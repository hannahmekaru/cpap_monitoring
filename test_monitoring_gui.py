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


@pytest.mark.parametrize("status,payload,should_raise", [
    (
        200,
        {"mrn": "A1", "name": "Test", "pressure": 10,
         "breathing_rate": 12.5, "apnea_count": 1,
         "timestamp": "2025-04-18T12:34:56"},
        False
    ),
    (500, None, True),
])
@patch("monitoring_gui.requests.get")
def test_fetch_latest_data(mock_get, status, payload, should_raise):
    """Test fetch_latest_data for valid payload and server error."""
    mock_get.return_value = DummyResponse(status, payload)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.fetch_latest_data(7)
    else:
        assert mg.fetch_latest_data(7) == payload


@pytest.mark.parametrize("status,timestamps,should_raise", [
    (200, ["2025-04-18T12:00:00", "2025-04-18T12:30:00"], False),
    (404, None, True),
])
@patch("monitoring_gui.requests.get")
def test_fetch_history_timestamps(mock_get, status, timestamps, should_raise):
    """Test fetch_history_timestamps for list retrieval and HTTP error."""
    mock_get.return_value = DummyResponse(status, timestamps)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.fetch_history_timestamps(9)
    else:
        assert mg.fetch_history_timestamps(9) == timestamps


@pytest.mark.parametrize("status,should_raise", [
    (200, False),
    (502, True),
])
@patch("monitoring_gui.requests.get")
def test_download_flow_image(mock_get, status, should_raise):
    """
    Test download_flow_image:
    - status 200 with valid PNG content should return Image
    - status >=400 should raise APIError
    """
    content = b""
    if status == 200:
        # build a tiny PNG in memory
        img = Image.new("RGB", (2, 2), "blue")
        buf = BytesIO()
        img.save(buf, format="PNG")
        content = buf.getvalue()
    mock_get.return_value = DummyResponse(status, None, content)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.download_flow_image(3, "latest")
    else:
        out = mg.download_flow_image(3, "latest")
        assert isinstance(out, Image.Image)
        assert out.size == (2, 2)



@pytest.mark.parametrize("status,text,should_raise", [
    (200, "Updated", False),
    (400, "", True),
])
@patch("monitoring_gui.requests.post")
def test_send_pressure_command(mock_post, status, text, should_raise):
    """Test send_pressure_command for OK response and error."""
    mock_post.return_value = DummyResponse(status, None, b"", text)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.send_pressure_command(5, 20)
    else:
        assert mg.send_pressure_command(5, 20) == "Updated"


@pytest.mark.parametrize("orig,max_s,expected", [
    ((400, 200), 100, (100, 50)),
    ((50, 300), 150, (25, 150)),
    ((10, 10),   50,  (50, 50)),
])
def test_resize_for_display(orig, max_s, expected):
    """Test resize_for_display preserves aspect ratio correctly."""
    img = Image.new("RGB", orig, "red")
    out = mg.resize_for_display(img, max_size=max_s)
    assert out.size == expected



@pytest.mark.parametrize("iso,expected", [
    ("2025-04-18T09:15:30", "2025-04-18 09:15:30"),
    ("not-a-date",            "—"),
])
def test_format_timestamp(iso, expected):
    """Test format_timestamp with valid and invalid ISO strings."""
    assert mg.format_timestamp(iso) == expected


@pytest.mark.parametrize("returned,should_exist", [
    ("saved.png", True),
    ("", False),
])
@patch("monitoring_gui.filedialog.asksaveasfilename")
def test_save_photoimage(mock_save, returned, should_exist, tmp_path):
    """
    Test save_photoimage:
    - when asksaveasfilename returns a path, a file should be created
    - when it returns '', no file and no error
    """
    target = tmp_path / returned
    mock_save.return_value = str(target)
    class FakePhoto:
        def write(self, fn, fmt):
            open(fn, "wb").close()
    label = Mock(image=FakePhoto())
    mg.save_photoimage(label)
    assert target.exists() is should_exist