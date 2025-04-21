import tkinter as tk
from tkinter import ttk, font, messagebox, filedialog
import requests
from PIL import Image, ImageTk
from datetime import datetime
from io import BytesIO
from typing import List, Dict, Any, Optional
import os


SERVER_URL = "http://127.0.0.1:5000"
POLL_INTERVAL_MS = 30_000  # milliseconds


class APIError(Exception):
    """Raised when an API call fails with an unexpected
    status or connection error."""


def fetch_rooms() -> List[int]:
    """Fetch all room numbers from the server."""
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch rooms: {e}")


def fetch_latest_data(room: int) -> Dict[str, Any]:
    """Fetch the latest CPAP data for a given room."""
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/latest")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch latest data for room {room}: {e}")


def fetch_history_timestamps(room: int) -> List[str]:
    """Fetch all historical CPAP data timestamps for a given room."""
    try:
        r = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/data")
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise APIError(f"Could not fetch history for room {room}: {e}")


def download_flow_image(room: int, timestamp: str) -> Image.Image:
    """Download a CPAP flow image ("latest" or a specific timestamp)."""
    try:
        r = requests.get(
            f"{SERVER_URL}/api/rooms/{room}/patient/data/{timestamp}",
            stream=True
        )
        r.raise_for_status()
        return Image.open(BytesIO(r.content))
    except requests.RequestException as e:
        raise APIError(f"Could not download image for room {room}, ts {timestamp}: {e}")


def send_pressure_command(room: int, pressure: int) -> str:
    """Send a new CPAP pressure command to the server."""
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
    """Resize a PIL Image to fit within max_size×max_size using LANCZOS."""
    w, h = img.size
    scale = max_size / max(w, h)
    new_size = (int(w * scale), int(h * scale))
    return img.resize(new_size, Image.LANCZOS)


def save_photoimage(label: tk.Label) -> None:
    """
    Open a save dialog and write out a PhotoImage from a Label widget.

    Args:
        label (tk.Label): The Label holding the image to save.
    """
    filename = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[("PNG Image", "*.png")]
    )

    if not filename:
        return

    photo = getattr(label, "image", None)
    if photo is None:
        return

    try:

        photo.write(filename, "png")
    except Exception as e:
        messagebox.showerror("Save Error", f"Could not save image: {e}")


def format_timestamp(iso: str) -> str:
    """Convert ISO timestamp to 'YYYY-MM-DD HH:MM:SS' or return '—'."""
    try:
        dt = datetime.fromisoformat(iso)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "—"


