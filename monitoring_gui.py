import tkinter as tk
from tkinter import ttk, font, messagebox, filedialog
import requests
from PIL import Image, ImageTk
from datetime import datetime
from io import BytesIO
from typing import List, Dict, Any, Optional
import os


SERVER_URL = "http://127.0.0.1:5000"
POLL_INTERVAL_MS = 5_000  # in milliseconds


class APIError(Exception):
    """Raised when an API call fails with an unexpected
    status or connection error."""


def fetch_rooms() -> List[int]:
    """Fetch all room numbers from the server.

    Sends a GET request to the `/api/rooms`
    endpoint to retrieve the current
    set of distinct room numbers that have
    been registered by any patient upload.

    Returns:
        List[int]: A list of room numbers (e.g., `[101, 102, 103]`).

    Raises:
        APIError: If the HTTP request fails
        (network error, timeout) or
            if the response status code is not 2xx.
    """
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch rooms: {e}")


def fetch_pressure(room: int) -> Optional[int]:
    """Fetch the latest commanded CPAP
    pressure for a given room.

    Sends a GET request to `/api/rooms/{room}/pressure`
    to retrieve the most
    recently issued CPAP pressure setpoint
    for the specified room number.

    Args:
        room (int): The room number to query.

    Returns:
        Optional[int]: The pressure in cm
        H₂O, or `None` if no pressure has
            yet been set for that room.

    Raises:
        APIError: If the HTTP request
        fails (network error, timeout) or
            if the response status code is not 2xx.
    """
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms/{room}/pressure")
        r.raise_for_status()
        return r.json().get("pressure")
    except requests.RequestException as e:
        raise APIError(f"Could not fetch pressure for room {room}: {e}")


def fetch_latest_data(room: int) -> Dict[str, Any]:
    """Fetch the latest CPAP measurement and
    patient info for a given room.

    Sends a GET request to `/api/rooms/{room}/patient/latest`
    to obtain the
    most recent CPAP‐calculated data along
    with patient metadata.

    Args:
        room (int): The room number whose
        latest patient data is requested.

    Returns:
        Dict[str, Any]: A mapping with
        keys:
            - `"mrn"` (int): Patient medical
            record number.
            - `"name"` (str): Patient name.
            - `"pressure"` (int): Current
            CPAP pressure in cm H₂O.
            - `"breathing_rate"` (float): Breathing rate (breaths/min).
            - `"apnea_count"` (int): Number of apnea events.
            - `"timestamp"` (str): ISO‐formatted
            timestamp of the measurement.

    Raises:
        APIError: If the HTTP request fails
        (network error, timeout) or
            if the response status code is not 2xx.
    """
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/latest")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch latest data for room {room}: {e}")


def fetch_history_timestamps(room: int) -> List[str]:
    """Fetch all historical CPAP data
    timestamps for a given room.

    Sends a GET request to the server's
    `/api/rooms/<room>/patient/data`
    endpoint to retrieve all available
    timestamps for past CPAP measurements
    for the most recent patient in the given room.

    Args:
        room (int): The room number
        to query for CPAP data timestamps.

    Returns:
        List[str]: A list of ISO-formatted
        timestamp strings corresponding to
        each historical CPAP measurement
        (e.g., ["2024-04-20T13:45:12.234Z", ...]).

    Raises:
        APIError: If the HTTP request fails
        or the server returns an error status code.
    """
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/data")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch history for room {room}: {e}")


def download_flow_image(room: int, timestamp: str) -> Image.Image:
    """Download a CPAP flow image for
    the specified room and timestamp.

    Sends a GET request to
    `/api/rooms/<room>/patient/data/<timestamp>`
    to download a flow-vs-time image associated with a specific CPAP
    measurement timestamp, or the latest if `"latest"` is provided.

    Args:
        room (int): The room
        number to fetch the image from.
        timestamp (str): ISO 8601
        timestamp (e.g., "2024-04-21T12:34:56")
            or the string "latest" to
            get the most recent image.

    Returns:
        Image.Image: A PIL Image object
        representing the flow-vs-time graph.

    Raises:
        APIError: If the HTTP request fails
        or the server returns an invalid image.
    """
    try:
        r = requests.get(
            f"{SERVER_URL}/api/rooms/{room}/patient/data/{timestamp}",
            stream=True
        )
        r.raise_for_status()
        return Image.open(BytesIO(r.content))
    except requests.RequestException as e:
        raise APIError(f"Could not download image for room {room},\
                        ts {timestamp}: {e}")


