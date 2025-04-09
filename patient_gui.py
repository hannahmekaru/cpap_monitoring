import tkinter as tk
from tkinter import font, ttk
import requests

def main_window():
    # Add docstring!!
    
    root = tk.Tk()
    root.title("Patient Side CPAP GUI")
    small_font = font.Font(size=6)

    name_label = tk.Label(root, text="Name:")
    name_label.grid(column=0, row=1, sticky='W')
    
    mrn_label = tk.Label(root, text="MRN:*")
    mrn_label.grid(column=0, row=2, sticky='W')
    
    room_label = tk.Label(root, text="Room Number:*")
    room_label.grid(column=0, row=3, sticky='W')
    
    psi_label = tk.Label(root, text="CPAP Pressure (cm H2O):")
    psi_label.grid(column=0, row=4, sticky='W')
    
    psi_instruct = tk.Label(root,
                            text="Must be an integer" +
                            "between 4 and 25, inclusive",
                            font=small_font)
    psi_instruct.grid(column=0, row=5, sticky='W')
    
    required_label = tk.Label(root, text="*Required", font=small_font,
                              fg='red')
    required_label.grid(column=0, row=6, sticky='W')
    
    breathing_rate = tk.Label(root, text="Breathing Rate:")
    breathing_rate.grid(column=2, row=6, sticky='W')

    apnea_color = 'red'
    apnea_label = tk.Label(root, text="Number of Apnea Events:")
    apnea_label.grid(column=2, row=7, sticky='W')
    # Need to change colors based on result





    root.mainloop()


main_window()