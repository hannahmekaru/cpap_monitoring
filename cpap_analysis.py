import logging
import math
import json
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks

# Global Constants
DENSITY = 1.199  # Density of moist air in kg/m^3
RHO = DENSITY
D1 = 0.015  # mm diameter of the larger part of the venturi tube = 15 mm
D2 = 0.012  # diameter of the constriction = 12 mm
# Cross-sectional area at larger part of the venturi tube in m^2
A1 = math.pi * (D1 / 2) ** 2
A2 = math.pi * (D2 / 2) ** 2   # Cross-sectional area at constriction in m^2


def read_pressure_data(filename):
    """
    Reads CPAP pressure data from a text
    file and returns valid ADC measurements.

    This function reads a CSV file containing
    CPAP pressure data and extracts valid
    ADC (Analog-to-Digital Converter) values.
    Each row must contain exactly seven
    values. If a row contains missing or
    non-numeric values, it is skipped.

    Args:
        filename (str): Path to the input
        file containing CPAP ADC data.

    Returns:
        list[list[float]]: A list of valid
        data rows, each containing seven ADC values.
    """
    logging.basicConfig(
        filename="cpap_analysis.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s"
    )

    logging.info(f"Starting analysis of file {filename}")
    valid_data = []

    try:
        with open(filename, "r") as file:
            lines = file.readlines()
    except Exception as e:
        logging.error(f"Error reading file {filename}: {e}")
        return valid_data

    if not lines:
        logging.error(f"No data found in file {filename}")
        return valid_data

    header = lines[0]
    line_num = 2

    for line in lines[1:]:
        line = line.strip()
        if not line:
            line_num += 1
            continue

        parts = line.split(",")
        if len(parts) != 7:
            logging.error(f"Line {line_num}: \
                          Expected 7 values, got {len(parts)}. Skipping line.")
            line_num += 1
            continue

        try:
            row_data = [float(val) for val in parts]
            # Check for NaN values
            for val in row_data:
                if val != val:
                    raise ValueError("NaN value encountered")
            valid_data.append(row_data)
        except Exception as e:
            logging.error(f"Line {line_num}: \
                          Error processing line '{line}'. {e}. Skipping line.")

        line_num += 1
    return valid_data


def adc_to_pressure(adc_value):
    """Converts an ADC reading to pressure in cm-H2O.

    This function applies a linear
    transformation to convert ADC values into
    pressure values in cm-H2O based
    on known calibration factors.

    Args:
        adc_value (float): The ADC reading.

    Returns:
        float: The corresponding pressure in cm-H2O.
    """

    factor = 25.4 / (14745 - 1638)
    pressure = factor * (adc_value - 1638)
    return pressure


def adc_to_pressure_conversion(valid_data):
    """Converts ADC values in a dataset
    into pressure values in cm-H2O.

    The function converts ADC readings
    from columns 1 to 6 into pressure
    values using `adc_to_pressure()`.
    The time column (column 0) remains unchanged.

    Args:
        valid_data (list[list[float]]):
        List of valid ADC readings.

    Returns:
        list[list[float]]: List where columns
        1 to 6 are converted to pressure values.
    """
    valid_data_with_pressure = []

    for row in valid_data:
        time_val = row[0]
        pressure_values = []
        for i in range(1, 7):
            adc_val = row[i]
            pressure_val = adc_to_pressure(adc_val)
            pressure_values.append(pressure_val)

        new_row = [time_val] + pressure_values
        # Final row ordering:
        # [time, p2_v1, p1_ins_v1, p1_exp_v1, p2_v2, p1_ins_v2, p1_exp_v2]
        valid_data_with_pressure.append(new_row)

    return valid_data_with_pressure


def compute_volumetric_flow(p1, p2, A1, A2, rho):
    """
    Computes volumetric flow using the given
    pressures and venturi tube geometry.

    The formula used is:
      Q = ± A1 * sqrt( (2 * |p1 - p2| ) / ( rho * ( (A1 / A2)**2 - 1 ) ) )

    Where:
      - If p1 >= p2, Q is positive
      (inspiration, flow towards the patient).
      - If p1 < p2, Q is negative
      (expiration, flow away from the patient).

    Computes volumetric flow using Venturi tube equations.
    This function calculates the volumetric flow rate through a Venturi tube
    using pressure differentials and the Bernoulli principle.

    Args:
        p1 (float): "Upstream" pressure (Pa),
        which can be p1_ins or p1_exp.
        p2 (float): Constriction pressure (Pa)
        for the venturi tube.
        A1 (float): Cross-sectional area of the
        larger section in m^2.
        A2 (float): Cross-sectional area at the
        constriction in m^2.
        rho (float): Density of air (kg/m^3).

    Returns:
        float: Volumetric flow rate in m^3/s.
        Positive if p1 >= p2, negative otherwise.
    """
    diff = p1 - p2
    denominator = rho * ((A1 / A2)**2 - 1.0)
    if denominator == 0:
        return float("nan")

    flow_magnitude = A1 * math.sqrt((2.0 * abs(diff)) / denominator)

    volumetric_flow = flow_magnitude
    return volumetric_flow


