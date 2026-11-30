"""Writes the quantized genome back into the population."""

from pymoo.core.repair import Repair

from core.evaluate import Setup
from core.optimization.design_space import Mode, quantize


class Quantization(Repair):
    """So the search, the duplicate elimination and evaluate() see the same point."""

    def __init__(self, setup: Setup, mode: Mode):
        super().__init__()
        self.setup, self.mode = setup, mode

    def _do(self, problem, X, **kwargs):
        return quantize(X, self.setup, self.mode)
