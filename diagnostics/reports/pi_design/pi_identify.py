#!/usr/bin/env python3
"""Offline motor identification and PI design for the doan-drive wheel speed loop.

Data: legacy bench runs of 2026-12-03 (diagnostics/backups/legacy_bench_20261203). That firmware
ran the same PI (output +/-100, anti-windup, 20 ms period) as drive_safety.h, so the plant is
identified directly in PI units: counts/s per output unit. No hardware access, no motor command.

Model per wheel (20 ms steps):  v = sign(u) * max(|u| - d, 0);  tau * dw/dt = K v - w
Measurement y_k = mean wheel speed over the previous period (encoder delta / dt), as in firmware.
"""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "diagnostics/backups/legacy_bench_20261203"
LEGACY_CPR = {"left": 450.6, "right": 494.8}   # CPR the legacy host used to turn rpm into counts/s
TS = 0.02
U_MAX = 100.0
CURRENT = (0.08, 0.5)
FIT_WINDOW_S = 3.0


def runs():
    """Yield (name, side, target counts/s, measured |speed| array, dt array) for every closed-loop run."""
    for summary in sorted(DATA.glob("wheel_speed_tune_*_summary.csv")):
        trace = summary.with_name(summary.name.replace("_summary", ""))
        rows = list(csv.DictReader(trace.open()))
        for target_row in csv.DictReader(summary.open()):
            direction = target_row["direction"]
            if (float(target_row["kp"]), float(target_row["ki"])) != CURRENT:
                continue
            mine = [r for r in rows if r["direction"] == direction]
            t = np.array([float(r["seconds"]) for r in mine])
            for side in ("left", "right"):
                counts = np.array([int(r[side]) for r in mine], dtype=float)
                dt = np.diff(t)
                ok = dt > 0
                speed = np.abs(np.diff(counts)[ok] / dt[ok])
                target = abs(float(target_row[f"target_{side}_rpm"])) * LEGACY_CPR[side] / 60
                start = int(np.argmax(speed > 0))
                speed, dt = speed[max(start - 1, 0):], dt[ok][max(start - 1, 0):]
                keep = np.cumsum(dt) <= FIT_WINDOW_S
                yield f"{summary.stem[:-8]}:{direction}", side, target, speed[keep], dt[keep]


def simulate(params, target, steps, kp=CURRENT[0], ki=CURRENT[1], dt=None, noise=None, ramp=None):
    """Closed loop exactly as drive_safety.h Wheel::update (without slew unless ramp given)."""
    K, tau, d = params[:3]
    w, integral, y = 0.0, 0.0, 0.0
    out_y, out_u = np.empty(steps), np.empty(steps)
    for k in range(steps):
        h = TS if dt is None else dt[k]
        ref = target if ramp is None else min(target, ramp * h * (k + 1))
        meas = y + (0.0 if noise is None else noise[k])
        error = ref - meas
        trial = integral + ki * error * h
        effort = kp * error + trial
        if abs(effort) <= U_MAX or effort * error < 0:
            integral = trial
        u = max(-U_MAX, min(U_MAX, kp * error + integral))
        u = u if ref * u > 0 else 0.0
        u = math.trunc(u)  # firmware casts to int
        v = math.copysign(max(abs(u) - d, 0.0), u)
        a = math.exp(-h / tau)
        c = tau / h * (1 - a)
        y = c * w + K * v * (1 - c)      # mean speed over this period
        w = a * w + K * v * (1 - a)      # speed at period end
        out_y[k], out_u[k] = y, u
    return out_y, out_u


def identify(side, data):
    mine = [r for r in data if r[1] == side]

    def residuals(p):
        res = []
        for _, _, target, speed, dt in mine:
            y, _ = simulate(p, target, len(speed), dt=dt)
            # Measured speed at index k is the period ending at k; model y[k] likewise.
            res.append((y - speed) / max(target, 1))
        return np.concatenate(res)

    fit = least_squares(residuals, x0=[20.0, 0.08, 5.0], bounds=([5, 0.01, 0], [60, 1.0, 40]))
    jac = fit.jac
    dof = max(len(fit.fun) - 3, 1)
    cov = np.linalg.pinv(jac.T @ jac) * (fit.fun @ fit.fun) / dof
    rms = float(np.sqrt(np.mean(fit.fun ** 2)))
    return dict(K=fit.x[0], tau=fit.x[1], dead=fit.x[2], std=np.sqrt(np.diag(cov)).tolist(),
                rms_rel=rms, runs=len(mine), samples=len(fit.fun))