def calculate_flow_data(pressure_data):
    """Calculates flow data from
    pressure measurements.

    For each data point (a list of 7 pressure values), uses:
      - time at index 0,
      - constriction pressure p2 at index 1,
      - inspiration pressure p1_ins at index 2,
      - expiration pressure p1_exp at index 3,
    to compute the volumetric flow rate.
    If the inspiration pressure is greater than
    or equal to the expiration pressure,
    the flow is positive (inspiration); otherwise,
    it is negative (expiration). The
    global constants A1, A2, and DENSITY
    are used in the calculation.

    Args:
        pressure_data (list[list[float]]): List
        of pressure measurements (each a list of 7 values).

    Returns:
        list[tuple]: A list of tuples
        (time, flow) for each valid data point.
    """
    flow_data = []
    for row in pressure_data:
        t = row[0]
        p2 = row[1]
        p1_ins = row[2]
        p1_exp = row[3]
        if p1_ins >= p1_exp:
            flow = compute_volumetric_flow(p1_ins, p2, A1, A2, DENSITY)
        else:
            flow = -compute_volumetric_flow(p1_exp, p2, A1, A2, DENSITY)
        flow_data.append((t, flow))
    return flow_data


def calculate_duration(flow_data):
    """Calculates the total duration of the CPAP recording in seconds.

    This function determines the total
    duration of the CPAP recording by subtracting
    the time of the first data point
    from the time of the last data point. If the
    input list is empty, the function returns 0.0.

    Args:
        flow_data (list[tuple[float, float]]):
            A list of (time, flow) tuples
            where time represents
            the timestamp (in seconds) and
            flow represents the volumetric flow rate.

    Returns:
        float: The total duration of the
        recording in seconds. Returns 0.0 if no data is available.
    """
    if not flow_data:
        return 0.0
    return flow_data[-1][0] - flow_data[0][0]


def identify_breath_times(flow_data):
    """Identifies breath times by detecting peaks in flow data.

    This function locates peaks in the flow data that exceed 60% of the
    maximum positive flow, representing breath cycles.

    Args:
        flow_data (list[tuple[float, float]]): List of (time, flow) pairs.

    Returns:
        list[float]: List of detected breath times in seconds.
    """
    if not flow_data:
        return []

    times = np.array([pt[0] for pt in flow_data])
    flows = np.array([pt[1] for pt in flow_data])
    plt.plot(times, flows)
    # plt.show()

    positive_flows = flows[flows > 0]
    if positive_flows.size == 0:
        return []

    max_flow = positive_flows.max()
    threshold_value = 0.60 * max_flow

    # assuming a breath takes 2 seconds at fastest,
    # hence why I use every 200 samples
    sampling_rate = (times[-1] -
                     times[0]) / len(times)
    min_breath_interval = 2
    distance = int(min_breath_interval / sampling_rate)

    peak_indices, _ = find_peaks(flows,
                                 height=threshold_value, distance=distance)

    breath_times = times[peak_indices].tolist()
    return breath_times


def calculate_breath_rate(duration, breaths):
    """Calculates the average breath rate in breaths per minute (BPM).

    This function computes the breath rate by
    dividing the total number of detected
    breaths by the duration of the recording
    (in seconds) and scaling the result to
    breaths per minute. If the duration is zero
    or negative, the function returns 0.0.

    Args:
        duration (float): The total duration of the recording in seconds.
        breaths (int): The number of breaths detected in the recording.

    Returns:
        float: The computed breath rate in breaths
        per minute (BPM). Returns 0.0 if the duration is zero.
    """
    if duration > 0:
        return (breaths / duration) * 60
    return 0.0


def count_apnea_events(breath_times):
    """Counts the number of apnea events based on breath intervals.

    This function identifies apnea events by checking the time intervals
    between detected breaths. If the time between consecutive breaths
    exceeds 10 seconds, it is considered an apnea event.

    Args:
        breath_times (list[float]):
            A list of timestamps (in seconds) indicating when breaths occurred.

    Returns:
        int: The total count of apnea events (intervals > 10 seconds).
    """
    apnea_count = 0
    n = len(breath_times)
    if n < 2:
        return 0
    i = 1
    while i < n:
        if breath_times[i] - breath_times[i - 1] > 10:
            apnea_count += 1
        i += 1
    return apnea_count


