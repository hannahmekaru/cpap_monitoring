import patient_gui
import pytest
from unittest.mock import patch
import patient_gui


@patch("patient_gui.requests.post")
def test_post_to_server_success(mock_post):
    mock_post.return_value.status_code = 200
    patient_dict = {"mrn": 1, "room_number": 101}
    assert patient_gui.post_to_server(patient_dict) is True


@patch("patient_gui.requests.post")
def test_post_to_server_failure(mock_post):
    mock_post.return_value.status_code = 400
    patient_dict = {"mrn": 1, "room_number": 101}
    assert patient_gui.post_to_server(patient_dict) is False


def test_open_image_file():
    filename = "test_image.jpg"
    # Image size kept changing so couldn't just compare to set tuple size
    new_size = patient_gui.open_image_file(filename).size
    expected_size = (374, 400)
    assert new_size == expected_size


# Note that .get() from Tkinter will always get a string
@pytest.mark.parametrize("in_data, expected", [
    (["14", "25"], True),
    (["", "35"], ("MRN and Room Number fields must both be filled out to" +
                  " upload data to the server.")),
    (["", ""], ("MRN and Room Number fields must both be filled out to" +
                " upload data to the server.")),
    (["bad", "563"], "MRN and Room Number must both be integers."),
    (["28", "bad"], "MRN and Room Number must both be integers.")])
def test_check_mrn_room(in_data, expected):
    answer = patient_gui.check_mrn_room(in_data[0], in_data[1])
    assert answer == expected


@pytest.mark.parametrize("pressure, expected", [
    ("N/A", False), ("47", False), ("15", True),
    ("4", True), ("25.1", False), ("25", True), ("abc", False)])
def test_check_pressure(pressure, expected):
    answer = patient_gui.check_pressure(pressure)
    assert answer == expected


@pytest.mark.parametrize("filename, expected", [
    ("patient3053.txt", "patient3053.jpg"),
    ("hannah_mekaru7115.txt", "hannah_mekaru7115.jpg"),
    ("456patient.txt", "456patient.jpg")])
def test_find_new_filename(filename, expected):
    answer = patient_gui.find_new_filename(filename)
    assert answer == expected


def test_get_base_64_string():
    expected = "/9j/4AAQSkZJRgABAQEA"
    answer = patient_gui.get_base_64_string("test_image.jpg")[0:20]
    assert answer == expected


# Hi Dr. Ward, note, we commented this out since
# this was passing pytest on our terminal but not on github actions
'''
def test_post_to_server():
    # Note: this will only pass when the server is running!
    patient_dict1 = {"name": "Unit Testing", "mrn": 165950603,
                     "room_number": 64257763334}
    answer1 = patient_gui.post_to_server(patient_dict1)
    expected1 = True
    assert answer1 == expected1

    patient_dict2 = {}  # Should fail since no mrn or room number
    answer2 = patient_gui.post_to_server(patient_dict2)
    expected2 = False
    assert answer2 == expected2
'''