def open_loop_tau():
    rows = [r for r in csv.DictReader((DATA / "wheel_bench_255.csv").open()) if r["direction"] == "tien"]
    t = np.array([float(r["seconds"]) for r in rows])
    out = {}
    for side in ("left", "right"):
        c = np.array([int(r[side]) for r in rows], dtype=float)
        s = np.abs(np.diff(c) / np.diff(t))[:50]
        final = float(np.mean(np.abs(np.diff(c) / np.diff(t))[100:]))

        def res(p):
            K, tau = p
            w, y = 0.0, []
            for _ in s:
                a = math.exp(-TS / tau)
                cc = tau / TS * (1 - a)
                y.append(cc * w + K * (1 - cc))
                w = a * w + K * (1 - a)
            return (np.array(y) - s) / final
        fit = least_squares(res, x0=[final, 0.05], bounds=([100, 0.005], [5000, 1.0]))
        out[side] = dict(steady_counts_s=round(final), tau=round(float(fit.x[1]), 4))
    return out


def loop_tf(K, tau, kp, ki, w):
    """Open loop L(e^{jwTs}) for the linear part (dead zone ignored)."""
    z = np.exp(1j * w * TS)
    a = math.exp(-TS / tau)
    c = tau / TS * (1 - a)
    b, e = K * (1 - a), K * (1 - c)
    plant = (c * b + e * (z - a)) / (z * (z - a))
    ctrl = kp + ki * TS * z / (z - 1)
    return ctrl * plant


def margins(K, tau, kp, ki):
    w = np.logspace(-1, math.log10(math.pi / TS * 0.999), 4000)
    L = loop_tf(K, tau, kp, ki, w)
    ms = float(np.max(np.abs(1 / (1 + L))))
    mag, phase = np.abs(L), np.unwrap(np.angle(L))
    pm = gm = math.inf
    cross = np.where(np.diff(np.sign(mag - 1)))[0]
    if len(cross):
        pm = float(math.degrees(phase[cross[0]]) + 180)
    pc = np.where(np.diff(np.sign(phase + math.pi)))[0]
    if len(pc):
        gm = float(1 / mag[pc[0]])
    wc = float(w[cross[0]]) if len(cross) else None
    return dict(ms=ms, pm=pm, gm=gm, wc=wc)


def step_metrics(model, kp, ki, target, noise_std=0.0, seed=0, ramp=None):
    steps = int(2.0 / TS)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, noise_std, steps) if noise_std else None
    y, u = simulate(model, target, steps, kp, ki, noise=noise, ramp=ramp)
    reached = np.where(y >= 0.9 * target)[0]
    rise = float(reached[0] * TS) if len(reached) else None
    band = np.where(np.abs(y - target) > 0.05 * target)[0]
    settle = float((band[-1] + 1) * TS) if len(band) else 0.0
    tail = slice(int(1.0 / TS), None)
    return dict(rise_s=rise, settle_s=settle if settle < 2.0 else None,
                overshoot_pct=float(max(0.0, (y.max() - target) / target * 100)),
                steady_err_pct=float((np.mean(y[tail]) - target) / target * 100),
                pwm_std=float(np.std(u[tail])), pwm_peak=float(np.max(np.abs(u))))


def ramp_metrics(model, kp, ki, v_ms=0.25, accel=0.45, noise_std=0.0, seed=0):
    """Firmware 2.0.x slews the target at 0.45 m/s^2; report tracking lag and settling to v_ms."""
    cps = 451.35 / (math.pi * 0.065)
    target, slew, steps = v_ms * cps, accel * cps, int(2.0 / TS)
    noise = np.random.default_rng(seed).normal(0, noise_std, steps) if noise_std else None
    y, u = simulate(model, target, steps, kp, ki, noise=noise, ramp=slew)
    ref = np.minimum(target, slew * TS * np.arange(1, steps + 1))
    ramp_end = int(math.ceil(target / slew / TS))
    band = np.where(np.abs(y - target) > 0.05 * target)[0]
    return dict(max_lag_m_s=float(np.max(ref[:ramp_end] - y[:ramp_end]) / cps),
                settle_s=float((band[-1] + 1) * TS) if len(band) else 0.0,
                overshoot_pct=float(max(0.0, (y.max() - target) / target * 100)),
                pwm_std=float(np.std(u[int(1.0 / TS):])))


