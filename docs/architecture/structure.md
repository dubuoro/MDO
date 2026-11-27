# Directory layout

Target layout, relative to the repository root. Create files when their milestone needs them.

```text
├── main.py                  # CLI (batch), later the UI launcher
├── requirements.txt         # pinned direct dependencies
├── requirements.lock        # full lockfile with hashes
├── pyproject.toml           # pytest and ruff settings
├── .python-version
├── PROJECT_SPECS.md
├── docs/
│   ├── architecture/
│   ├── phases/              # milestones per project phase
│   ├── adrs/                # architecture decision records
│   ├── ASSUMPTIONS.md       # assumptions and TODO_CONFIRMAR
│   ├── DECISIONS.md         # decisions and spec inconsistencies
│   └── models/              # one .md per module: equations, assumptions, limits
├── data/
│   ├── regulations/         # one versioned TOML per edition (e.g. 2027.toml) with a status field
│   ├── airfoils/            # candidate .dat files + metadata (Re_min_valid, validation source)
│   ├── catalog/             # motors, batteries, propellers (APC + bench), servos, materials (E, G, σ_allow); source/date
│   ├── reference_dummy/     # generic aircraft for smoke and regression tests
│   ├── history/             # previous team aircraft data
│   ├── calibration/         # versioned k_factors + priors
│   └── cache/               # SQLite/Parquet: evaluation and aero-base caches
├── benchmarks/              # timing scripts; reports go to docs/benchmarks/
├── core/
│   ├── schemas.py           # frozen Pydantic models
│   ├── catalog.py           # component catalog loading and provenance rules
│   ├── aircraft_data.py     # geometry and model parameters of one aircraft
│   ├── evaluate.py          # runs the stage cascade for one candidate
│   ├── scoring/
│   │   ├── __init__.py      # ScoringRuleset protocol, @register_ruleset
│   │   └── rulesets/sae_regular_<year>.py
│   ├── environment/atmosphere.py
│   ├── geometry/
│   │   ├── parametric.py        # topologies, stagger/gap/decalage, flaps
│   │   ├── landing_gear.py      # tip-back, turnover, clearance
│   │   └── mass_balance_3d.py   # 3D components, CG, inertia, load cases, battery auto-placement
│   ├── aerodynamics/
│   │   ├── airfoil_db.py        # NeuralFoil + 2D polar cache by (airfoil, Re, Ncrit, flap)
│   │   ├── polar.py             # L0 lift slope and parabolic polar
│   │   ├── np_estimate.py       # fast X_np: analytical and coarse VLM backends
│   │   ├── aero_model.py        # single solver (VLM + section stall), drag buildup, 3D CLmax
│   │   ├── aero_database.py     # tables per geometry; level A cache
│   │   ├── stability.py         # neutral point, derivatives, linear modes, hinge, effectiveness
│   │   └── multifidelity.py     # CFD/tunnel deltas (stub)
│   ├── propulsion/
│   │   ├── prop_data.py         # APC / simplified BEMT, J-Ct-Cp + static anchoring
│   │   ├── battery.py           # Thevenin model, sag, temperature
│   │   ├── motor.py             # Kv, R_m, I0, thermal/current limits
│   │   └── powertrain.py        # battery-ESC-motor-propeller coupling
│   ├── structures/
│   │   ├── spar_sizing.py       # spar bending/shear/torsion; mass, EI(y), GJ(y)
│   │   ├── weight_sizing.py     # component buildup + few calibrated factors
│   │   └── aeroelasticity.py    # diagnostic indicator
│   ├── performance/
│   │   ├── takeoff.py           # Numba ground roll, vectorizable over samples
│   │   ├── trim.py              # trim, elevator authority, rotation
│   │   ├── mission.py           # full mission (L2)
│   │   └── mission_lite.py      # minimal mission (L1)
│   ├── robustness/
│   │   ├── uncertainty.py       # priors, common samples, worst-corner diagnostic
│   │   ├── monte_carlo.py       # full propagation on finalists
│   │   └── ballast_table.py
│   ├── simulation/              # M7
│   │   ├── jsbsim_runner.py     # XML generation + stepped execution
│   │   ├── pilot.py             # virtual pilot, gains from the linear model
│   │   └── flight_tests.py      # take-off, crosswind, gust, pulse, landing
│   ├── optimization/
│   │   ├── sensitivity.py       # Morris/Sobol with gating="off"
│   │   ├── design_space.py      # variables, quantization, encode(), F_CUT
│   │   ├── constraints.py       # declarative normalized hard constraints
│   │   ├── problem.py           # pymoo problem per topology; objective modes A/B
│   │   ├── repair.py            # quantization repair
│   │   ├── refine.py            # post-Pareto single-objective refinement
│   │   ├── diagnostics.py       # optimizer telemetry
│   │   ├── surrogate.py         # M6, optional
│   │   ├── saea_engine.py       # M6, optional
│   │   ├── parallel.py          # spawn-safe process pool
│   │   └── cache.py             # SQLite WAL, two levels, versioned hash
│   ├── telemetry/               # M9
│   │   ├── ingestor.py          # ESP32 log reading/filtering
│   │   └── calibrator.py        # Bayesian k_factor calibration
│   └── exporters/
│       ├── export_manager.py    # JSBSim XML, AVL, OpenVSP, CSV
│       └── report_builder.py
├── validation/
│   ├── reference_aircraft/      # previous team aircraft, real data
│   └── cases/
├── tests/                       # unit tests per module, including scoring golden tests
└── ui/                          # from M8: workspace.py, tab_{setup,optimizer,viewer_3d,simulator,telemetry}.py
```

The spec calls the regulation folder `data/regulamento/`; it is renamed to `data/regulations/` because the project is in English (see `docs/DECISIONS.md`).
