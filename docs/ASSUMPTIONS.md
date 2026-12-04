# Assumptions and open items

Every `TODO_CONFIRM` in code or data gets a row here. A row closes when the value has a cited source.

| # | Open item | Provisional value | Needed by |
|---|---|---|---|
| 1 | Target edition (2026 or 2027) and whether its regulation is published | edition 2027 (engineer, 2026-11-26), regulation not published; `status: "provisional"` | M0 |
| 2 | Flight score formula and zero-score conditions | formula and constants from the 2026 regulation, Rev02 §7.2 and §7.7 (`data/regulations/2027.toml`) | M0 |
| 3 | Runway, power/current, dimension and weight limits | 2026 values in `data/regulations/2027.toml` `[limits]`: span ≤ 4.0 m, power ≤ 600 W, MTOW ≤ 20 kg, payload ≥ 5 kg, 0.9 m obstacle at 55 m (Rev02 §7.2, §7.6, §7.8, §10.2.1) | M1 |
| 4 | Mission format (laps, time, legs, `N_laps`), landing distance and approach speed (`k_app`) | time and path partly answered by #48; laps, landing distance and `k_app` still open | M3 |
| 5 | Field altitude, temperature, humidity | altitude about 600 m, São José dos Campos (engineer, 2026-11-26); temperature and humidity examples: 18 °C / 50%, 34 °C / 75% | M1 |
| 6 | Historical weights and flights (`N_hist`) | `uncalibrated`; component estimates for the 2026 aircraft in `data/history/2026.toml`, a weighed breakdown is still missing | M4 |
| 7 | Available test equipment (thrust bench, pendulum, Pitot, GPS, stiffness rig) | — | M3 |
| 8 | Gear ranges and SM envelope | tip-back 12–16°, turnover < 55°, SM 6–15% nominal, 3–20% other load cases; M1 imposes 9% (spec range 6–15%, team 5–12%) | M1 |
| 9 | CPU and operating system | **Closed 2026-11-26:** Intel i7-7700HQ (4 cores, 8 threads), 16 GB, Windows 11; timings in `docs/benchmarks/m0-library-timings.md` | M0 |
| 10 | Real motor/propeller/battery/servo/material data (files and versions) | team's motors, propellers and servos in `data/catalog/` (2026-11-26); batteries synthetic; materials pending (M4) | M3 |
| 11 | Static stiffness test results (EI, GJ) | nominal from `spar_sizing`, ±50% prior | M9 |
| 12 | Worst-corner values (CLmax, thrust, μ, mass tolerance) | — | M5b |
| 13 | Objective mode A or B | **Closed 2026-11-30:** mode B (D007), to be revisited at M5a | end of M1 |
| 14 | Reduced MC `N_loop` and quantile q | 64, P90 | M3 |
| 15 | `n_max`, safety factor, landing sink rate, admissible materials | — | M4 |
| 16 | Flaps allowed? Deflection and size limits | — | M2 |
| 17 | `np_err_tol`, minimum mode damping, spiral time-to-double | `np_err_tol` closed in #37; damping and spiral limits in #39 | M2 |
| 18 | `Re_min_valid` per airfoil (sourced), usable battery discharge fraction | — | M2 / M3 |
| 19 | JSBSim axis convention, structural frame, sign of Ixz | — | M7 |
| 20 | Python version (not stated in the spec) | **Closed 2026-11-26:** 3.13 (`.python-version`); the pinned stack installs and passes `tests/test_environment.py` on Windows | M0 |
| 21 | Wind measurement height and near-ground profile at the field | power law, `z_ref` = 10 m, exponent 1/7 (secondary sources for open, flat terrain) | M3 |
| 22 | MN7005 KV230 datasheet values and continuous current and power limits | retailer figures; no continuous limits | M3 |
| 23 | Which APC variant the team owns (E, WE or thin) | E for all five sizes | M3 |
| 24 | Falcon propeller thrust and power data | none: not usable in propulsion until bench tested; the APC model of `core/propulsion` carries the static anchor `K_STATIC` (#47) | M3 |
| 25 | Propulsion battery packs: capacity, C rating, mass, internal resistance | synthetic 6S and 4S 5000 mAh 30C | M3 |
| 26 | Servo revision (Savox with or without "+") and unconfirmed ratings (MG995, DS-843MG, QY3225MG) | values as flagged in `data/catalog/servos.toml` | M4 |
| 27 | Conflicts and gaps in the 2026 aircraft data: empty mass (3.28 vs 3.761 kg; 3.761 used), CD0 (0.052 vs 0.16), horizontal tail area (0.27 vs 0.242 m²), electrical mass (1.278 vs 1.447 kg, no propeller), thrust reference density (1.1081 kg/m³ assumed), telemetry flight mass, loaded mass of about 9 kg (not weighed) | values and flags in `data/history/2026.toml` | M1 |
| 28 | Maximum transport section length and the mass of wing joints | not modelled: long spans are optimistic | M4 |
| 29 | Take-off method factors: lift-off 1.1 and transition 1.15 times stall speed, load factor 1.19, transition lift 0.824 of CLmax, 1 s rotation | values of the 2026 performance report (pp. 17–20) | M3 |
| 30 | Take-off runway margin and minimum tail volumes | margin 5 %; vertical ≥ 0.07 (0.045 handled badly in flight, 0.075 well; engineer, 2026-11-26); horizontal ≥ 0.647 (tail flown in 2026, as the team reports it; its requirement allows 0.35, but nothing checks trim or rotation before M4; engineer, 2026-11-26) | M1 |
| 31 | Search ranges of the design variables | span 1.0 m to the regulation limit, root chord 0.30–0.70 m, taper ratio 0.4–1.0, rectangular fraction 0–1, horizontal tail 0.05–0.60 m², vertical tail 0.02–0.40 m², tail arm 0.8–2.0 m; payload (mode A) between the regulation minimum payload and mass limit. The best-score end of the mode B fronts lies inside them, except that the taper floor (standing in for a tip-stall check) and the zero rectangular fraction can be reached; heavy mode A designs also reach the root chord and tail arm ceilings | M1 |
| 32 | Quantization step of each design variable | span and tail arm 0.005 m, root chord 0.0025 m, taper ratio 0.005, rectangular fraction 0.01, tail areas 0.001 m², payload 0.01 kg; about the smallest change a builder would make | M1 |
| 33 | Ballast table axes and humidity | field pressure altitude 400, 600, 800 m; 15–40 °C in steps of 5; headwind 0, 2, 4 m/s at 10 m; relative humidity 75 % | M1 |
| 34 | Priors on the take-off model: CLmax, CD0, thrust, friction, mass tolerance, wind | provisional, no source: uniform multipliers of half-width 10 %, 15 %, 10 %, 25 %, 3 % and (full set only) 50 % | M3 |
| 35 | Monte Carlo set sizes, ballast percentile and reduced-vs-full tolerance | reduced 64 samples (#14), full 1024 Sobol samples, ballast P95, loop quantile P90, reduced may be at most 5 % below the full quantile | M5b |
| 36 | Wing and tail airfoils and the NeuralFoil settings | wing Selig 1223 (engineer, 2026-12-02: "start with the Selig 1223"), coordinates from the AeroSandbox database; tail NACA 0012; `n_crit` 7; "medium" model; the team's real airfoils are not known | M2 |
| 37 | `np_err_tol`: error of the analytical neutral point against the VLM | 0.06 of the MAC: the largest of 10 monoplanes (0.055) differing in span, chords, taper and tail, L1 minus L0 (`tests/test_aero_model.py`); not yet compared with AVL | M2 |
| 38 | Speed at which the L1 take-off reads CLmax, and the aero base speed grid | CLmax at 12 m/s at sea-level air (lift-off of the reference aircraft), base grid 8, 12 and 16 m/s; no iteration on the lift-off speed | M2 |
| 39 | Linear-mode inputs of `core/aerodynamics/stability.py` | fin aspect ratio 2.0 (not a design variable, no team record); minimum zeta 0.3 short period and 0.1 Dutch roll, spiral time-to-double at least 12 s (builder's provisional values, no source; the module reports and never judges); demo radii of gyration 0.25, 0.30, 0.40 of the span (demo command only, not a mass model, inertia is an input per D009) | M2, M4 |
| 40 | Tolerance for swapping AeroBuildup in for the VLM on monoplanes | none: measured on the reference aircraft, AeroBuildup minus VLM is +18 % in CL_alpha, -3.3 deg in zero-lift alpha and +0.27 MAC in neutral point (against `np_err_tol` 0.06), so no swap; `tests/test_aero_consistency.py` pins the gap at 25 %, 4 deg and 0.30 MAC | M2 |
| 41 | Lower-wing airfoil of the biplane (`TODO_CONFIRM`) | the upper wing's airfoil (`WING_AIRFOIL`, Selig 1223), no source | M2 |
| 42 | Whether the target regulation allows a biplane | unknown, `TODO_CONFIRM`; the model assumes it does | M2 |
| 43 | Bounds for gap, stagger and decalage (`TODO_CONFIRM`) | none: the L1 model accepts any positive gap and any stagger or decalage that keeps the lower wing ahead of the tail; bounds come with the optimizer (M5) | M5 |
| 44 | Pack of the powertrain check (`TODO_CONFIRM`) | 6S 3300 mAh (engineer, 2026-12-02); the pack of the 2026 tunnel measurement is unknown, the model matches its curve shape at about 21 V and overshoots by 50 % at a full 25.2 V | M3 |
| 45 | `Voc(SoC)` of a LiPo cell (`TODO_CONFIRM`) | straight line from 3.5 V at SoC 0 to 4.2 V at SoC 1, no source | M3 |
| 46 | `R_int` of the 3300 mAh pack (`TODO_CONFIRM`) | the synthetic `generic-6s` value (0.018 ohm at 5000 mAh) scaled by the capacity ratio, 0.0273 ohm; no measured discharge | M3 |
| 47 | Static thrust anchor `K_STATIC` and its fade-out `STATIC_BLEND_J` (`TODO_CONFIRM`) | `K_STATIC = 1.0` until a bench test, fading out by J = 0.1 | M3 |
| 48 | Mission time of `mission_lite` | engineer, 2026-12-02: take off, fly in the air along any path, land in the take-off direction, about 60 to 70 s; 70 s used (conservative end). Not confirmed by the regulation | M3 |
| 49 | Cruise altitude and cruise speed of `mission_lite` (`TODO_CONFIRM`) | 30 m and 1.3 stall speeds; no source | M3 |
| 50 | Landing time of `mission_lite` (`TODO_CONFIRM`) | 15 s of approach and landing with the motor at idle, no propulsion energy; no source | M3 |
| 51 | Energy reserve of `mission_lite` (`TODO_CONFIRM`) | 20 % of the phase energy, standing in for turns, avionics and servos; no source | M3 |
| 52 | Usable discharge fraction (`TODO_CONFIRM`, closes the battery half of #18) | 0.8 of the pack, `Voc` averaged between SoC 1 and 0.2; no source | M3 |
| 53 | Mass of a catalog powertrain in `evaluate` (`TODO_CONFIRM`) | the empty mass moves by (chosen motor + battery) minus (reference motor + battery) catalog masses; the catalog has no propeller mass, so propellers stay in the calibrated baseline (no invented value); cables and ESC unchanged | M3 |
| 54 | Energy margin of a design in `evaluate` | the worst scenario margin of `mission_lite`; the take-off applies `thrust_factor` but the mission energy uses the unscaled catalog thrust, full pack, provisional #44 to #52; designs without catalog ids get a trivially met entry | M3 |
| 55 | Component positions of the CG (`TODO_CONFIRM`): gear, lumped equipment, lumped fuselage, battery window | none: `[layout]` in `model.toml`; the reference values are synthetic, the 2026 data has none (no layout: the CG stays imposed, D027). Wing at c_r/4, boom at half the arm, tails at the arm | M4 |
| 56 | Static margin envelope over all load cases (`TODO_CONFIRM`) | [3 %, 20 %], the spec's provisional range; the full case is placed at the target margin | M4 |
| 57 | Gear geometry of the CG checks (`TODO_CONFIRM`): nose and main wheel positions, track, CG and propeller axis height; clearance minimum | tricycle, Raymer tip-back and turnover definitions; CG height constant over load cases; reference values synthetic; propeller clearance at least 0.05 m; tail clearance not checked | M4 |
