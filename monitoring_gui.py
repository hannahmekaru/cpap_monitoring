import tkinter as tk
from tkinter import ttk, font, messagebox, filedialog
import requests
from PIL import Image, ImageTk
from datetime import datetime
from io import BytesIO
from typing import List, Dict, Any, Optional

SERVER_URL = "http://127.0.0.1:5000"
POLL_INTERVAL_MS = 30_000  # 30 seconds


class APIError(Exception):
    """Raised when the server returns an unexpected status code."""


def fetch_rooms() -> List[int]:
    """GET list of room numbers from the server."""
    try:
        resp = requests.get(f"{SERVER_URL}/api/rooms")
        if resp.status_code != 200:
            raise APIError(f"GET /api/rooms - {resp.status_code}")
        return resp.json()
    except requests.RequestException as e:
        raise APIError(f"Connection error: {e}")


def fetch_latest_data(room: int) -> Dict[str, Any]:
    """
    GET latest patient info and CPAP data for a given room.

    Returns dict with keys: mrn, name, pressure, breathing_rate,
    apnea_count, timestamp.
    """
    try:
        resp = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/latest")
        if resp.status_code != 200:
            raise APIError(f"GET /api/rooms/{room}/patient/latest → "
                           f"{resp.status_code}")
        return resp.json()
    except requests.RequestException as e:
        raise APIError(f"Connection error: {e}")


def fetch_history_timestamps(room: int) -> List[str]:
    """GET list of all CPAP data timestamps for the current patient."""
    try:
        resp = requests.get(f"{SERVER_URL}/api/rooms/{room}/patient/data")
        if resp.status_code != 200:
            raise APIError(f"GET /api/rooms/{room}/patient/data → "
                           f"{resp.status_code}")
        return resp.json()
    except requests.RequestException as e:
        raise APIError(f"Connection error: {e}")


def download_flow_image(room: int, timestamp: str) -> Image.Image:
    """
    GET a CPAP flow image (latest or historical) for a room and timestamp.

    Use timestamp="latest" for the most recent image.
    """
    try:
        resp = requests.get(
            f"{SERVER_URL}/api/rooms/{room}/patient/data/{timestamp}",
            stream=True
        )
        if resp.status_code != 200:
            raise APIError(f"GET image → {resp.status_code}")
        return Image.open(BytesIO(resp.content))
    except requests.RequestException as e:
        raise APIError(f"Connection error: {e}")


def send_pressure_command(room: int, new_pressure: int) -> str:
    """POST a new CPAP pressure command; returns server response text."""
    payload = {"new_pressure": new_pressure}
    try:
        resp = requests.post(f"{SERVER_URL}/api/rooms/{room}/pressure",
                             json=payload)
        if resp.status_code != 200:
            raise APIError(f"POST /pressure → {resp.status_code}")
        return resp.text
    except requests.RequestException as e:
        raise APIError(f"Connection error: {e}")


def resize_for_display(img: Image.Image, max_size: int = 300) -> Image.Image:
    """Resize PIL image to fit within max_size×max_size using LANCZOS."""
    w, h = img.size
    scale = max_size / max(w, h)
    new_size = (int(w * scale), int(h * scale))
    return img.resize(new_size, Image.LANCZOS)


def save_photoimage(label: tk.Label) -> None:
    """
    Save the PhotoImage from a tkinter Label to a PNG file.

    The Label must have an attribute `.image` holding the PhotoImage.
    """
    filename = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[("PNG Image", "*.png")]
    )
    if not filename:
        return
    try:
        photo = label.image  # type: ignore
        # write to disk
        photo.write(filename, format="png")
    except Exception as e:
        messagebox.showerror("Save Error", f"Could not save image: {e}")


def format_timestamp(ts_iso: str) -> str:
    """Convert ISO timestamp to 'YYYY-MM-DD HH:MM:SS' or return '—'."""
    try:
        dt = datetime.fromisoformat(ts_iso)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "—"


