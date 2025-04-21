import tkinter as tk
from tkinter import font, ttk, filedialog, messagebox
import requests
from PIL import Image, ImageTk, ImageOps
import cpap_analysis
import base64
import threading
import time

server = "http://127.0.0.1:5000"  # Need to change to MongoDB?
last_polled_psi = None


def open_image_file(filename):
    """ This function reads in the name of a file containing an image and
    rescales it so it can easily integrate with the GUI.

    This function takes an image file, reads the contents, and then resizes
    the image so that the GUI can display it.

    :param filename: Name of .png or .jpg file containing the image
    :return pillow_image: Rescaled image of file contents.
    """
    pillow_image = Image.open(filename)
    pillow_image = ImageOps.exif_transpose(pillow_image)
    width, height = pillow_image.size
    if width >= height:
        scale_factor = 400 / width
    else:
        scale_factor = 400 / height
    pillow_image = pillow_image.resize((round(width*scale_factor),
                                        round(height*scale_factor)))
    return pillow_image


def check_mrn_room(mrn, room_num):
    """ This function checks if the MRN and room number both exist and are
        integers.

    To upload information to the server, at least the MRN and room number must
    be valid and entered. This function checks first that both are not blank
    and then validates both are integers.

    :param mrn: MRN that user entered on GUI
    :param room_num: Room number that user entered on GUI
    :return bool: True, if both parameters exist in appropriate form. False,
    if either of the conditions fail.
    """
    if mrn == "" or room_num == "":
        return ("MRN and Room Number fields must both be filled out to" +
                " upload data to the server.")
    if not (mrn.isdigit() and room_num.isdigit()):
        return ("MRN and Room Number must both be integers.")
    return True


def check_pressure(pressure):
    """ This function checks if CPAP pressure has been entered and if it is
    an integer between 4 and 25, inclusive.

    While not necessary for the upload, a user can enter CPAP pressure into
    the GUI. If the user also selected a data file, then results can be
    uploaded to the server. However, the CPAP pressure must be both an integer
    and in the correct range to upload to the server. This function checks that
    the CPAP entry is appropriate.

    :param pressure: CPAP pressure that user entered on GUI
    :return bool: True, if both conditions are met. False, if either fail
    """
    if not pressure.isdigit():
        return False
    elif int(pressure) < 4 or int(pressure) > 25:
        return False
    return True


def find_new_filename(filename):
    """ This function creates a filename.

    This function creates a new filename that is identical
    to the given one except without .txt.

    :param filename: string with filename
    :returns new_file: string with new filename without .txt and with .jpg
    """
    new_file = filename[:-4] + ".jpg"
    return new_file


def get_base_64_string(filename):
    """ This function obtains the base 64 string of an image file.

    This function takes in the name of an image file and converts it to its
    base 64 equivalent. The base 64 string will be a proxy/identifier for the
    image itself.

    :param filename: string with filename of image (.jpg in this case)
    :returns b64_string: string with base 64 encoding
    """
    with open(filename, "rb") as image_file:
        b64_bytes = base64.b64encode(image_file.read())
        b64_string = str(b64_bytes, encoding='utf-8')
        return b64_string


