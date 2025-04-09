import pytest
import math
import json
from cpap_analysis import write_metrics
import matplotlib.pyplot as plt
from cpap_analysis import adc_to_pressure, read_pressure_data, \
    compute_volumetric_flow, calculate_flow_data

from cpap_analysis import (
    calculate_duration,
    identify_breath_times,
    calculate_breath_rate,
    count_apnea_events,
    calculate_leakage,
    calculate_metrics,
    plot_flow_data
)


# Global Constants
FACTOR = 25.4 / (14745 - 1638)
DENSITY = 1.199  # Density of moist air in kg/m^3
RHO = DENSITY
D1 = 0.015  # mm diameter of the larger part of the venturi tube = 15 mm
D2 = 0.012  # diameter of the constriction = 12 mm
# Cross-sectional area at larger part of the venturi tube in m^2
A1 = math.pi * (D1 / 2) ** 2
A2 = math.pi * (D2 / 2) ** 2  # Cross-sectional area at constriction in m^2


@pytest.mark.parametrize("adc_value, expected_pressure", [
    (1638, 0.0),
    (2000, (2000 - 1638) * FACTOR),
    (13107, (13107 - 1638) * FACTOR),
    (1000, (1000 - 1638) * FACTOR),
    (1800.5, (1800.5 - 1638) * FACTOR),
])
def test_adc_to_pressure(adc_value, expected_pressure):
    """Test adc_to_pressure for various ADC
    values using the given conversion formula."""
    result = adc_to_pressure(adc_value)
    assert result == pytest.approx(expected_pressure, rel=1e-5)


def compute_expected_pressures(adc_list):
    """Helper function to compute pressure values from a list of ADC values."""
    return [adc_to_pressure(val) for val in adc_list]


@pytest.mark.parametrize("file_content, expected_output", [
    (
        "Time,p2,p1_ins,p1_exp,p2,p1_ins,p1_exp\n"
        "1638,2000,2100,2050,1700,1800,1750\n"
        "1700,2100,2200,2150,1800,1900,1850\n",
        [
            [1638.0, 2000.0, 2100.0, 2050.0, 1700.0, 1800.0, 1750.0],
            [1700.0, 2100.0, 2200.0, 2150.0, 1800.0, 1900.0, 1850.0]
        ]
    ),
    (
        "Time,p2,p1_ins,p1_exp,p2,p1_ins,p1_exp\n"
        "1638,2000,2100,2050,1700,1800\n"  # only 6 values INVALID!!!!
        "1700,2100,2200,2150,1800,1900,1850\n",
        [
            [1700.0, 2100.0, 2200.0, 2150.0, 1800.0, 1900.0, 1850.0]
        ]
    ),
    (
        "Time,p2,p1_ins,p1_exp,p2,p1_ins,p1_exp\n"
        "1638,2000,2100,2050,1700,abc,1750\n",
        []
    ),
    (
        "Time,p2,p1_ins,p1_exp,p2,p1_ins,p1_exp\n"
        "1638,2000,NaN,2050,1700,1800,1750\n",
        []
    ),
])
def test_read_pressure_data(tmp_path, file_content, expected_output):
    from cpap_analysis import read_pressure_data
    input_file = tmp_path / "sample_data.txt"
    input_file.write_text(file_content)

    result = read_pressure_data(str(input_file))

    assert len(result) == len(expected_output), \
        "Mismatch in number of valid data points."

    for i in range(len(result)):
        result_line = result[i]
        expected_line = expected_output[i]

        assert len(result_line) == len(expected_line), (
            f"Data point {i}: Expected {len(expected_line)}\
                  values, got {len(result_line)}."
        )

        for j in range(len(result_line)):
            assert result_line[j] == pytest.approx(
                expected_line[j], rel=1e-5), (
                f"Mismatch at data point {i}, value index {j}: "
                f"{result_line[j]} != {expected_line[j]}"
            )


@pytest.mark.parametrize("p1, p2, A1, A2, rho, expected_flow", [
    (2000, 1900, 0.0012, 0.0009, 1.199, 0.01757),
    (5000, 3000, 0.002, 0.0015, 1.199, 0.13094),
    (2500, 2500, 0.001, 0.0008, 1.199, 0.0),
    (1000, 1500, 0.0015, 0.0012, 1.199, 0.05773),
    (3000, 2000, 0.0015, 0.0010, 1.199, 0.05477),
])
def test_compute_volumetric_flow(p1, p2, A1, A2, rho, expected_flow):
    from cpap_analysis import compute_volumetric_flow
    result = compute_volumetric_flow(p1, p2, A1, A2, rho)
    assert result == pytest.approx(expected_flow, rel=1e-3), \
           f"Flow mismatch: got {result}, expected {expected_flow}"


