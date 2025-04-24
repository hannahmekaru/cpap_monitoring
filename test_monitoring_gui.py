import os
import pytest
import requests
from io import BytesIO
from PIL import Image
from unittest.mock import patch, Mock
import monitoring_gui as mg


from monitoring_gui import APIError
def test_api_error_message():
    """Test that APIError correctly stores and returns the custom error message."""
    message = "Could not reach server"
    err = APIError(message)
    assert str(err) == message


from monitoring_gui import fetch_rooms, fetch_pressure, fetch_latest_data
@pytest.fixture
def mock_requests(monkeypatch):
    class MockResponse:
        def __init__(self, json_data, status_code=200):
            self._json_data = json_data
            self.status_code = status_code

        def json(self):
            return self._json_data

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.RequestException("Server error")

    def _mock_get(url, *args, **kwargs):
        if url.endswith("/api/rooms"):
            return MockResponse([101, 102, 103])
        elif "/pressure" in url:
            return MockResponse({"pressure": 18})
        elif "/patient/latest" in url:
            return MockResponse({
                "mrn": 123456,
                "name": "Test Patient",
                "pressure": 12,
                "breathing_rate": 15.2,
                "apnea_count": 3,
                "timestamp": "2024-04-23T15:42:00"
            })
        else:
            raise requests.RequestException("Unknown endpoint")

    monkeypatch.setattr(requests, "get", _mock_get)
    return _mock_get


def test_fetch_rooms_success(mock_requests):
    result = fetch_rooms()
    assert result == [101, 102, 103]


def test_fetch_rooms_error(monkeypatch):
    def mock_fail(*args, **kwargs):
        raise requests.RequestException("fail")

    monkeypatch.setattr(requests, "get", mock_fail)

    with pytest.raises(APIError, match="Could not fetch rooms"):
        fetch_rooms()


def test_fetch_pressure_success(mock_requests):
    result = fetch_pressure(101)
    assert result == 18


def test_fetch_latest_data_success(mock_requests):
    result = fetch_latest_data(101)
    assert result["mrn"] == 123456
    assert result["name"] == "Test Patient"
    assert result["pressure"] == 12
    assert result["breathing_rate"] == 15.2
    assert result["apnea_count"] == 3
    assert "timestamp" in result


class FillerResponse:
    """Minimal stand‑in for a requests.Response."""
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
    """Test fetch_rooms for successful list or HTTP error."""
    mock_get.return_value = FillerResponse(status, json_data)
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
    """Test fetch_latest_data for valid JSON or server error."""
    mock_get.return_value = FillerResponse(status, payload)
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
    """Test fetch_history_timestamps returns list or raises on error."""
    mock_get.return_value = FillerResponse(status, timestamps)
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
     - status 200 with valid PNG content, so returns PIL.Image
     - status >=400, so raises APIError
    """
    content = b""
    if status == 200:
        buf = BytesIO()
        Image.new("RGB", (2,2), "green").save(buf, format="PNG")
        content = buf.getvalue()
    mock_get.return_value = FillerResponse(status, None, content)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.download_flow_image(3, "latest")
    else:
        img = mg.download_flow_image(3, "latest")
        assert isinstance(img, Image.Image)
        assert img.size == (2, 2)


@pytest.mark.parametrize("status,text,should_raise", [
    (200, "Updated", False),
    (400, "", True),
])
@patch("monitoring_gui.requests.post")
def test_send_pressure_command(mock_post, status, text, should_raise):
    """Test send_pressure_command returns text or raises on error."""
    mock_post.return_value = FillerResponse(status, None, b"", text)
    if should_raise:
        with pytest.raises(mg.APIError):
            mg.send_pressure_command(5, 20)
    else:
        assert mg.send_pressure_command(5, 20) == "Updated"


@pytest.mark.parametrize("orig_size,max_s,expected", [
    ((400, 200), 100, (100, 50)),
    ((50, 300), 150, (25, 150)),
    ((10, 10),   50, (50, 50)),
])
def test_resize_for_display(orig_size, max_s, expected):
    """Test resize_for_display maintains aspect ratio."""
    img = Image.new("RGB", orig_size, "red")
    out = mg.resize_for_display(img, max_size=max_s)
    assert out.size == expected


@pytest.mark.parametrize("iso,expected", [
    ("2025-04-18T09:15:30", "2025-04-18 09:15:30"),
    ("not-a-date",            "—"),
])
def test_format_timestamp(iso, expected):
    """Test format_timestamp returns formatted string or '—'."""
    assert mg.format_timestamp(iso) == expected


@pytest.mark.parametrize(
    "returned,write_error,expect_file,expect_error",
    [
        ("out.png", False, True, False),
        ("err.png", True, False, True),
        ("", False, False, False),
    ]
)
@patch("monitoring_gui.filedialog.asksaveasfilename")
@patch("monitoring_gui.messagebox.showerror")
def test_save_photoimage(mock_showerror, mock_save, returned, write_error,
                         expect_file, expect_error, tmp_path):
    """
    Test save_photoimage:
     - when asksaveasfilename returns a path and write succeeds -> file created, no error
     - when asksaveasfilename returns a path and write raises -> error dialog
     - when asksaveasfilename returns '' -> no action
    """
    target = tmp_path / returned
    mock_save.return_value = str(target) if returned else ""
    fake_photo = Mock()
    if write_error:
        fake_photo.write.side_effect = IOError("disk full")
    else:
        fake_photo.write.side_effect = lambda fn, fmt: open(fn, "wb").close()

    label = Mock(image=fake_photo)

    import monitoring_gui as mg
    mg.save_photoimage(label)

    if returned:
        assert target.exists() is expect_file
    else:
        fake_photo.write.assert_not_called()

    if expect_error:
        mock_showerror.assert_called_once()
    else:
        mock_showerror.assert_not_called()