def post_to_server(patient_dict):
    """ This function allows a user to upload the results of analyzed
    CPAP data to an external server.

    This function is connected to a button in which pressing it will
    send the results of the analyzed CPAP data along with patient
    information to the MongoDB server.

    This function does not have any parameters and does not return
    anything, but it will post the following information:

    - the patient medical record number
    - the patient room number
    - if entered, the patient name
    - if both a CPAP pressure and CPAP calculated data have been entered,
   CPAP pressure, breathing rate, apnea count, and CPAP flow image are all
   uploaded

    """
    response = requests.post(server + "/upload",
                             json=patient_dict)
    if response.status_code == 200:
        return True
    else:
        return False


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
    small_font = font.Font(size=10)
    default_font = font.Font(family="Helvetica", size=14)
    root.option_add("*Font", default_font)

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
                            text="^ Must be an integer " +
                            "between 4 and 25, inclusive",
                            font=small_font)
    psi_instruct.grid(column=0, row=5, sticky='W')

    required_label = tk.Label(root, text="*Required to upload anything"
                              " to the server.",
                              font=font.Font(size=8),
                              fg='red')
    required_label.grid(column=0, row=6, sticky='W')

    required_label2 = tk.Label(root, text="To upload any CPAP data, a " +
                               "pressure must be entered AND a datafile must" +
                               " be selected.", font=font.Font(size=12),
                               fg='red')
    required_label2.grid(column=2, row=8, sticky='W')

    breathing_rate = tk.Label(root, text="Breathing Rate (Breaths/min):")
    breathing_rate.grid(column=2, row=6, sticky='W')
    breathing_result = tk.Label(root, text="")
    breathing_result.grid(column=3, row=6)

    error_label = tk.Label(root, text="", fg="red")
    error_label.grid(column=3, row=7)

    apnea_label = tk.Label(root, text="Number of Apnea Events:")
    apnea_label.grid(column=2, row=7, sticky='W')

    apnea_result = tk.Label(root, text="")
    apnea_result.grid(column=3, row=7)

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
        """ This function resets the GUI.

        This function resets the GUI by allowing the user to enter in a new
        MRN and room number after they have been previously deactivated.

        This function does not have any parameters and does not return
        anything.
        """
        mrn_entry.config(state='normal')
        room_entry.config(state='normal')
        name_entry.delete(0, tk.END)
        mrn_entry.delete(0, tk.END)
        room_entry.delete(0, tk.END)
        psi_entry.delete(0, tk.END)
        breathing_result.config(text="")
        apnea_result.config(text="", fg="black")

        default_image = open_image_file("no_data.jpg")
        default_tk_image = ImageTk.PhotoImage(default_image)
        image_widget.config(image=default_tk_image)
        image_widget.image = default_tk_image

    reset_button = tk.Button(root, text="Reset to New Patient",
                             font=button_font, bg="gray",
                             command=reset_button_cmd)
    reset_button.grid(column=3, row=10, sticky='E')

    def select_display_data_cmd():
        """ This function displays important metrics from a data file that
        a patient selects.

        This function is linked to the Select/Display CPAP data function.
        A user can select a CPAP file, and this file will be analyzed.
        Breathing rate, number of apnea events, and flow vs time data will
        all be displayed in the GUI.
        """
        filename = filedialog.askopenfilename()
        if filename == "":
            return
        else:
            metrics = cpap_analysis.main(filename)
            breathing_rate = metrics[0]
            apnea_count = metrics[1]
            breathing_result.config(text=breathing_rate)
            if apnea_count >= 2:
                apnea_result.config(text=apnea_count, fg="red")
            else:
                apnea_result.config(text=apnea_count)
            global new_filename
            new_filename = find_new_filename(filename)
            flow_time = open_image_file(new_filename)
            flow_time_tk = ImageTk.PhotoImage(flow_time)
            image_widget.config(image=flow_time_tk)
            image_widget.image = flow_time_tk
            return

    select_file_button = tk.Button(root, text="Select and Display CPAP Data",
                                   font=button_font, bg="cyan",
                                   command=select_display_data_cmd)
    select_file_button.grid(column=2, row=0, columnspan=2)

    def send_data_cmd():
        """ This function calls upon other helper functions to post the
        results of analysis to the server, disabling the ability to change
        the patient MRN and room number.

        This function is linked to a button. It calls upon another function
        to ensure that both the MRN and room number have been entered,
        since these must be present to upload to the server. If so, it
        disables the ability to change these two parameters and calls a helper
        function to post information to the
        external server.

        This function does not have any parameters only returns with a
        Messagebox popup error if there is an input error. If no error exists,
        another function will post the necessary to the server.
        """
        mrn = mrn_entry.get()
        room_number = room_entry.get()
        pressure = psi_entry.get()
        name = name_entry.get()
        validate = check_mrn_room(mrn, room_number)
        if validate is not True:
            messagebox.showerror("Input Error", validate)
            return
        patient_dict = {"mrn": int(mrn),
                        "room_number": int(room_number),
                        "name": name if name else None,
                        }
        if pressure != "":
            validate2 = check_pressure(pressure)
            if validate2 is not True:
                messagebox.showerror("Input Error", "CPAP Pressure must be" +
                                     " an integer between 4 and 25.")
                return
            else:
                if breathing_result.cget("text") != "":
                    patient_dict["cpap_pressure"] = int(pressure)
                    patient_dict["cpap_data"] = {
                        "breathing_rate": float(breathing_result.cget("text")),
                        "apnea_events": int(apnea_result.cget("text")),
                        "flow_image": get_base_64_string(new_filename)
                    }

        result = post_to_server(patient_dict)
        print(patient_dict)
        if result is True:
            messagebox.showinfo("Success!", "Data uploaded successfully!")
            mrn_entry.config(state='disabled')
            room_entry.config(state='disabled')
            return
        else:
            messagebox.showerror("Upload Error", "Failed to Upload")
            return

    send_data_button = tk.Button(root, text="Send Data to Server",
                                 font=button_font, bg="green",
                                 command=send_data_cmd)
    send_data_button.grid(column=2, row=9, columnspan=2)

    blank_space = tk.Label(root, text="")
    blank_space.grid(column=2, row=9)

    pillow_image = open_image_file("no_data.jpg")
    tk_image = ImageTk.PhotoImage(pillow_image)
    image_widget = tk.Label(root, image=tk_image)
    image_widget.grid(column=2, row=1, rowspan=3,
                      columnspan=2, padx=20, pady=20)
    image_widget.image = tk_image

    # def get_psi_from_monitoring():
        
    #     global last_polled_psi
    #     while True:
    #         room_num = room_entry.get().strip()
    #         if room_num.isdigit():
    #             response = requests.get(
    #                 f"{server}/api/rooms/{room_num}/pressure", timeout=3)
    #             response.raise_for_status()
    #             server_pressure = response.json().get("pressure")
    #             psi_result = check_pressure(server_pressure)
    #             if (
    #                 psi_result
    #                 and server_pressure != last_polled_psi
    #                 and server_pressure != int(psi_entry.get())
    #             ):
    #                 last_polled_psi = server_pressure
    #                 psi_entry.delete(0, tk.END)
    #                 psi_entry.insert(0, str(server_pressure))

    #         time.sleep(30)

    def get_psi_from_monitoring():
        """ This function retrieves the pressure from the
        monitoring station and updates the CPAP Pressure value.
    
        This function is called every 30 seconds and looks to see if the
        monitoring station has commanded a new CPAP pressure. If so, it will
        change the value of the CPAP pressure entry box in the Patient GUI.
    
        This function does not have any parameters and does not return
        anything, but it will update the CPAP pressure entry box on the GUI
        based on the results of a GET request.
        """
        global last_polled_psi
    
        while True:
            room_txt = room_entry.get().strip()
            if room_txt.isdigit():
                try:
                    r = requests.get(f"{server}/api/rooms/{room_txt}/pressure",
                                     timeout=3)
                    r.raise_for_status()
                    server_pressure = r.json().get("pressure")

                    if server_pressure is None:
                        raise ValueError("No pressure value returned")

                    if not check_pressure(str(server_pressure)):
                        raise ValueError("Server sent out‑of‑range pressure")

                    try:
                        current_gui = int(psi_entry.get())
                    except ValueError:
                        current_gui = 0

                    if server_pressure not in (last_polled_psi, current_gui):
                        last_polled_psi = server_pressure
                        psi_entry.delete(0, tk.END)
                        psi_entry.insert(0, str(server_pressure))

                except Exception as exc:
                    print("No new pressure from monitoring station found:", exc)

            time.sleep(30)
    threading.Thread(target=get_psi_from_monitoring, daemon=True).start()

    root.mainloop()


if __name__ == "__main__":
    main_window()