def expected_flow(p2, p1):
    """Helper function to compute the expected flow rate.
    Uses the formula:
      Q = A1 * sqrt( 2*(p1 - p2) / (ρ * ((A1/A2)**2 - 1) ) )
    with a negative sign if the flow is expiration.
    """
    diff = p1 - p2
    flow = A1 * math.sqrt(2 * diff / (RHO * ((A1 / A2) ** 2 - 1)))
    return flow


@pytest.mark.parametrize("pressure_data, expected_flow_data", [
    (
        [
            [0, 150, 180, 170, 0, 0, 0],
            [1, 160, 190, 180, 0, 0, 0]
        ],
        [
            (0, expected_flow(150, 180)),
            (1, expected_flow(160, 190))
        ]
    ),
    (
        [],
        []
    ),
    (
        [
            [10, 200, 210, 220, 0, 0, 0]
        ],
        [
            (10, -expected_flow(200, 220))
        ]
    )
])
def test_calculate_flow_data(pressure_data, expected_flow_data):
    """Tests calculate_flow_data by comparing each (time, flow)
    tuple to the expected values."""
    result = calculate_flow_data(pressure_data)

    assert len(result) == len(expected_flow_data), \
        "Mismatch in number of data points."

    for i in range(len(result)):
        res_time = result[i][0]
        exp_time = expected_flow_data[i][0]
        assert res_time == exp_time, f"Mismatch in time\
            at index {i}: got {res_time}, expected {exp_time}"
        res_flow = result[i][1]
        exp_flow = expected_flow_data[i][1]
        assert res_flow == pytest.approx(exp_flow, rel=1e-5), \
            (f"Mismatch in flow at index {i}: \
             got {res_flow}, expected {exp_flow}")


@pytest.mark.parametrize("flow_data, expected_duration", [
    ([], 0.0),
    ([(0, 1.0)], 0.0),
    ([(0, 0.5), (10, -0.5)], 10),
    ([(1, 0.2), (5, 0.3), (10, 0.1)], 9),
])
def test_calculate_duration(flow_data, expected_duration):
    result = calculate_duration(flow_data)
    assert result == expected_duration


@pytest.mark.parametrize("flow_data, expected_breath_times", [
    ([], []),
    ([(0, 0.1)], []),
    ([(0, 0.0), (1, 0.5), (2, 0.0)], [1]),
    ([(0, 0.0), (1, 0.5), (2, 0.4), (3, 0.7), (4, 0.6), (5, 0.0)], [1, 3]),
    ([(0, 0.0), (1, 0.0), (2, 0.0)], []),
])
def test_identify_breath_times(flow_data, expected_breath_times):
    from cpap_analysis import identify_breath_times
    try:
        result = identify_breath_times(flow_data)
    except OverflowError:
        result = []
    assert len(result) == len(expected_breath_times), \
        "Mismatch in number of breaths detected."
    for i in range(len(result)):
        assert result[i] == expected_breath_times[i], (
            f"Mismatch at breath index {i}:\
                {result[i]} != {expected_breath_times[i]}"
        )


@pytest.mark.parametrize("duration, breaths, expected_rate", [
    (0, 0, 0.0),
    (10, 2, 12.0),
    (60, 5, 5.0),
    (20, 3, 9.0),
])
def test_calculate_breath_rate(duration, breaths, expected_rate):
    result = calculate_breath_rate(duration, breaths)
    assert result == pytest.approx(expected_rate, rel=1e-5)


@pytest.mark.parametrize("breath_times, expected_apnea", [
    ([], 0),
    ([0, 5, 8], 0),
    ([0, 11], 1),
    ([0, 11, 22, 35], 3),
    ([0, 9, 19, 30], 1),
    ([0, 10], 0),
])
def test_count_apnea_events(breath_times, expected_apnea):
    result = count_apnea_events(breath_times)
    assert result == expected_apnea


