# Simulation, Digital Twin and CFD

All post-MVP, except static bench tests, which start in M3.

## JSBSim (M7)

- Validates finalists; not the loop solver. At M7 start, decide JSBSim vs. an own 6-DOF on the same aero tables (integration effort vs. fidelity in take-off, crosswind, gust) and record it.
- XML generated dynamically: masses, full inertia tensor (Ixx, Iyy, Izz, Ixz), aero tables from `aero_database.py`, gear model. Follow the verified axis convention ([data-model](data-model.md)).
- JSBSim does not couple battery and propeller: step in Python, compute thrust/torque with `powertrain.py` and inject as external force.
- Time step 1/240 s (1/400 s if needed; 120 Hz tends to bounce the light gear). Convergence test dt vs. dt/2 on `S_TO`; record the step.
- `pilot.py`: no fixed gains. From each candidate's linear model, `K_δ = q S c̄ Cm_δe / I_yy` (analogous for roll `Cl_δa / I_xx` and yaw `Cn_δr / I_zz`); pitch loop by pole placement (ω_n, ζ), scheduled with q.
- Take-off rotation is a servo-rate-limited elevator ramp, not pure PID.
- Before failing for oscillation/saturation, rerun with gains × 0.5; if it passes, report `controller_limited`, not `aircraft_failed`.
- `flight_tests.py`: crosswind roll, rotation, initial climb, side gust, elevator/rudder pulse, approach/landing without porpoising, stall.
- Compare `S_TO`, lift-off speed and dynamic modes with `takeoff.py` and `stability.py`; discrepancy above a configurable limit is a model alert.
- Cold/dense: check peak current, power limit and voltage sag with `R_int(T)`.
- Validate the pilot on `reference_dummy` first.

## Telemetry and Digital Twin (M9)

**Test campaign (plan before flying):** component and aircraft weighing, CG in more than one load condition; bifilar/trifilar pendulum for inertia; static thrust bench (thrust, current, voltage, rpm; from M3); static stiffness test of wing and tail boom (also calibrates the spar factor); Pitot calibration; ground roll tests (μ) and polar flights.

**Instrumentation:** ESP32 + Pitot, IMU, barometer, INA226, RPM, servo PWM, optional GPS. Every log carries time sync and metadata (weight, CG, configuration).

**Processing:**
- Butterworth/Kalman filtering and segment detection.
- Bayesian calibration with the priors from `uncertainty.py` (`emcee`/`scipy.optimize`, regularized), reporting posterior uncertainty. Parameters: CD0, k, effective CLmax, μ, `R_int`, propeller efficiency, dynamic thrust correction.
- Output: versioned, hashed `data/calibration/kfactors_<date>.json`, which invalidates both cache levels.
- Predicted vs. measured report per flight.

## CFD multi-fidelity (M10, stub)

`multifidelity.py` is only an interface (`delta_table`: corrections on CL, CD, Cm). Low-Re CFD with transition costs much for little confidence; flight, bench and tunnel data come first. Any future CFD uses bridge functions/Kriging on the deltas.
