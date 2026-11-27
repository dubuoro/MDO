"""Humid air and near-ground wind. Scalar or array inputs, SI units.

Equations, assumptions and limits: docs/models/atmosphere.md.
"""

import numpy as np

# U.S. Standard Atmosphere 1976, tables 2-4 (troposphere, up to 11 km).
GAS_CONSTANT_J_KMOLK = 8314.32
MOLAR_MASS_DRY_AIR_KG_KMOL = 28.9644
GRAVITY_MPS2 = 9.80665
SEA_LEVEL_TEMP_K = 288.15
SEA_LEVEL_PRESSURE_PA = 101325.0
LAPSE_RATE_K_PER_M = 0.0065
# CIPM-2007 (Picard et al., Metrologia 45, 2008).
MOLAR_MASS_WATER_KG_KMOL = 18.01528

# TODO_CONFIRMAR (ASSUMPTIONS #21): one-seventh law for open, flat terrain.
WIND_REF_HEIGHT_M = 10.0
WIND_SHEAR_EXPONENT = 1 / 7

_PRESSURE_EXPONENT = (
    GRAVITY_MPS2
    * MOLAR_MASS_DRY_AIR_KG_KMOL
    / (GAS_CONSTANT_J_KMOLK * LAPSE_RATE_K_PER_M)
)
_SEA_LEVEL_DENSITY_KGM3 = (
    SEA_LEVEL_PRESSURE_PA
    * MOLAR_MASS_DRY_AIR_KG_KMOL
    / (GAS_CONSTANT_J_KMOLK * SEA_LEVEL_TEMP_K)
)


def isa_temperature_K(altitude_m):
    return SEA_LEVEL_TEMP_K - LAPSE_RATE_K_PER_M * altitude_m


def isa_pressure_Pa(altitude_m):
    ratio = isa_temperature_K(altitude_m) / SEA_LEVEL_TEMP_K
    return SEA_LEVEL_PRESSURE_PA * ratio**_PRESSURE_EXPONENT


def saturation_vapor_pressure_Pa(temp_K):
    """Over water, Buck (1981)."""
    t = temp_K - 273.15
    return 611.21 * np.exp(17.502 * t / (240.97 + t))


def air_density_kgm3(temp_K, rel_humidity, pressure_Pa):
    """Ideal gas mixture of dry air and water vapour."""
    vapor_Pa = rel_humidity * saturation_vapor_pressure_Pa(temp_K)
    mass = (
        pressure_Pa - vapor_Pa
    ) * MOLAR_MASS_DRY_AIR_KG_KMOL + vapor_Pa * MOLAR_MASS_WATER_KG_KMOL
    return mass / (GAS_CONSTANT_J_KMOLK * temp_K)


def density_altitude_m(density_kgm3):
    """Altitude of the dry standard atmosphere with this density."""
    ratio = (density_kgm3 / _SEA_LEVEL_DENSITY_KGM3) ** (1 / (_PRESSURE_EXPONENT - 1))
    return SEA_LEVEL_TEMP_K / LAPSE_RATE_K_PER_M * (1 - ratio)


def wind_speed_mps(
    ref_speed_mps,
    height_m,
    ref_height_m=WIND_REF_HEIGHT_M,
    exponent=WIND_SHEAR_EXPONENT,
):
    """Power law, for either wind component; the sign is preserved."""
    return ref_speed_mps * (height_m / ref_height_m) ** exponent
