"""Acceptance tests of the atmosphere model against independent references."""

import aerosandbox as asb
import numpy as np
import pytest
from pydantic import ValidationError

from core.environment.atmosphere import (
    air_density_kgm3,
    density_altitude_m,
    isa_pressure_Pa,
    isa_temperature_K,
    saturation_vapor_pressure_Pa,
    wind_speed_mps,
)
from core.schemas import Scenario


def cipm_saturation_pressure_Pa(temp_K):
    """CIPM-2007, eq. A1.1 (Picard et al., Metrologia 45, 2008)."""
    return np.exp(
        1.2378847e-5 * temp_K**2
        - 1.9121316e-2 * temp_K
        + 33.93711047
        - 6.3431645e3 / temp_K
    )


def cipm_density_kgm3(temp_K, rel_humidity, pressure_Pa):
    """CIPM-2007 moist air density, 400 ppm CO2: eq. A1.2-A1.4 and 5b."""
    t = temp_K - 273.15
    enhancement = 1.00062 + 3.14e-8 * pressure_Pa + 5.6e-7 * t**2
    xv = rel_humidity * enhancement * cipm_saturation_pressure_Pa(temp_K) / pressure_Pa
    ratio = pressure_Pa / temp_K
    compressibility = (
        1
        - ratio
        * (
            1.58123e-6
            - 2.9331e-8 * t
            + 1.1043e-10 * t**2
            + (5.707e-6 - 2.051e-8 * t) * xv
            + (1.9898e-4 - 2.376e-6 * t) * xv**2
        )
        + ratio**2 * (1.83e-11 - 0.765e-8 * xv**2)
    )
    return 3.483740e-3 * ratio / compressibility * (1 - 0.3780 * xv)


# US Standard Atmosphere 1976, tabulated at geopotential altitude.
@pytest.mark.parametrize(
    "altitude_m, temp_K, pressure_Pa, density_kgm3",
    [
        (0.0, 288.15, 101325.0, 1.2250),
        (1000.0, 281.65, 89874.6, 1.1116),
        (2000.0, 275.15, 79495.2, 1.0065),
    ],
)
def test_standard_atmosphere_table(altitude_m, temp_K, pressure_Pa, density_kgm3):
    assert isa_temperature_K(altitude_m) == pytest.approx(temp_K)
    assert isa_pressure_Pa(altitude_m) == pytest.approx(pressure_Pa, rel=1e-5)
    density = air_density_kgm3(temp_K, 0.0, isa_pressure_Pa(altitude_m))
    assert density == pytest.approx(density_kgm3, rel=1e-4)


def test_pressure_matches_aerosandbox_isa_at_field_altitude():
    reference = asb.Atmosphere(altitude=600.0, method="isa").pressure()
    assert isa_pressure_Pa(600.0) == pytest.approx(float(reference), rel=1e-4)


@pytest.mark.parametrize("temp_degC", [0.0, 15.0, 20.0, 27.0, 34.0, 45.0])
def test_saturation_pressure_matches_cipm(temp_degC):
    temp_K = temp_degC + 273.15
    assert saturation_vapor_pressure_Pa(temp_K) == pytest.approx(
        cipm_saturation_pressure_Pa(temp_K), rel=3e-3
    )


# Inside the CIPM-2007 range: 15-27 degC, 600-1100 hPa.
@pytest.mark.parametrize("temp_degC", [15.0, 20.0, 27.0])
@pytest.mark.parametrize("rel_humidity", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("pressure_Pa", [94322.0, 101325.0])
def test_moist_density_matches_cipm(temp_degC, rel_humidity, pressure_Pa):
    temp_K = temp_degC + 273.15
    assert air_density_kgm3(temp_K, rel_humidity, pressure_Pa) == pytest.approx(
        cipm_density_kgm3(temp_K, rel_humidity, pressure_Pa), rel=1e-3
    )


def test_density_falls_with_humidity_temperature_and_altitude():
    humidity = air_density_kgm3(307.15, np.linspace(0, 1, 5), 94322.0)
    temperature = air_density_kgm3(np.linspace(280, 315, 5), 0.5, 94322.0)
    pressure = isa_pressure_Pa(np.linspace(0, 2000, 5))
    for series in (humidity, temperature, pressure):
        assert np.all(np.diff(series) < 0)


def test_density_altitude_inverts_the_standard_atmosphere():
    altitude_m = np.array([-200.0, 0.0, 600.0, 2000.0])
    density = air_density_kgm3(
        isa_temperature_K(altitude_m), 0.0, isa_pressure_Pa(altitude_m)
    )
    np.testing.assert_allclose(density_altitude_m(density), altitude_m, atol=1e-6)


def test_hot_humid_day_raises_density_altitude():
    scenario = Scenario(name="hot", temp_degC=34, rel_humidity_pct=75, altitude_m=600)
    density = air_density_kgm3(
        scenario.temp_K, scenario.rel_humidity, isa_pressure_Pa(scenario.altitude_m)
    )
    assert density_altitude_m(density) > 1300.0


def test_wind_follows_the_power_law_for_head_and_cross_components():
    assert wind_speed_mps(5.0, 10.0) == pytest.approx(5.0)
    assert wind_speed_mps(5.0, 1.0) == pytest.approx(3.59843, abs=1e-5)
    np.testing.assert_allclose(
        wind_speed_mps(np.array([-5.0, 0.0]), 1.0), [-3.59843, 0.0], atol=1e-5
    )
    assert wind_speed_mps(5.0, 0.0) == 0.0
    assert wind_speed_mps(5.0, 20.0, ref_height_m=2.0, exponent=0.5) == pytest.approx(
        5.0 * 10**0.5
    )


def test_scenario_carries_crosswind_and_stays_in_the_troposphere():
    data = {"name": "a", "temp_K": 290.0, "rel_humidity": 0.5, "altitude_m": 600.0}
    assert Scenario(**data).crosswind_mps == 0.0
    assert Scenario(**data, crosswind_mps=-3.0).crosswind_mps == -3.0
    with pytest.raises(ValidationError):
        Scenario(**{**data, "altitude_m": 11001.0})
