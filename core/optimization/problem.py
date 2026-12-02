"""Constrained NSGA-II over one topology, at L0."""

from dataclasses import dataclass

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import ElementwiseProblem
from pymoo.optimize import minimize

from core.evaluate import Setup, evaluate
from core.optimization.cache import EvaluationCache
from core.optimization.constraints import CONSTRAINTS, violations
from core.optimization.design_space import Mode, design_from, objectives, variables
from core.optimization.repair import Quantization
from core.schemas import AircraftDesign, EvalResult, FidelityLevel, ScenarioSet


@dataclass(frozen=True)
class Point:
    design: AircraftDesign
    result: EvalResult
    objectives: tuple[float, ...]


class _Problem(ElementwiseProblem):
    def __init__(
        self,
        setup: Setup,
        scenarios: ScenarioSet,
        mode: Mode,
        cache: EvaluationCache | None,
        fidelity: FidelityLevel = "L0",
    ):
        _, low, high = zip(*variables(setup, mode), strict=True)
        super().__init__(
            n_var=len(low),
            n_obj=3 if mode == "A" else 2,
            n_ieq_constr=len(CONSTRAINTS),
            xl=np.array(low),
            xu=np.array(high),
        )
        self.setup, self.scenarios, self.mode = setup, scenarios, mode
        self.fidelity = fidelity
        self.run = cache.evaluate if cache else evaluate

    def point(self, x: np.ndarray) -> Point:
        design = design_from(x, self.setup, self.mode)
        result = self.run(design, self.scenarios, self.fidelity, setup=self.setup)
        return Point(design, result, objectives(design, result, self.setup))

    def _evaluate(self, x, out, *args, **kwargs):
        point = self.point(x)
        out["F"] = point.objectives
        out["G"] = violations(point.result)


def optimize(
    setup: Setup,
    scenarios: ScenarioSet,
    *,
    mode: Mode,
    seed: int,
    pop_size: int,
    generations: int,
    cache: EvaluationCache | None = None,
    fidelity: FidelityLevel = "L0",
) -> list[Point]:
    """The feasible Pareto front, sorted by objectives; empty if nothing is feasible."""
    problem = _Problem(setup, scenarios, mode, cache, fidelity)
    algorithm = NSGA2(pop_size=pop_size, repair=Quantization(setup, mode))
    found = minimize(problem, algorithm, ("n_gen", generations), seed=seed)
    if found.X is None:
        return []
    points = [problem.point(x) for x in np.atleast_2d(found.X)]
    return sorted(points, key=lambda point: point.objectives)
