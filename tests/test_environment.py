"""Smoke test of the pinned stack: one tiny real call per library with compiled or model code.

It checks that the versions work together, not that any result is physically right.
"""

import aerosandbox as asb
import jsbsim
import neuralfoil
import numba
import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.optimize import minimize
from pymoo.problems import get_problem


def test_numba_compiles():
    assert numba.njit(lambda x: x.sum())(np.arange(4.0)) == 6.0


def test_neuralfoil_predicts_a_polar_point():
    airfoil = asb.Airfoil("naca4412")
    out = neuralfoil.get_aero_from_airfoil(airfoil, alpha=4.0, Re=3e5)
    assert np.isfinite(np.asarray(out["CL"])).all()


def test_aerosandbox_vlm_and_aerobuildup_run():
    airfoil = asb.Airfoil("naca4412")
    wing = asb.Wing(
        symmetric=True,
        xsecs=[
            asb.WingXSec(xyz_le=[0, 0, 0], chord=0.3, airfoil=airfoil),
            asb.WingXSec(xyz_le=[0, 1, 0], chord=0.3, airfoil=airfoil),
        ],
    )
    airplane = asb.Airplane(wings=[wing])
    op_point = asb.OperatingPoint(velocity=15.0, alpha=4.0)
    for solver in (asb.VortexLatticeMethod, asb.AeroBuildup):
        result = solver(airplane=airplane, op_point=op_point).run()
        assert np.all(np.asarray(result["CL"]) > 0), solver.__name__


def test_pymoo_runs_nsga2():
    result = minimize(get_problem("zdt1"), NSGA2(pop_size=10), ("n_gen", 2), seed=1)
    assert result.F is not None and np.isfinite(result.F).all()


def test_jsbsim_loads():
    assert jsbsim.FGFDMExec(None).get_delta_t() > 0