def design(models, ms_limit, noise_std, kp_noise_pwm):
    """Maximise integral gain subject to worst-case Ms over plant variants and a kp noise budget."""
    best = None
    kp_max = kp_noise_pwm / noise_std
    for kp in np.arange(0.02, kp_max + 1e-9, 0.005):
        for ki in np.arange(0.05, 3.0, 0.025):
            worst = max(margins(K, tau, kp, ki)["ms"] for K, tau in models)
            if worst <= ms_limit and (best is None or ki > best[1] + 1e-9):
                best = (round(float(kp), 3), round(float(ki), 3), worst)
    return best


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = list(runs())
    report = dict(source=str(DATA.relative_to(ROOT)), classification="LEGACY_PROTOCOL_ONLY bench data",
                  period_s=TS, current_gains=dict(kp=CURRENT[0], ki=CURRENT[1]),
                  open_loop_pwm255=open_loop_tau(), wheels={})
    # Speed quantisation of one count per 20 ms period: uniform noise, std 50/sqrt(12) counts/s.
    quant_std = 1 / TS / math.sqrt(12)
    for side in ("left", "right"):
        m = identify(side, data)
        K, tau, dead = m["K"], m["tau"], m["dead"]
        variants = [(K * kf, tau * tf) for kf in (0.7, 1.0, 1.3) for tf in (1.0, 2.0, 3.0)]
        entry = dict(model=dict(K_counts_s_per_unit=round(K, 3), tau_s=round(tau, 4), dead_zone_units=round(dead, 2),
                                std=[round(v, 4) for v in m["std"]], fit_rms_rel=round(m["rms_rel"], 4),
                                runs=m["runs"], samples=m["samples"],
                                max_speed_counts_s=round(K * (U_MAX - dead))))
        candidates = {"hiện tại": CURRENT, "ki cao 0,08/0,8": (0.08, 0.8), "0,1/1,0": (0.1, 1.0)}
        simc_theta = 1.5 * TS
        for label, tc in (("SIMC τc=θ", simc_theta), ("SIMC τc=3θ", 3 * simc_theta)):
            kp = tau / (K * (tc + simc_theta))
            ti = min(tau, 4 * (tc + simc_theta))
            candidates[label] = (round(kp, 3), round(kp / ti, 3))
        robust = design(variants, ms_limit=1.6, noise_std=quant_std, kp_noise_pwm=2.0)
        if robust:
            candidates["Ms≤1,6 bền vững"] = robust[:2]
        entry["candidates"] = {}
        for label, (kp, ki) in candidates.items():
            nominal = margins(K, tau, kp, ki)
            worst = max((margins(k, t, kp, ki) for k, t in variants), key=lambda r: r["ms"])
            row = dict(kp=kp, ki=ki, ti_s=round(kp / ki, 4), margins_nominal=nominal, ms_worst=worst["ms"])
            for v_ms in (0.2, 0.5):
                target = v_ms * 451.35 / (math.pi * 0.065)
                row[f"step_{v_ms}"] = step_metrics((K, tau, dead), kp, ki, target, noise_std=quant_std)
                row[f"step_{v_ms}_load_tau3"] = step_metrics((K * 0.7, tau * 3, dead), kp, ki, target,
                                                             noise_std=quant_std)
            row["ramp_0.25"] = ramp_metrics((K, tau, dead), kp, ki, noise_std=quant_std)
            row["ramp_0.25_load_tau3"] = ramp_metrics((K * 0.7, tau * 3, dead), kp, ki, noise_std=quant_std)
            entry["candidates"][label] = row
        report["wheels"][side] = entry
    (args.out / "pi_design.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=1, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