def send_pressure_command(room: int, pressure: int) -> str:
    """Send a new CPAP pressure command to the server.

    Issues a POST request to `/api/rooms/<room>/pressure`
    with a new pressure
    value. This is typically triggered from the
    monitoring GUI when the technician
    sets a new desired CPAP pressure
    for the patient in the selected room.

    Args:
        room (int): The room number
        where the pressure should be updated.
        pressure (int): The new CPAP pressure
        value to set (between 4 and 25 cm H₂O).

    Returns:
        str: The response body returned
        by the server, usually confirming success.

    Raises:
        APIError: If the HTTP request fails
        or the server returns an error status code.
    """
    try:
        r = requests.post(
            f"{SERVER_URL}/api/rooms/{room}/pressure",
            json={"new_pressure": pressure}
        )
        r.raise_for_status()
        return r.text
    except requests.RequestException as e:
        raise APIError(f"Could not send pressure command: {e}")


def resize_for_display(img: Image.Image, max_size: int = 300) -> Image.Image:
    """Resize a PIL image to fit within
    a square of size max_size × max_size.

    Scales the input image proportionally
    so that neither its width nor height
    exceeds `max_size` pixels. Uses high-quality
    Lanczos resampling for resizing.

    Args:
        img (Image.Image): A PIL image to be resized.
        max_size (int, optional): The maximum
        allowed size (in pixels) for the
            width or height of the resized
            image. Defaults to 300.

    Returns:
        Image.Image: A new resized PIL image object.
    """
    w, h = img.size
    scale = max_size / max(w, h)
    new_size = (int(w * scale), int(h * scale))
    return img.resize(new_size, Image.LANCZOS)


def save_photoimage(label: tk.Label) -> None:
    """Save the image displayed in a
    Tkinter Label to a local PNG file.

    Prompts the user with a file dialog
    to select a save location.
    If the label contains a `.pil_image`
    attribute (the original PIL image),
    that image is saved as a PNG. If the
    attribute is not present or the save
    is cancelled, the function silently
    exits or shows an error.

    Args:
        label (tk.Label): A Tkinter label widget
        containing an image with
            a `pil_image` attribute.

    Raises:
        messagebox.showerror: If the image cannot
        be saved due to an I/O error.
    """
    filename = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[("PNG Image", "*.png")]
    )
    if not filename:
        return
    pil = getattr(label, "pil_image", None)
    if pil is None:
        return
    try:
        pil.save(filename, "PNG")
    except Exception as e:
        messagebox.showerror("Save Error", f"Could not save image: {e}")


def format_timestamp(iso: str) -> str:
    """Convert an ISO 8601 timestamp
    string to a user-friendly format.

    Takes a timestamp string in ISO
    8601 format (e.g., "2024-04-22T14:33:12")
    and returns it in the format
    "YYYY-MM-DD HH:MM:SS". If the input is
    malformed or not a valid datetime
    string, returns a placeholder string.

    Args:
        iso (str): The ISO-formatted
        timestamp string.

    Returns:
        str: A human-readable timestamp
        string (e.g., "2024-04-22 14:33:12"),
        or "—" if conversion fails.
    """
    try:
        dt = datetime.fromisoformat(iso)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "—"


def main_window():
    """This function prompts the GUI
    for the Monitoring Station.

    Launch the Monitoring Station GUI window.

    Initializes the main Tkinter window
    with default fonts, sets up the GUI
    using `MonitoringStationGUI`, and starts
    the Tkinter event loop. This is
    the entry point for the monitoring-side
    graphical user interface that allows
    technicians to view and control CPAP data in real time.
    """
    root = tk.Tk()
    root.title("Sleep Lab Monitoring Station")

    default_font = font.Font(family="Helvetica", size=14)
    root.option_add("*Font", default_font)

    MonitoringStationGUI(root)
    root.mainloop()


