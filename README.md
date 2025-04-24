# final-project-Du-Mekaru

### Author Information
- Kimi Du (kimi.du@duke.edu)
- Hannah Mekaru (hannah.mekaru@duke.edu)

# Program Information
This system comprises three components: 
1. Patient-side GUI allows a user to enter a patient name, MRN, room number, CPAP pressure, analyze CPAP data files for visualization, breathing rate, and apnea count,
 and upload this data to an external database.
 
2. Monitoring-station GUI that lists patient room numbers, displays the latest and historical CPAP metrics and images, allows export of flow plots,
 and issues new pressure commands to the patient-side GUI;
 
3. Cloud server with a RESTful API and persistent database (MongoDB) that timestamps and stores all uploads, 
 serves client requests for room lists, patient info, CPAP data and images, and propagates pressure updates.

# Description of Database Structure
The external patient database hosted via MongoDB is a No SQL database. At minimum, documents have a specified
MRN and Room Number (both integers). The most recently entered patient name and CPAP pressure (integer between
4 and 25 cm-H20) are also stored attributes, if added. The CPAP flow vs time graph (base 64 string), breathing rate (BPM) and
apnea count (int) are all stored in a dictionary called cpap_data. New CPAP data that is uploaded to the server is appended to
existing data. Each set of data is timestamped with the date and time the server received the post
request. Below is an example of a patient named "test3" with three different CPAP datasets.

![Example Patient Document in External Database](test3.jpg)

## How to Run Server Locally
To run the server locally, first clone the repository into your local device. Navigate to the repository,
and ensure your virtual environment has all the requirements listed in requirements.txt. Then, run the Flask
application using flask run --host=0.0.0.0 --port=5000. This will run the program at http://localhost:5000.
Please note that the server is designed such that both GUIs are the only entities making GET and POST requests
rather than an external client program. However, the server does contain validation methods in case one tries to
directly make requests without the GUI.

## Server URL
The host name and port to the remote virtual machine where the server is located is vcm-45705.vm.duke.edu.

## License Information
MIT License

Copyright (c) 2025 Hannah Mekaru & Kimi Du

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## Patient GUI Manual
To run the patient GUI, type 'python patient_gui.py' into the command line. It may take about 15 seconds for the window
to appear. The default GUI page looks like:

![Image of Patient GUI Start Screen](patient_gui.jpg)

Note that to upload any data to the server, the MRN and Room Number must both be entered and integers. A messagebox
with an error will appear if the entered MRN and Room Number are not valid. Adding a name is optional and can be updated with a future upload. Press the 'Select and Display CPAP Data' button to select a CPAP datafile
from your computer file directory to be analyzed. Once you have done so, the image will update to the Flow vs Time graph of
the data. Additionally, the breathing rate and apnea count will be updated. If the apnea count is greater or equal to 2, the 
'Number of Apnea Events' label will be red.

![Patient Data Image](patient_image.jpg)

You may also enter the most recent CPAP pressure. This pressure must be an integer between 4 and 25. A messagebox with
an error will appear if the entered CPAP pressure is invalid. Note that a CPAP pressure must be entered and a CPAP data file
must be selected to upload the breathing rate, flow image, and apnea count to the server. If one of them is missing or invalid,
clicking the 'Send Data to Server' button will only send the MRN, Room Number, and Name (if entered).

Once you send any data to the server, the MRN and Room Number entries will become disabled. Thus, you can update the Name, CPAP Pressure,
and CPAP Data in future uploads, but they will be associated with the same patient MRN and Room Number combination. To
enter in a new MRN and Room Number, hit the 'Reset to New Patient' button in the bottom right hand corner. This will remove
all current data and text entries on screen.

Click 'Exit App' to completely close the GUI.

## Monitoring GUI Manual
To run the monitoring GUI, type 'python monitoring_gui.py' into the command line. It may take about 15 seconds for the window
to appear. The default GUI page looks like:

![Monitoring GUI](monitoring_gui.jpg)

The monitoring station will retrieve new data uploaded by the patient GUI every 5 seconds. If patient data has been uploaded,
the active room numbers will be displayed in the dropdown box near the 'Room' label. Click on one of these active room numbers
to display the patient MRN, Name, and most recent CPAP data (if applicable).

![Monitoring GUI data](monitoring_image.jpg)

In the dropdown box below the image on the left hand side, you will see all the timestamps from all uploaded CPAP datasets
for that patient. Click on one of these timestamps, and the flow vs time data will be displayed on the right hand side
of the GUI. It will look something like the image below:

![Two flow data images](two_images.jpg)

You can click on 'Save Latest Flow Image' to save the image on the left or 'Save Historical Flow Image'
to save the image on the right to your computer. Lastly, you can type in a 'New Pressure' that must be an integer
between 4 and 25, inclusive. The 'Send' button will not become active until your entry is valid. Sending this pressure
will update the pressure entry on the patient GUI. Note that if a user on the patient GUI changes this pressure from
what the monitoring station commands, it will not be changed back until the monitoring station commands a new pressure.


## API Documentation

The server provides a RESTful API that supports the following endpoints:

### `GET /`
- **Description**: Verifies that the server is running.
- **Response**: `"Final project server is running!"`

### `GET /api/rooms`
- **Description**: Returns a list of all room numbers with patient records.
- **Response**: JSON list of integers.

### `GET /api/rooms/<room>/pressure`
- **Description**: Retrieves the latest CPAP pressure set for the specified room.
- **Response**: `{ "pressure": <int or null> }`

### `POST /api/rooms/<room>/pressure`
- **Description**: Sends a new CPAP pressure value for the most recent patient in the specified room.
- **Request Body**: `{ "new_pressure": <int between 4 and 25> }`
- **Responses**:
  - `200`: `{ "status": "pressure updated" }`
  - `400`: Invalid or out-of-bounds pressure
  - `404`: Room not found

### `GET /api/rooms/<room>/patient/latest`
- **Description**: Fetches the most recent patient and CPAP data for a given room.
- **Response**: JSON object with keys: `mrn`, `name`, `pressure`, `breathing_rate`, `apnea_count`, `timestamp`

### `GET /api/rooms/<room>/patient/data`
- **Description**: Returns all historical CPAP data timestamps for the latest patient in the room.
- **Response**: List of ISO-formatted timestamps.

### `GET /api/rooms/<room>/patient/data/<timestamp>`
- **Description**: Returns the flow-vs-time image (PNG) for the specified timestamp, or the latest if `"latest"` is provided.
- **Response**: Image/png stream or error JSON.

### `POST /upload`
- **Description**: Uploads patient data to the database.
- **Request Body**:
  - Required: `mrn`, `room_number`
  - Optional: `name`, `cpap_pressure`, `cpap_data` (with `breathing_rate`, `apnea_events`, `flow_image`)
- **Response**: JSON with `"status": "inserted"` or `"status": "updated"` or `"status": "duplicate_skipped"`


### Link to Demo Video
https://youtu.be/Kd0mwF9wydI