def calculate_leakage(flow_data):
    """Calculates total net leakage from CPAP flow data.

    This function estimates leakage by integrating the flow data using
    the trapezoidal rule. If the computed leakage is negative, a warning
    is logged to indicate potential sensor issues.

    Args:
        flow_data (list[tuple[float, float]]):
            A list of (time, flow) tuples where:
            - time (float): Timestamp in seconds.
            - flow (float): Volumetric flow rate in m³/s.

    Returns:
        float: The total leakage in liters per second (L/s).
        If negative, a warning is logged but the value is still returned.
    """

    times = np.array([t for t, _ in flow_data])
    flows = np.array([q for _, q in flow_data])
    flows *= 1000
    integration = np.trapezoid(flows, times)
    if integration < 0:
        logging.warning(f"Negative leakage detected: {integration}. "
                        "This may indicate an issue with pressure readings.")
    return integration


def calculate_metrics(flow_data, image_size):
    """Calculates CPAP metrics from flow data.

    Processes flow data (a list of
    (time, flow) tuples) to compute:
      - Duration of the recording (seconds)
      - Number of breaths (identified as positive peaks in flow)
      - Average breath rate (breaths per minute)
      - Breath times (time points when a breath occurs)
      - Apnea events (intervals between breaths
                        > 10 seconds)
      - Leakage (net positive flow if flow
      toward the patient exceeds flow away)

    Args:
        flow_data (list[tuple]): List of (time, flow) tuples.
        image_size (tuple): (columns, rows) of the CPAP image.

    Returns:
        dict: A dictionary with keys:
            - duration (float)
            - breaths (int)
            - breath_rate_bpm (float)
            - breath_times (list[float])
            - apnea_count (int)
            - leakage (float)
    """
    duration = calculate_duration(flow_data)
    breath_times = identify_breath_times(flow_data)
    breaths = len(breath_times)
    breath_rate_bpm = calculate_breath_rate(duration, breaths)
    apnea_count = count_apnea_events(breath_times)
    leakage = calculate_leakage(flow_data)

    return {
        "duration": duration,
        "breaths": breaths,
        "breath_rate_bpm": breath_rate_bpm,
        "breath_times": breath_times,
        "apnea_count": apnea_count,
        "leakage": leakage
    }


def write_metrics(input_filename, metrics):
    """Writes the metrics dictionary to a JSON file.

    The output file name is derived from the
    input filename by replacing its extension with .json.

    Args:
        input_filename (str): The name of the input file.
        metrics (dict): The computed metrics dictionary.

    Returns:
        dict: The metrics dictionary (for testing purposes).
    """
    import os
    output_filename = os.path.splitext(input_filename)[0] + ".json"
    with open(output_filename, "w") as json_file:
        json.dump(metrics, json_file, indent=4)
    return metrics


def plot_flow_data(flow_data):
    """Plots the time versus volumetric flow.

    Converts flow from m^3/s to L/s and
    plots time on the x-axis and flow on the y-axis.

    Args:
        flow_data (list[tuple]): List of
        (time, flow) tuples, with flow in m^3/s.

    Returns:
        matplotlib.figure.Figure: The created plot figure.
    """
    times = []
    flows_lps = []
    i = 0
    while i < len(flow_data):
        times.append(flow_data[i][0])
        flows_lps.append(flow_data[i][1] * 1000)  # Convert m^3/s to L/s
        i += 1
    fig, ax = plt.subplots()
    ax.plot(times, flows_lps)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Volumetric Flow (L/s)")
    ax.set_title("Time vs. Volumetric Flow")
    return fig


def main():
    """Processes CPAP data and generates output metrics.

    This function executes the full CPAP analysis pipeline, which includes:
    1. Reading raw ADC pressure data from a text file.
    2. Converting ADC values (columns 1 to 6) into pressures (cm-H₂O).
    3. Computing volumetric flow data from the pressure readings.
    4. Calculating CPAP metrics such as breath rate, apnea count, and leakage.
    5. Writing the computed metrics to a JSON file.
    6. Generating and saving a flow plot as an image file.
    7. Displaying a summary message upon completion.

    Args:
        No args

    Returns:
        dict: A dictionary containing the computed CPAP metrics.
    """
    input_filename = "sample_data/patient_01.txt"
    raw_adc_data = read_pressure_data(input_filename)

    pressure_data = adc_to_pressure_conversion(raw_adc_data)

    flow_data = calculate_flow_data(pressure_data)

    metrics = calculate_metrics(flow_data, (10, 10))

    write_metrics(input_filename, metrics)

    fig = plot_flow_data(flow_data)
    fig.savefig("flow_plot_pt_8.png")

    print("Metrics calculated, written\
          to JSON, and plot saved to flow_plot.png.")

    return metrics


if __name__ == "__main__":
    main()
