import pandas as pd
import matplotlib.pyplot as plt

def plot_data(filename):
    """Reads CPAP pressure data from a text file and plots the measurements.

    The input file is expected to be a comma-separated text file with a header 
    containing the following columns:
        Time [s],
        Pressure V1-P2 [ADC],
        Pressure V1-P1-Ins [ADC],
        Pressure V1-P1-Exp [ADC],
        Pressure V2-P2 [ADC],
        Pressure V2-P1-Ins [ADC],
        Pressure V2-P1-Exp [ADC]

    The function loads the data into a pandas DataFrame and then creates a plot 
    with time on the x-axis and each of the pressure readings on the y-axis. 
    Each pressure column is plotted with a label for clarity.

    Args:
        filename (str): The path to the input data file.

    Returns:
        None: Displays the plot.
    """
    data = pd.read_csv(filename, skipinitialspace=True)
    
    time = data["Time [s]"]
    
    columns_to_plot = [col for col in data.columns if col != "Time [s]"]
    
    plt.figure(figsize=(10, 6))
    for col in columns_to_plot:
        plt.plot(time, data[col], label=col)
    
    plt.xlabel("Time [s]")
    plt.ylabel("Pressure (ADC)")
    plt.title("CPAP Pressure Data")
    plt.legend()
    plt.grid(True)
    plt.show()

if __name__ == "__main__":
    plot_data("sample_data/patient_01.txt")
