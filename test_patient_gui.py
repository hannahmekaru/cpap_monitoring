import patient_gui
import pytest
import base64
from PIL import Image, ImageOps


def test_open_image_file():
    filename = "sample_data/patient_01.jpg"
    # Image size kept changing so couldn't just compare to set tuple size
    new_size = patient_gui.open_image_file(filename).size
    pillow_image = Image.open(filename)
    pillow_image = ImageOps.exif_transpose(pillow_image)
    width, height = pillow_image.size
    if width >= height:
        scale_factor = 400 / width
    else:
        scale_factor = 400 / height
    expected_size = (round(width*scale_factor), round(height*scale_factor))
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
    with open("sample_data/patient_01.jpg", "rb") as image_file:
        b64_bytes = base64.b64encode(image_file.read())
        b64_string = str(b64_bytes, encoding='utf-8')
    expected = b64_string
    answer = patient_gui.get_base_64_string("sample_data/patient_01.jpg")
    assert answer == expected
    # This is the only way I could test without pasting a massive b64 string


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
