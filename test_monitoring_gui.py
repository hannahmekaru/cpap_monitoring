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


from monitoring_gui import (
    fetch_history_timestamps,
    download_flow_image,
    send_pressure_command,
    SERVER_URL
)


def test_fetch_history_timestamps_success():
    expected_data = ["2024-04-20T13:45:12.234Z", "2024-04-20T14:00:00.000Z"]
    with patch("monitoring_gui.requests.get") as mock_get:
        mock_resp = Mock()
        mock_resp.json.return_value = expected_data
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        result = fetch_history_timestamps(101)
        assert result == expected_data
        mock_get.assert_called_with(f"{SERVER_URL}/api/rooms/101/patient/data")


def test_fetch_history_timestamps_failure():
    with patch("monitoring_gui.requests.get", side_effect=Exception("fail")):
        with pytest.raises(APIError, match="Could not fetch history for room"):
            fetch_history_timestamps(101)


def test_download_flow_image_success():
    sample_image = Image.new("RGB", (100, 100), color="red")
    buffer = BytesIO()
    sample_image.save(buffer, format="PNG")
    buffer.seek(0)

    with patch("monitoring_gui.requests.get") as mock_get:
        mock_resp = Mock()
        mock_resp.content = buffer.getvalue()
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        result_image = download_flow_image(101, "latest")
        assert isinstance(result_image, Image.Image)
        assert result_image.size == (100, 100)


def test_download_flow_image_failure():
    with patch("monitoring_gui.requests.get", side_effect=Exception("network fail")):
        with pytest.raises(APIError, match="Could not download image for room"):
            download_flow_image(101, "latest")


def test_send_pressure_command_success():
    with patch("monitoring_gui.requests.post") as mock_post:
        mock_resp = Mock()
        mock_resp.text = "pressure updated"
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        response = send_pressure_command(101, 18)
        assert response == "pressure updated"
        mock_post.assert_called_with(
            f"{SERVER_URL}/api/rooms/101/pressure",
            json={"new_pressure": 18}
        )


def test_send_pressure_command_failure():
    with patch("monitoring_gui.requests.post", side_effect=Exception("network fail")):
        with pytest.raises(APIError, match="Could not send pressure command"):
            send_pressure_command(101, 18)


import monitoring_gui
@pytest.mark.parametrize("original_size, max_size, expected_size", [
    ((600, 300), 300, (300, 150)),
    ((300, 600), 300, (150, 300)),
    ((400, 400), 300, (300, 300)),
    ((100, 100), 300, (300, 300)),
    ((800, 600), 400, (400, 300)),
])
def test_resize_for_display(original_size, max_size, expected_size):
    img = Image.new("RGB", original_size, color="red")
    resized = monitoring_gui.resize_for_display(img, max_size)
    assert resized.size == expected_size


@pytest.mark.parametrize("input_str, expected", [
    ("2024-04-22T14:33:12", "2024-04-22 14:33:12"),
    ("1999-01-01T00:00:00", "1999-01-01 00:00:00"),
    ("invalid", "—"),
    ("", "—"),
    ("2024-99-99T99:99:99", "—"),
])
def test_format_timestamp(input_str, expected):
    assert monitoring_gui.format_timestamp(input_str) == expected


def test_save_photoimage_no_pil(monkeypatch):
    class DummyLabel:
        pil_image = None

    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", lambda **kwargs: "image.png")
    label = DummyLabel()
    result = monitoring_gui.save_photoimage(label)
    assert result is None


def test_save_photoimage_cancel(monkeypatch):
    label = type("DummyLabel", (), {})()
    setattr(label, "pil_image", Image.new("RGB", (100, 100)))

    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", lambda **kwargs: "")
    result = monitoring_gui.save_photoimage(label)
    assert result is None


import tkinter as tk
from unittest.mock import patch
@patch("monitoring_gui.tk.Tk")
@patch("monitoring_gui.MonitoringStationGUI")
def test_main_window_starts_gui(mock_gui_class, mock_tk):
    """Test that `main_window` initializes the GUI properly."""
    mock_root = mock_tk.return_value
    monitoring_gui.main_window()
    mock_tk.assert_called_once()
    mock_root.option_add.assert_called_with("*Font", mock_gui_class.call_args[0][0].font)
    mock_gui_class.assert_called_once_with(mock_root)
    mock_root.mainloop.assert_called_once()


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
