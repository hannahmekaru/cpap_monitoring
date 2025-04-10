import tkinter as tk
from tkinter import font, ttk, filedialog
import requests
from PIL import Image, ImageTk

def open_image_file(filename):
    pillow_image = Image.open(filename)
    width, height = pillow_image.size
    if width >= height:
        scale_factor = 200 / width
    else:
        scale_factor = 200 / height
    pillow_image = pillow_image.resize((round(width*scale_factor),
                                        round(height*scale_factor)))
    return pillow_image

def main_window():
    """ This function prompts the GUI that allows a patient to input
    information and send data to a server.
    
    This function opens the GUI window and allows patients to enter information
    into the interface to get both numerical and visual results. It also
    contains buttons that enables patients to perform tasks using the GUI.
    
    This function does not have any parameters and does not return anything.
    
    """
    
    root = tk.Tk()
    root.title("Patient Side CPAP GUI")
    small_font = font.Font(size=6)

    name_label = tk.Label(root, text="Name:")
    name_label.grid(column=0, row=1, sticky='W')

    name_entry = tk.Entry(root)
    name_entry.grid(column=1, row=1)
    
    mrn_label = tk.Label(root, text="MRN:*")
    mrn_label.grid(column=0, row=2, sticky='W')

    mrn_entry = tk.Entry(root)
    mrn_entry.grid(column=1, row=2)

    room_label = tk.Label(root, text="Room Number:*")
    room_label.grid(column=0, row=3, sticky='W')

    room_entry = tk.Entry(root)
    room_entry.grid(column=1, row=3)
    
    psi_label = tk.Label(root, text="CPAP Pressure (cm H2O):")
    psi_label.grid(column=0, row=4, sticky='W')

    psi_entry = tk.Entry(root)
    psi_entry.grid(column=1, row=4)
    
    psi_instruct = tk.Label(root,
                            text="^ Must be an integer" +
                            "between 4 and 25, inclusive",
                            font=small_font)
    psi_instruct.grid(column=0, row=5, sticky='W')
    
    required_label = tk.Label(root, text="*Required", font=font.Font(size=8),
                              fg='red')
    required_label.grid(column=0, row=6, sticky='W')
    
    breathing_rate = tk.Label(root, text="Breathing Rate:")
    breathing_rate.grid(column=2, row=6, sticky='W')
    breathing_result = tk.Label(root, text="")
    breathing_result.grid(column=3, row=6)

    error_label = tk.Label(root, text="", fg="red")
    error_label.grid(column=3, row=7)

    warning_color = 'red'
    apnea_label = tk.Label(root, text="Number of Apnea Events:")
    apnea_label.grid(column=2, row=7, sticky='W')
    # Need to change colors based on result


    def exit_button_cmd():
        """ This function closes the GUI window.
        
        This function closes the GUI window when a user clicks on the
        "Exit App" button.
        This function does not have any parameters and does not return
        anything.
        """
        root.destroy()

    button_font = font.Font(size=12)
    exit_button = tk.Button(root, text="Exit App", font=button_font,
                              bg="red", command=exit_button_cmd)
    exit_button.grid(column=0, row=10, sticky='W')

    def reset_button_cmd():
        """This function resets the GUI.

        This function resets the GUI by allowing the user to enter in a new
        MRN and room number after they have been previously deactivated.

        This function does not have any parameters and does not return
        anything.
        """
        # Add code that will enable MRN and room num to be changed
        pass

    reset_button = tk.Button(root, text="Reset to New Patient",
                             font=button_font, bg="gray",
                             command=reset_button_cmd)
    reset_button.grid(column=3, row=10, sticky='E')

    def select_data_cmd():
        """This function lets a patient pick a file with data to analyze.

        This function allows patients to select a file with CPAP data. This
        data will eventually be analyzed, and the results will be displayed
        on the GUI.

        This function does not have any parameters and does not return
        anything.
        """
        # Adjust this to send filename to CPAP file
        filename = filedialog.askopenfilename()
        if filename == "":
            return
    select_file_button = tk.Button(root, text="Select CPAP Data",
                                   font=button_font, bg="cyan",
                                   command=select_data_cmd)
    select_file_button.grid(column=2, row=0, columnspan=2)

    
    
    def post_to_server(mrn, patient_name, blood_type, center_choice):
        server = "http://127.0.0.1:5000"

        # Add docstring and code to post to server
        pass
    send_data_button = tk.Button(root, text="Send Data to Server",
                                   font=button_font, bg="green",
                                   command=post_to_server)
    send_data_button.grid(column=2, row=8, columnspan=2)
    
    blank_space = tk.Label(root, text="")
    blank_space.grid(column=2, row=9)

    
    pillow_image = open_image_file("no_data.jpg")
    tk_image = ImageTk.PhotoImage(pillow_image)
    image_widget = tk.Label(root, image=tk_image)
    image_widget.grid(column=2, row=1, rowspan=3, columnspan=2)
    image_widget.image = tk_image







    root.mainloop()


main_window()