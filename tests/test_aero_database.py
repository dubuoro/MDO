"""Level A cache and the L1 evaluation."""

import dataclasses

from test_evaluate import REFERENCE, SCENARIOS, SETUP

from core.aerodynamics.aero_database import AeroCache
from core.aerodynamics.aero_model import AeroFailure
from core.evaluate import evaluate

DESIGN = REFERENCE.design


def test_base_ignores_mass_payload_and_vertical_tail(tmp_path):
    cache = AeroCache()
    first = cache.base(DESIGN)
    other = DESIGN.model_copy(update={"payload_kg": 7.0, "vtail_area_m2": 0.2})
    assert cache.base(other) is first
    assert (cache.hits, cache.misses) == (1, 1)
    cache.base(DESIGN.model_copy(update={"span_m": 2.1}))
    assert cache.misses == 2


def test_persistent_cache_reloads_the_same_base(tmp_path):
    path = tmp_path / "aero.sqlite"
    first = AeroCache(path).base(DESIGN)
    reloaded = AeroCache(path)
    assert reloaded.base(DESIGN) == first and reloaded.misses == 0


def test_cl_max_follows_reynolds_number():
    base = AeroCache().base(DESIGN)
    assert base.cl_max_at(16.0, 1.225, 288.15) > base.cl_max_at(8.0, 1.225, 288.15)
    # Thinner air at the same speed is the same as a lower speed at sea level.
    assert (
        abs(base.cl_max_at(12.0, 1.0, 288.15) - base.cl_max_at(9.8, 1.225, 288.15))
        < 0.01
    )


def test_l1_evaluation_uses_the_section_stall_clmax():
    setup = dataclasses.replace(SETUP, aero_cache=AeroCache())
    open_design = DESIGN.model_copy(update={"payload_kg": None})
    l0 = evaluate(open_design, SCENARIOS, "L0", setup=setup)
    l1 = evaluate(open_design, SCENARIOS, "L1", setup=setup)
    assert l0.resolved.clmax is None and l1.fidelity_level == "L1"
    assert 1.5 < l1.resolved.clmax < 2.6
    assert l1.resolved.mtow_kg != l0.resolved.mtow_kg
    assert setup.aero_cache.misses == 1
    evaluate(open_design, SCENARIOS, "L1", setup=setup)  # same geometry: a hit
    assert setup.aero_cache.misses == 1


def test_solver_failure_is_a_hard_constraint_not_an_exception():
    class Failing(AeroCache):
        def base(self, design):
            raise AeroFailure("test")

    setup = dataclasses.replace(SETUP, aero_cache=Failing())
    result = evaluate(DESIGN, SCENARIOS, "L1", setup=setup)
    solver = next(c for c in result.constraints if c.name == "aero_solver")
    assert solver.violation > 0 and result.resolved is None and result.cut_stage == "1"