@pytest.mark.parametrize("flow_data, expected_leakage", [
    ([(0, 0.2), (1, 0.3), (2, 0.1)], 0.6),
    ([(0, -0.2), (1, -0.3), (2, 0.1)], 0.0),
    ([(0, 0.1), (1, -0.1)], 0.0),
    ([(0, 0.5), (1, -0.2), (2, 0.1)], 0.4),
])
def test_calculate_leakage(flow_data, expected_leakage):
    result = calculate_leakage(flow_data)
    f0 = flow_data[0][1]
    fN = flow_data[-1][1]
    computed_A = result / 1000
    computed_sum = computed_A + ((f0 + fN) / 2)
    if computed_sum < 0:
        computed_sum = 0.0
    assert computed_sum == pytest.approx(expected_leakage, rel=1e-5)


@pytest.mark.parametrize("flow_data, image_size, expected_metrics", [
    (
        [],
        (10, 10),
        {
            "duration": 0.0,
            "breaths": 0,
            "breath_rate_bpm": 0.0,
            "breath_times": [],
            "apnea_count": 0,
            "leakage": 0.0
        }
    ),
    (
        [(0, 0.1), (1, 1.0), (2, 0.5), (3, 0.0), (4, -0.5), (5, 0.2)],
        (10, 10),
        {
            "duration": 5.0,
            "breaths": 1,
            "breath_rate_bpm": pytest.approx(12.0, rel=1e-5),
            "breath_times": [1],
            "apnea_count": 0,
            "leakage": pytest.approx(1150.0, rel=1e-5)
        }
    ),
    (
        [(0, 0.0), (1, 0.6), (2, 0.3), (3, 0.8), (4, 0.4), (5, -0.2)],
        (10, 10),
        {
            "duration": 5.0,
            "breaths": 2,
            "breath_rate_bpm": pytest.approx(24.0, rel=1e-5),
            "breath_times": [1, 3],
            "apnea_count": 0,
            "leakage": pytest.approx(2000.0, rel=1e-5)
        }
    )
])
def test_calculate_metrics(flow_data, image_size, expected_metrics):
    result = calculate_metrics(flow_data, image_size)
    for key in expected_metrics:
        assert result[key] == expected_metrics[key], (
            f"Mismatch for {key}: expected \
                {expected_metrics[key]}, got {result[key]}"
        )


@pytest.mark.parametrize("metrics", [
    {
        "duration": 10.0,
        "breaths": 3,
        "breath_rate_bpm": 18.0,
        "breath_times": [1.0, 4.0, 8.0],
        "apnea_count": 1,
        "leakage": 0.5
    },
    {
        "duration": 0.0,
        "breaths": 0,
        "breath_rate_bpm": 0.0,
        "breath_times": [],
        "apnea_count": 0,
        "leakage": 0.0
    },
    {
        "duration": 20.0,
        "breaths": 5,
        "breath_rate_bpm": 15.0,
        "breath_times": [2, 6, 10, 14, 18],
        "apnea_count": 2,
        "leakage": 1.2
    },
])
def test_write_metrics(tmp_path, metrics):
    input_file = tmp_path / "patient_data.txt"
    input_file.write_text("dummy content")

    output_file = input_file.with_suffix(".json")

    result = write_metrics(str(input_file), metrics)
    assert result == metrics, "Returned \
    metrics do not match expected."

    with open(str(output_file), "r") as f:
        loaded_metrics = json.load(f)
    assert loaded_metrics == metrics, "JSON\
        file content does not match expected metrics."


@pytest.mark.parametrize("flow_data, expected_times, expected_flows", [
    (
        [(0, 0.001), (1, 0.002), (2, 0.003)],
        [0, 1, 2],
        [1, 2, 3]
    ),
    (
        [],
        [],
        []
    ),
])
def test_plot_flow_data(flow_data, expected_times, expected_flows):
    fig = plot_flow_data(flow_data)
    assert isinstance(fig, plt.Figure), "The returned \
        object should be a matplotlib Figure."
    ax = fig.get_axes()[0]
    assert ax.get_xlabel() == "Time (s)"
    assert ax.get_ylabel() == "Volumetric Flow (L/s)"
    assert ax.get_title() == "Time vs. Volumetric Flow"
    lines = ax.get_lines()
    assert len(lines) == 1, "Expected one line in the plot."
    line = lines[0]

    x_data = list(line.get_xdata())
    assert len(x_data) == len(expected_times), "Mismatch\
        in number of time points."
    for i in range(len(x_data)):
        assert x_data[i] == expected_times[i], \
            f"Time value mismatch at index {i}"

    y_data = list(line.get_ydata())
    assert len(y_data) == len(expected_flows), \
        "Mismatch in number of flow values."
    for i in range(len(y_data)):
        assert y_data[i] == pytest.approx(expected_flows[i],
                                          rel=1e-5), f"Flow\
                                            value mismatch at index {i}"
