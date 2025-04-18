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