# This is associated with the
# Monitoring GUI, so don't need Unit testing
class MonitoringStationGUI:
    """Tkinter-based GUI for monitoring
    CPAP data from sleep lab patients.

    This GUI allows users to:
      - Select a room number associated with a patient
      - View the latest and historical CPAP data
      - Upload new CPAP pressure values to the server
      - Save CPAP flow images locally

    Attributes:
        master (tk.Tk): The root Tkinter
        window.
        font (tkinter.font.Font): Font
        used throughout the GUI.
        current_room (Optional[int]): The
        room currently being monitored.
        _last_timestamp (Optional[str]):
        Timestamp of the most recent CPAP data.
        blank_photo (ImageTk.PhotoImage):
        Placeholder image for blank displays.
    """

    def __init__(self, master: tk.Tk):
        """Initialize the MonitoringStationGUI
        with all GUI components.

    This constructor sets up the main
    interface for the monitoring station,
    including room selection, patient
    information, CPAP data visualization,
    and pressure control. It also
    initializes state variables and schedules
    periodic polling of the server
    for data updates.

    Args:
        master (tk.Tk): The root window
        provided by the caller.

    Attributes:
        current_room (Optional[int]):
        The currently selected room number.
        _last_timestamp (Optional[str]):
        Timestamp of the last known update,
            used to avoid redundant refreshes.
        blank_photo (ImageTk.PhotoImage):
        Placeholder image to display when
            no data is available.
    """
        self.master = master
        master.title("Sleep Lab Monitoring Station")
        self.font = font.Font(size=14)

        self.current_room: Optional[int] = None
        self._last_timestamp: Optional[str] = None

        blank = Image.new("RGB", (1, 1), "white")
        self.blank_photo = ImageTk.PhotoImage(resize_for_display(blank))

        self._build_room_selector()
        self._build_info_frame()
        self._build_image_frame()
        self._build_history_selector()
        self._build_save_buttons()
        self._build_pressure_command()

        tk.Button(
            self.master,
            text="Exit App",
            font=self.font,
            bg="red",
            command=self.master.destroy
        ).grid(column=0, row=6, sticky=tk.W, padx=5, pady=5)

        self.master.after(1_000, self._poll)

    def _build_room_selector(self) -> None:
        """Create and display the dropdown
        menu for selecting patient room numbers.

    This method adds a label and a
    read-only combobox to the GUI. The combobox
    is populated with the list of
    available room numbers retrieved from the
    server. When the selection changes,
    the `_on_room_change` callback is triggered.

    Raises:
        APIError: If the server request to fetch room numbers fails.
    """
        tk.Label(self.master, text="Room:", font=self.font)\
            .grid(column=0, row=0, sticky=tk.E, padx=5, pady=5)
        self.room_var = tk.StringVar()
        self.room_combo = ttk.Combobox(
            self.master, textvariable=self.room_var,
            state="readonly", font=self.font, width=10
        )
        try:
            rooms = fetch_rooms()
        except APIError as e:
            messagebox.showerror("Error", str(e))
            rooms = []
        self.room_combo['values'] = rooms
        self.room_combo.bind("<<ComboboxSelected>>", self._on_room_change)

        self.room_combo.grid(column=1, row=0, sticky=tk.W, padx=5, pady=5)

    def _build_info_frame(self) -> None:
        """Construct and lay out the
        patient information display section.

    This method creates a labeled
    frame containing labels for various
    CPAP-related metrics, such as
    MRN, Name, Pressure, Breathing Rate,
    Apnea Count, and Timestamp.
    These labels are paired with dynamic
    StringVar fields for real-time data updates.

    Side Effects:
        Adds a new row to the GUI
        grid layout and populates it with
        labels and bound variables.
    """
        frame = tk.Frame(self.master)
        frame.grid(column=0, row=1, columnspan=3, sticky=tk.W, padx=10)
        labels = ["MRN:", "Name:", "Pressure:", "Breathing Rate:",
                  "Apnea Count:", "Timestamp:"]
        self.info_vars: Dict[str, tk.StringVar] = {}
        for i, text in enumerate(labels):
            tk.Label(frame, text=text, font=self.font)\
                .grid(column=0, row=i, sticky=tk.E)

            var = tk.StringVar(master=self.master, value="—")
            lbl = tk.Label(frame, textvariable=var, font=self.font)
            lbl.grid(column=1, row=i, sticky=tk.W, padx=5)
            self.info_vars[text] = var

    def _build_image_frame(self) -> None:
        """Create the frame for displaying
        flow images (latest and historical).

    This method adds two image display
    areas side by side: one for the latest
    CPAP flow image and one for a
    selected historical flow image. Placeholder
    images are used until actual data
    is loaded from the server.

    Side Effects:
        Updates the GUI layout with
        a new frame containing image labels
        and section titles.
    """
        frame = tk.Frame(self.master)
        frame.grid(column=0, row=2, columnspan=3, pady=10)

        tk.Label(frame, text="Latest Data", font=self.font)\
            .grid(column=0, row=0, padx=5, pady=(0, 5))
        tk.Label(frame, text="Historical Data View", font=self.font)\
            .grid(column=1, row=0, padx=5, pady=(0, 5))

        self.latest_lbl = tk.Label(frame, image=self.blank_photo)
        self.latest_lbl.image = self.blank_photo
        self.latest_lbl.grid(column=0, row=1, padx=5)

        self.history_lbl = tk.Label(frame, image=self.blank_photo)
        self.history_lbl.image = self.blank_photo
        self.history_lbl.grid(column=1, row=1, padx=5)

    def _build_history_selector(self) -> None:
        """Create and configure the
        dropdown menu for historical CPAP data selection.

    This method builds a labeled
    frame with a read-only combobox that lists
    all available timestamps for
    historical CPAP data associated with the
    currently selected room. When
    a user selects a timestamp, the corresponding
    image is displayed in the GUI.

    Side Effects:
        Adds widgets to the main
        GUI for selecting and loading past CPAP
        measurements.
    """
        self.history_var = tk.StringVar()
        self.history_combo = ttk.Combobox(
            self.master,
            textvariable=self.history_var,
            state="readonly",
            font=self.font,
            width=20
        )
        self.history_combo.bind(
            "<<ComboboxSelected>>",
            lambda _: self._load_history_image()
        )
        self.history_combo.grid(
            column=0, row=3,
            columnspan=2, sticky=tk.W,
            padx=10, pady=5
        )

    def _build_save_buttons(self) -> None:
        """Create buttons that allow
        saving flow images to local files.

    This method adds two buttons
    to the interface: one for saving the latest
    CPAP flow image and another
    for saving a selected historical CPAP flow
    image. Each button opens a
    file dialog to allow the user to choose a
    destination and filename.

    Side Effects:
        Adds GUI buttons to enable
        image export functionality.
    """
        tk.Button(
            self.master,
            text="Save Latest Flow Image",
            font=self.font,
            command=lambda: save_photoimage(self.latest_lbl)
        ).grid(column=2, row=3, sticky=tk.W, padx=2)

        tk.Button(
            self.master,
            text="Save Historical Flow Image",
            font=self.font,
            command=lambda: save_photoimage(self.history_lbl)
        ).grid(column=3, row=3, sticky=tk.W, padx=2)

    def _build_pressure_command(self) -> None:
        """Create the input field and
        controls for uploading a new CPAP pressure value.

    This method provides the user
    interface elements for
    entering and submitting
    a new CPAP pressure value.
    It includes input validation to restrict values
    to integers between 4 and 25
    (inclusive), and a "Send" button that posts
    the command to the server.
    The button is enabled only when valid input is
    detected.

    Side Effects:
        Adds input and control widgets
        to the GUI for CPAP pressure entry.
        Binds validation logic to dynamically
        enable/disable the send button.
    """
        tk.Label(self.master, text="^ Dropdown to select\
                 historical data ^ | New Pressure:", font=self.font)\
            .grid(column=0, row=4, sticky=tk.E, padx=5, pady=5)

        self.new_pressure_var = tk.StringVar()

        vcmd = (self.master.register(self._validate_pressure), "%P")

        entry = tk.Entry(
            self.master,
            textvariable=self.new_pressure_var,
            font=self.font,
            width=5,
            validate="key",
            validatecommand=vcmd
        )
        entry.grid(column=1, row=4, sticky=tk.W, padx=5)

        tk.Label(
            self.master,
            text="^ New Pressure must be an integer\
                between 4 and 25, inclusive",
            font=font.Font(size=10)
        ).grid(column=1, row=5, sticky=tk.W, padx=5)

        self.send_btn = tk.Button(
            self.master, text="Send", font=self.font,
            command=self._on_send_pressure,
            state=tk.DISABLED
        )
        self.send_btn.grid(column=2, row=4, sticky=tk.W, padx=5)

        self.new_pressure_var.trace_add("write",
                                        lambda *args:
                                            self._toggle_send_state())

    def _on_room_change(self, event=None) -> None:
        """Handle room selection change in the GUI.

    When a user selects a new room
    from the dropdown, this function clears
    the GUI of previously displayed
    patient information and images,
    resets the history dropdown, and
    fetches new data for the selected room.

    Args:
        event (Optional[tk.Event]):
        The event object from the combobox,
            passed automatically by Tkinter. Defaults to None.

    Side Effects:
        Updates all patient information
        and image displays in the GUI.
    """
        for var in self.info_vars.values():
            var.set("—")
        self.latest_lbl.config(image=self.blank_photo)
        self.latest_lbl.image = self.blank_photo
        self.history_lbl.config(image=self.blank_photo)
        self.history_lbl.image = self.blank_photo
        self.history_combo['values'] = []
        self.history_var.set("")

        try:
            self.current_room = int(self.room_var.get())
        except ValueError:
            self.current_room = None

        self._last_timestamp = None

        if self.current_room is not None:
            self._poll_once()

    def _poll(self) -> None:
        """Periodically refresh the list
        of rooms and the selected room’s data.

    This function is scheduled to run
    every `POLL_INTERVAL_MS` milliseconds.
    It refreshes the dropdown of available
    rooms, and if a room is selected,
    checks for new patient data for that
    room by calling `_poll_once()`.

    Side Effects:
        May update the GUI room list
        and refresh patient data.
    """
        try:
            rooms = fetch_rooms()
            if list(self.room_combo['values']) != rooms:
                self.room_combo['values'] = rooms
        except APIError:
            pass

        if self.current_room is not None:
            self._poll_once()

        self.master.after(POLL_INTERVAL_MS, self._poll)

    def _poll_once(self) -> None:
        """Check for new CPAP data for the
        selected room and refresh if needed.

    Fetches the latest timestamp for the
    selected room and compares it to
    the previously seen timestamp. If the
    data is new, it triggers `_refresh()`
    to update the GUI.

    Side Effects:
        May update the GUI with newly
        fetched patient and image data.
    """
        try:
            data = fetch_latest_data(self.current_room)
        except APIError:
            return

        ts = data.get("timestamp", "")
        if ts != self._last_timestamp:
            self._last_timestamp = ts
            self._refresh()

    def _refresh(self) -> None:
        """Fetch and update the GUI with
        the latest CPAP data for the selected room.

    This method retrieves the most recent
    CPAP data and patient metadata for
    the currently selected room, then
    updates the GUI labels and images to reflect
    this data. If no valid timestamp is
    found (indicating no CPAP data exists),
    it clears the corresponding fields
    and images in the GUI.

    Side Effects:
        - Updates all patient information
        fields in the GUI.
        - Changes text color of the Apnea
        Count label depending on the value.
        - Replaces the latest and historical
        image frames with new data or blanks.
        - Updates the list of available historical
        timestamps in the dropdown.
    """
        room = self.current_room
        if room is None:
            return

        try:
            data = fetch_latest_data(room)
        except APIError as e:
            messagebox.showerror("Error", str(e))
            return

        self.info_vars["MRN:"].set(str(data.get("mrn", "—") or "—"))
        self.info_vars["Name:"].set(data.get("name", "—") or "—")

        pressure = data.get("pressure")
        self.info_vars["Pressure:"].set(str(pressure)
                                        if pressure is not None else "—")

        ts_iso = data.get("timestamp", "")
        if not ts_iso:
            self.info_vars["Breathing Rate:"].set("—")
            self.info_vars["Apnea Count:"].set("—")
            self.master.nametowidget(f".!frame.!label{9}").config(fg="black")
            self.master.nametowidget(f".!frame.!label{10}").config(fg="black")
            self.info_vars["Timestamp:"].set("—")

            self.latest_lbl.config(image=self.blank_photo)
            self.latest_lbl.image = self.blank_photo
            self.history_lbl.config(image=self.blank_photo)
            self.history_lbl.image = self.blank_photo

            self.history_combo['values'] = []
            self.history_var.set("")
            return

        self.info_vars["Timestamp:"].set(format_timestamp(ts_iso))

        breathing = data.get("breathing_rate")
        self.info_vars["Breathing Rate:"].set(
            str(breathing) if breathing is not None else "—"
        )

        apnea = data.get("apnea_count") or 0
        self.info_vars["Apnea Count:"].set(str(apnea))
        color = "red" if apnea >= 2 else "black"
        self.master.nametowidget(f".!frame.!label{9}").config(fg=color)
        self.master.nametowidget(f".!frame.!label{10}").config(fg=color)

        try:
            img = download_flow_image(room, "latest")
            disp = resize_for_display(img)
            photo = ImageTk.PhotoImage(disp)
            self.latest_lbl.config(image=photo)
            self.latest_lbl.image = photo
            self.latest_lbl.pil_image = disp
        except APIError:
            pass

        try:
            stamps = fetch_history_timestamps(room)
        except APIError:
            stamps = []
        self.history_combo['values'] = stamps

    def _load_history_image(self) -> None:
        """Load and display a historical CPAP
        flow image selected from the dropdown.

    This method fetches the CPAP flow image
    corresponding to the timestamp
    currently selected in the historical data dropdown. If successful, the
    image is resized and displayed in the
    "Historical Data View" frame.

    Side Effects:
        - Updates the historical image
        label (`self.history_lbl`) with a new image.

    Raises:
        messagebox.showerror: If the image
        download fails or returns an error.
    """
        room = self.current_room
        ts = self.history_var.get()
        if room is None or not ts:
            return
        try:
            img = download_flow_image(room, ts)
            disp = resize_for_display(img)
            photo = ImageTk.PhotoImage(disp)
            self.history_lbl.config(image=photo)
            self.history_lbl.image = photo
            self.history_lbl.pil_image = disp
        except APIError as e:
            messagebox.showerror("Error", str(e))

    def _validate_pressure(self, proposed):
        """Validate CPAP pressure
        entry as numeric input.

    This method is triggered on each
    keypress in the pressure input field.
    It allows only valid digits or an
    empty field (for deleting text).
    This is a precondition check; actual
    range validation (4–25) happens elsewhere.

    Args:
        proposed (str): The proposed text after a keypress.

    Returns:
        bool: True if the proposed value is
        either an empty string or all digits.
    """
        return proposed == "" or proposed.isdigit()

    def _toggle_send_state(self):
        """Enable or disable the Send
        button based on the pressure field input.

    This method validates whether the
    entered pressure is an integer between
    4 and 25 (inclusive). If so, it enables
    the Send button; otherwise, the
    button is disabled to prevent invalid
    submissions.

    Side Effects:
        - Modifies the state (`NORMAL` or `DISABLED`)
        of the Send button in the GUI.
    """
        txt = self.new_pressure_var.get()
        if txt.isdigit():
            val = int(txt)
            if 4 <= val <= 25:
                self.send_btn.config(state=tk.NORMAL)
                return
        self.send_btn.config(state=tk.DISABLED)

    def _on_send_pressure(self):
        """Submit a new CPAP pressure
        setting to the server.

    This method:
      - Retrieves the new pressure value
      from the entry field.
      - Validates the input to ensure it
      is an integer between 4 and 25.
      - Sends the new pressure to the server
      for the currently selected room.
      - If successful, updates the pressure
      display and shows a confirmation popup.

    If validation fails or the server request
    is unsuccessful, the method
    displays an error message and takes no
    further action.

    Side Effects:
        - Sends a POST request to the server
        to update CPAP pressure.
        - Displays error or success dialogs.
        - Updates the displayed pressure value in the GUI.
        - Clears the pressure input field.
    """
        room = self.current_room
        if room is None:
            return

        txt = self.new_pressure_var.get().strip()
        if not txt.isdigit():
            messagebox.showerror("Invalid Input",
                                 "Pressure must be an integer.")
            return

        p = int(txt)
        if p < 4 or p > 25:
            messagebox.showerror("Invalid Range",
                                 "Pressure must be between 4 and 25.")
            return

        try:
            send_pressure_command(room, p)
        except APIError as e:
            messagebox.showerror("Server Error", str(e))
            return

        self._last_pressure = p
        self.info_vars["Pressure:"].set(str(p))

        messagebox.showinfo(
            "Pressure Uploaded",
            f"This new pressure value of {p}\
                has been uploaded to the server!\n"
            "It can now be retrieved by\
                the patient-side GUI."
        )

        self.new_pressure_var.set("")


if __name__ == "__main__":
    main_window()
