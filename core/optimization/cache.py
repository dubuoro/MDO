"""Level B cache: full evaluations in SQLite, keyed by everything that sets them.

Only raw constraint values and limits are stored; violations are computed on read.
One process writes (workers, from M5a, return their results to it).
"""

import hashlib
import json
import sqlite3
from dataclasses import fields
from pathlib import Path

from core.evaluate import Setup, evaluate
from core.optimization.constraints import constraint_results
from core.schemas import AircraftDesign, EvalResult, FidelityLevel, ScenarioSet

# Setup fields already identified by `versions`; every other one is an option.
_VERSIONED = {
    "data",
    "regulation",
    "mass_model",
    "ruleset",
    "versions",
    "aero_cache",
    "catalog",
    "catalog_dir",
    "reference",
    "prop_tables",
}


def cache_key(
    design: AircraftDesign,
    scenarios: ScenarioSet,
    fidelity: FidelityLevel,
    setup: Setup,
) -> str:
    """`versions` covers code, libraries, catalog, regulation, ruleset, k_factors
    and aircraft data."""
    options = {
        field.name: getattr(setup, field.name)
        for field in fields(setup)
        if field.name not in _VERSIONED
    }
    content = (
        design.model_dump_json(),
        scenarios.model_dump_json(),
        fidelity,
        setup.versions.model_dump_json(),
        json.dumps(options, sort_keys=True),
    )
    return hashlib.sha256(json.dumps(content).encode()).hexdigest()


def _raw(result: EvalResult) -> str:
    return result.model_dump_json(exclude={"constraints": {"__all__": {"violation"}}})


def _read(text: str) -> EvalResult:
    stored = json.loads(text)
    raw = {c["name"]: (c["value"], c["limit"]) for c in stored["constraints"]}
    stored["constraints"] = constraint_results(raw)
    return EvalResult.model_validate(stored)


class EvaluationCache:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, autocommit=True)
        self._db.execute("PRAGMA journal_mode=WAL")
        # A crash may lose the last entries, never corrupt the file.
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS evaluations "
            "(key TEXT PRIMARY KEY, result TEXT NOT NULL)"
        )
        self.hits = self.misses = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._db.close()

    def evaluate(
        self,
        design: AircraftDesign,
        scenarios: ScenarioSet,
        fidelity: FidelityLevel,
        *,
        setup: Setup,
    ) -> EvalResult:
        """core.evaluate.evaluate, computed once per key."""
        key = cache_key(design, scenarios, fidelity, setup)
        row = self._db.execute(
            "SELECT result FROM evaluations WHERE key = ?", (key,)
        ).fetchone()
        if row:
            self.hits += 1
            return _read(row[0])
        self.misses += 1
        result = evaluate(design, scenarios, fidelity, setup=setup)
        self._db.execute(
            "INSERT OR REPLACE INTO evaluations VALUES (?, ?)", (key, _raw(result))
        )
        return result
