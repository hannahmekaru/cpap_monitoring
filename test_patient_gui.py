import patient_gui
import pytest
# Note that .get() from Tkinter will always geta string

def test_open_image_file():
    filename = "sample_data/patient_01.jpg"
    new_size = patient_gui.open_image_file(filename).size
    expected_size = (400, 267)
    assert new_size == expected_size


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