class MonitoringStationGUI:
    """Tkinter GUI for the Sleep Lab Monitoring Station."""

    def __init__(self, master: tk.Tk):
        self.master = master
        self.master.title("Sleep Lab Monitoring Station")
        self.font = font.Font(size=14)

        self.current_room: Optional[int] = None

        # UI
        self._build_room_selector()
        self._build_info_frame()
        self._build_image_frame()
        self._build_history_selector()
        self._build_save_buttons()
        self._build_pressure_command()

        self.master.after(1_000, self._poll)


    def _build_room_selector(self) -> None:
        label = tk.Label(self.master, text="Room:", font=self.font)
        label.grid(column=0, row=0, sticky=tk.E, padx=5, pady=5)

        self.room_var = tk.StringVar()
        self.room_combo = ttk.Combobox(
            self.master, textvariable=self.room_var, state="readonly",
            width=10, font=self.font
        )
        try:
            rooms = fetch_rooms()
        except APIError as e:
            messagebox.showerror("Error", str(e))
            rooms = []
        self.room_combo["values"] = rooms
        self.room_combo.bind("<<ComboboxSelected>>", lambda _: self._on_room())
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
            var = tk.StringVar(value="—")
            lbl = tk.Label(frame, textvariable=var, font=self.font)
            lbl.grid(column=1, row=i, sticky=tk.W, padx=5)
            self.info_vars[text] = var


    def _build_image_frame(self) -> None:
        frame = tk.Frame(self.master)
        frame.grid(column=0, row=2, columnspan=3, pady=10)

        blank = Image.new("RGB", (1, 1), "white")
        self.latest_photo = ImageTk.PhotoImage(resize_for_display(blank))
        self.latest_lbl = tk.Label(frame, image=self.latest_photo)
        self.latest_lbl.image = self.latest_photo
        self.latest_lbl.grid(column=0, row=0, padx=5)

        self.history_photo = ImageTk.PhotoImage(resize_for_display(blank))
        self.history_lbl = tk.Label(frame, image=self.history_photo)
        self.history_lbl.image = self.history_photo
        self.history_lbl.grid(column=1, row=0, padx=5)


    def _build_history_selector(self) -> None:
        self.history_var = tk.StringVar()
        self.history_combo = ttk.Combobox(
            self.master, textvariable=self.history_var,
            state="readonly", width=20, font=self.font
        )
        self.history_combo.bind(
            "<<ComboboxSelected>>", lambda _: self._load_history_image()
        )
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
        tk.Label(
            self.master, text="New Pressure:", font=self.font
        ).grid(column=0, row=4, sticky=tk.E, padx=5, pady=5)

        self.new_pressure_var = tk.IntVar()
        tk.Entry(
            self.master, textvariable=self.new_pressure_var,
            font=self.font, width=5
        ).grid(column=1, row=4, sticky=tk.W, padx=5)

        tk.Button(
            self.master, text="Send", font=self.font,
            command=self._on_send_pressure
        ).grid(column=2, row=4, sticky=tk.W, padx=5)


    def _on_room(self) -> None:
        try:
            self.current_room = int(self.room_var.get())
        except ValueError:
            return
        self._refresh()


    def _poll(self) -> None:
        if self.current_room is not None:
            self._refresh()
        self.master.after(POLL_INTERVAL_MS, self._poll)


    def _refresh(self) -> None:
        """Refresh patient info, images, and history list."""
        room = self.current_room
        if room is None:
            return

        try:
            data = fetch_latest_data(room)
        except APIError as e:
            messagebox.showerror("Error", str(e))
            return

        self.info_vars["MRN:"].set(data.get("mrn", "—"))
        self.info_vars["Name:"].set(data.get("name", "—"))
        self.info_vars["Pressure:"].set(data.get("pressure", "—"))
        self.info_vars["Breathing Rate:"].set(
            data.get("breathing_rate", "—")
        )

        apnea = data.get("apnea_count", 0)
        self.info_vars["Apnea Count:"].set(str(apnea))
        apnea_lbl = self.info_vars["Apnea Count:"]


        color = "red" if apnea >= 2 else "black"
        self.latest_lbl.master.master.nametowidget(
            self.latest_lbl._name
        ).config(fg=color)

        ts_text = format_timestamp(data.get("timestamp", ""))
        self.info_vars["Timestamp:"].set(ts_text)

        try:
            img = download_flow_image(room, "latest")
            photo = ImageTk.PhotoImage(resize_for_display(img))
            self.latest_lbl.config(image=photo)
            self.latest_lbl.image = photo
        except APIError:
            pass

        # history list
        try:
            stamps = fetch_history_timestamps(room)
        except APIError:
            stamps = []
        self.history_combo["values"] = stamps


    def _load_history_image(self) -> None:
        """Load and display the selected historical image."""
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
        """Validate and send a new pressure command to the server."""
        room = self.current_room
        if room is None:
            return

        p = self.new_pressure_var.get()
        if p < 4 or p > 25:
            messagebox.showerror(
                "Invalid", "Pressure must be between 4 and 25."
            )
            return

        try:
            resp_text = send_pressure_command(room, p)
            messagebox.showinfo("Success", resp_text)
        except APIError as e:
            messagebox.showerror("Error", str(e))


if __name__ == "__main__":
    root = tk.Tk()
    MonitoringStationGUI(root)
    root.mainloop()