class MonitoringStationGUI:
    """Tkinter GUI for the Sleep Lab Monitoring Station."""

    def __init__(self, master: tk.Tk):
        self.master = master
        master.title("Sleep Lab Monitoring Station")
        self.font = font.Font(size=14)

        self._last_timestamp: Optional[str] = None
        self.current_room: Optional[int] = None

        # Create a blank placeholder image
        blank = Image.new("RGB", (1, 1), "white")
        self.blank_photo = ImageTk.PhotoImage(resize_for_display(blank))

        # Build UI
        self._build_room_selector()
        self._build_info_frame()
        self._build_image_frame()
        self._build_history_selector()
        self._build_save_buttons()
        self._build_pressure_command()

        # Begin polling for new data every POLL_INTERVAL_MS
        self.master.after(1_000, self._poll)

    def _build_room_selector(self) -> None:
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
        self.room_combo.bind("<<ComboboxSelected>>", lambda _: self._on_room_change())
        self.room_combo.grid(column=1, row=0, sticky=tk.W, padx=5, pady=5)

    def _build_info_frame(self) -> None:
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
        frame = tk.Frame(self.master)
        frame.grid(column=0, row=2, columnspan=3, pady=10)
        # Latest image
        self.latest_lbl = tk.Label(frame, image=self.blank_photo)
        self.latest_lbl.image = self.blank_photo
        self.latest_lbl.grid(column=0, row=0, padx=5)
        # Historical image
        self.history_lbl = tk.Label(frame, image=self.blank_photo)
        self.history_lbl.image = self.blank_photo
        self.history_lbl.grid(column=1, row=0, padx=5)

    def _build_history_selector(self) -> None:
        self.history_var = tk.StringVar()
        self.history_combo = ttk.Combobox(
            self.master, textvariable=self.history_var,
            state="readonly", font=self.font, width=20
        )
        self.history_combo.bind("<<ComboboxSelected>>", lambda _: self._load_history_image())
        self.history_combo.grid(
            column=0, row=3, columnspan=2, sticky=tk.W, padx=10, pady=5
        )

    def _build_save_buttons(self) -> None:
        tk.Button(
            self.master, text="Save Latest", font=self.font,
            command=lambda: save_photoimage(self.latest_lbl)
        ).grid(column=2, row=2, sticky=tk.W, padx=5)
        tk.Button(
            self.master, text="Save History", font=self.font,
            command=lambda: save_photoimage(self.history_lbl)
        ).grid(column=2, row=3, sticky=tk.W, padx=5)


    def _build_pressure_command(self) -> None:
        """Entry + button to send a new CPAP pressure command."""
        tk.Label(
            self.master, text="New Pressure:", font=self.font
        ).grid(column=0, row=4, sticky=tk.E, padx=5, pady=5)

        # Use a StringVar so we can validate text before converting to int
        self.new_pressure_var = tk.StringVar()

        # Register our validation callback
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

        # Create the Send button disabled by default
        self.send_btn = tk.Button(
            self.master, text="Send", font=self.font,
            command=self._on_send_pressure,
            state=tk.DISABLED
        )
        self.send_btn.grid(column=2, row=4, sticky=tk.W, padx=5)

        # Whenever the text changes, re‑evaluate whether Send should be enabled
        self.new_pressure_var.trace_add("write", lambda *args: self._toggle_send_state())


    def _validate_pressure(self, proposed: str) -> bool:
        """
        Called on each keypress. Allows only:
         • empty string (so user can backspace)
         • digits that parse to int between 4 and 25
        """
        if proposed == "":
            return True
        if not proposed.isdigit():
            return False
        val = int(proposed)
        return 4 <= val <= 25

    def _toggle_send_state(self) -> None:
        """
        After any change to new_pressure_var, enable Send only if
        it currently holds an integer 4–25.
        """
        text = self.new_pressure_var.get()
        if text.isdigit() and 4 <= int(text) <= 25:
            self.send_btn.config(state=tk.NORMAL)
        else:
            self.send_btn.config(state=tk.DISABLED)

    def _on_room_change(self) -> None:
        """Clear previous data and load new room’s data."""
        # reset displays
        for var in self.info_vars.values():
            var.set("—")
        self.latest_lbl.config(image=self.blank_photo)
        self.latest_lbl.image = self.blank_photo
        self.history_lbl.config(image=self.blank_photo)
        self.history_lbl.image = self.blank_photo
        self.history_combo['values'] = []
        self.history_var.set("")
        # set new room and refresh
        try:
            self.current_room = int(self.room_var.get())
        except ValueError:
            self.current_room = None
        if self.current_room is not None:
            self._refresh()

    def _poll(self) -> None:
        """Called every POLL_INTERVAL_MS to check for new data.
        Only triggers a full refresh if the timestamp has changed.
        """
        if self.current_room is not None:
            try:
                data = fetch_latest_data(self.current_room)
            except APIError:
                pass
            else:
                ts = data.get("timestamp", "")
                if ts and ts != self._last_timestamp:
                    self._last_timestamp = ts
                    self._refresh()
        self.master.after(POLL_INTERVAL_MS, self._poll)

    def _refresh(self) -> None:
        """Fetch and display latest data, image, and update history list."""
        room = self.current_room
        if room is None:
            return
        try:
            data = fetch_latest_data(room)
        except APIError as e:
            messagebox.showerror("Error", str(e))
            return

        # update text fields
        self.info_vars["MRN:"].set(data.get("mrn", "—"))
        self.info_vars["Name:"].set(data.get("name", "—"))
        self.info_vars["Pressure:"].set(data.get("pressure", "—"))
        self.info_vars["Breathing Rate:"].set(data.get("breathing_rate", "—"))

        apnea = data.get("apnea_count", 0)
        self.info_vars["Apnea Count:"].set(str(apnea))
        color = "red" if apnea >= 2 else "black"
        # locate the Apnea label widget and set fg
        # it’s the second widget in the row 4 of info_frame
        self.master.nametowidget(f".!frame.!label{5}").config(fg=color)

        self.info_vars["Timestamp:"].set(format_timestamp(data.get("timestamp", "")))

        # latest image
        try:
            img = download_flow_image(room, "latest")
            photo = ImageTk.PhotoImage(resize_for_display(img))
            self.latest_lbl.config(image=photo)
            self.latest_lbl.image = photo
        except APIError:
            pass

        # history timestamps
        try:
            stamps = fetch_history_timestamps(room)
        except APIError:
            stamps = []
        self.history_combo['values'] = stamps

    def _load_history_image(self) -> None:
        """Fetch and show the user-selected historical flow image."""
        room = self.current_room
        ts = self.history_var.get()
        if room is None or not ts:
            return
        try:
            img = download_flow_image(room, ts)
            photo = ImageTk.PhotoImage(resize_for_display(img))
            self.history_lbl.config(image=photo)
            self.history_lbl.image = photo
        except APIError as e:
            messagebox.showerror("Error", str(e))

    def _on_send_pressure(self) -> None:
        """Send the validated CPAP pressure command to the server."""
        room = self.current_room
        if room is None:
            return

        # At this point, new_pressure_var is guaranteed 4–25
        p = int(self.new_pressure_var.get())
        try:
            resp_text = send_pressure_command(room, p)
            messagebox.showinfo("Success", resp_text)
        except APIError as e:
            messagebox.showerror("Error", str(e))


if __name__ == "__main__":
    root = tk.Tk()
    MonitoringStationGUI(root)
    root.mainloop()
