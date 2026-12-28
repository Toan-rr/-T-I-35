"""Tap lenh chay lai toan bo thuc nghiem cua bao cao (yeu cau R4, R8).

    python bench/run_experiments.py            # moi thuc nghiem
    python bench/run_experiments.py e3 e4      # chon thuc nghiem

Ket qua: bench/results/<ten>.json ; bieu do: docs/figures/*.pdf (make_figures.py).
Moi bo sinh ngau nhien dung hat giong co dinh (SEED).
"""
from __future__ import annotations

import cProfile
import io
import json
import platform
import pstats
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from logicsynth import (BoolFunction, Cube, MultiFunction, check_cubes, check_netlist,  # noqa: E402
                        hazard_free_sop, map_library, minimize_multi, minimize_sop,
                        prime_implicants, prime_implicants_naive, read_pla, sop_netlist,
                        static1_hazards, to_verilog)
from logicsynth.boolfunc import mask_of  # noqa: E402
from logicsynth.verilog import reference_verilog  # noqa: E402

SEED = 20261216
OUT = ROOT / "bench" / "results"
OUT.mkdir(parents=True, exist_ok=True)
BENCH = ["xor5", "rd53", "squar5", "bw", "con1", "rd73", "inc", "5xp1", "misex1", "sqrt8", "dist",
         "f51m", "rd84", "clip", "9sym", "sao2", "max46", "dc1", "dekoder", "wim", "p82", "sqn",
         "m1", "sqr6", "mlp4", "max128", "newtag", "newill", "root", "alu2", "apla"]


def machine() -> dict:
    cpu = ""
    try:
        for line in open("/proc/cpuinfo", encoding="utf-8"):
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    import os
    return {"python": platform.python_version(), "platform": platform.platform(), "cpu": cpu,
            "cores": os.cpu_count()}


def dump(name: str, obj) -> None:
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    print(f"[ghi] {name}.json")


def timeit(fn, repeat: int) -> tuple[float, float, float, object]:
    ts = []
    res = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        res = fn()
        ts.append(time.perf_counter() - t0)
    q = statistics.quantiles(ts, n=4) if len(ts) >= 2 else [ts[0], ts[0], ts[0]]
    return statistics.median(ts), q[0], q[2], res


def random_function(rnd: random.Random, n: int, density: float = 0.5, dc: float = 0.0) -> BoolFunction:
    on = dcm = 0
    for m in range(1 << n):
        r = rnd.random()
        if r < dc:
            dcm |= 1 << m
        elif r < dc + density * (1 - dc):
            on |= 1 << m
    return BoolFunction(n, on, dcm)


# ---------------------------------------------------------------- E1
def e1_exhaustive_small() -> None:
    """Moi ham 4 bien day du (65 536 ham): toi thieu hoa, kiem chung vet can,
    thong ke so tu to; doi chung toi uu voi quy hoach dong tren 3 000 ham."""
    sys.path.insert(0, str(ROOT / "tests"))
    from oracles import brute_min_dnf
    t0 = time.perf_counter()
    hist: dict[int, int] = {}
    certified = 0
    wrong = 0
    max_lit = (0, 0)
    for code in range(1 << 16):
        f = BoolFunction(4, code)
        r = minimize_sop(f)
        if not check_cubes(f, r.cubes).ok:
            wrong += 1
        certified += r.certified
        hist[r.literals] = hist.get(r.literals, 0) + 1
        if r.literals > max_lit[0]:
            max_lit = (r.literals, code)
    t_all = time.perf_counter() - t0
    rnd = random.Random(SEED)
    sample = rnd.sample(range(1 << 16), 3000)
    mism = 0
    for code in sample:
        f = BoolFunction(4, code)
        r = minimize_sop(f)
        ones = {m for m in range(16) if code >> m & 1}
        if (r.literals, len(r.cubes)) != brute_min_dnf(4, ones, set()):
            mism += 1
    dump("e1_all4", {"functions": 1 << 16, "wrong": wrong, "certified": certified,
                     "seconds": t_all, "histogram": hist, "max_literals": max_lit,
                     "oracle_sample": len(sample), "oracle_mismatch": mism, "machine": machine()})


# ---------------------------------------------------------------- E2
def _espresso(mf: MultiFunction) -> list[list[Cube]]:
    """Goi espresso (qua pyeda) - chi dung lam loi giai doi chung."""
    from pyeda.boolalg.expr import AndOp, Complement, OrOp, Variable
    from pyeda.inter import espresso_tts, exprvars, truthtable
    n = mf.n
    X = exprvars("x", n)
    tts = []
    for f in mf.outputs:
        tts.append(truthtable(X, "".join(f.value(m) for m in range(1 << n))))
    res = espresso_tts(*tts)
    out = []
    for e in res:
        terms = []
        if isinstance(e, OrOp):
            items = list(e.xs)
        elif e.is_zero():
            items = []
        else:
            items = [e]
        for t in items:
            lits = list(t.xs) if isinstance(t, AndOp) else ([] if t.is_one() else [t])
            care = value = 0
            for lit in lits:
                var = lit.inputs[0] if isinstance(lit, Complement) else lit
                assert isinstance(var, Variable)
                j = var.indices[0]
                bit = 1 << j            # pyeda: X[0] la bit thap = bien cuoi cua ta
                care |= bit
                if not isinstance(lit, Complement):
                    value |= bit
            terms.append(Cube(n, care, value))
        out.append(terms)
    return out


def e2_benchmarks() -> None:
    """MCNC: so tu to / so hang tu cua LogicSynth (chinh xac hoac LB/UB) so voi espresso,
    kiem chung vet can moi mach NAND / NOR."""
    rows = []
    for name in BENCH:
        p = ROOT / "data" / "mcnc" / f"{name}.pla"
        if not p.exists():
            continue
        mf = read_pla(p.read_text())
        t0 = time.perf_counter()
        per = [minimize_sop(f, "auto", time_limit=20.0) for f in mf.outputs]
        t_ls = time.perf_counter() - t0
        ls_lit = sum(r.literals for r in per)
        ls_terms = sum(len(r.cubes) for r in per)
        ls_lb = sum(r.literal_lower_bound for r in per)
        ls_opt = all(r.certified for r in per)
        ok_cubes = all(check_cubes(f, r.cubes).ok for f, r in zip(mf.outputs, per))
        t0 = time.perf_counter()
        mo = minimize_multi(mf, True, "auto", time_limit=20.0) if mf.m > 1 else None
        t_mo = time.perf_counter() - t0
        t0 = time.perf_counter()
        es = _espresso(mf)                                   # espresso nhieu dau ra
        t_es = time.perf_counter() - t0
        es1 = [_espresso(MultiFunction(mf.n, [f], mf.names))[0] for f in mf.outputs]  # tung dau ra
        es_ok = all(check_cubes(f, c).ok for f, c in zip(mf.outputs, es)) and \
            all(check_cubes(f, c).ok for f, c in zip(mf.outputs, es1))
        es_terms_distinct = len({c for t in es for c in t})
        es_lit = sum(c.literals for t in es1 for c in t)
        es_terms_single = sum(len(t) for t in es1)
        es_multi_lit = sum(c.literals for c in {c for t in es for c in t})
        # mach va kiem chung vet can
        nl = sop_netlist(mf.names, [(f.name, r.cubes) for f, r in zip(mf.outputs, per)])
        ver = {}
        for lib in ("aon", "nand", "nor"):
            m = map_library(nl, lib)
            t0 = time.perf_counter()
            ok = check_netlist(mf, m).ok
            ver[lib] = {"ok": ok, "gates": m.stats()["gates"], "cost": m.stats()["cost"],
                        "depth": m.depth(), "verify_s": time.perf_counter() - t0}
        row = {"name": name, "inputs": mf.n, "outputs": mf.m,
               "ls_literals": ls_lit, "ls_terms": ls_terms, "ls_literal_lb": ls_lb, "ls_certified": ls_opt,
               "ls_seconds": t_ls, "ls_correct": ok_cubes,
               "es_literals": es_lit, "es_terms_single": es_terms_single,
               "es_terms_distinct": es_terms_distinct, "es_multi_literals": es_multi_lit, "es_seconds": t_es,
               "es_correct": es_ok,
               "mo_terms": len(mo.terms) if mo else ls_terms,
               "mo_literals": mo.distinct_literals if mo else ls_lit,
               "mo_gate_inputs": mo.gate_inputs if mo else None,
               "mo_certified": mo.cover.optimal if mo else ls_opt, "mo_seconds": t_mo,
               "points_verified": (1 << mf.n) * mf.m, "circuits": ver}
        rows.append(row)
        print(f"{name:8s} n={mf.n:2d} m={mf.m:2d}  LS {ls_lit:4d}/{ls_terms:3d} (opt={ls_opt}, LB={ls_lb})  "
              f"ES1 {es_lit:4d}/{es_terms_single:3d}   MO {row['mo_terms']}t/{row['mo_literals']}l  "
              f"ESm {es_terms_distinct}t/{es_multi_lit}l  {t_ls:.2f}s")
    dump("e2_mcnc", {"rows": rows, "machine": machine()})


# ---------------------------------------------------------------- E3
def e3_scaling_and_profile() -> None:
    """Thoi gian QM (ban ngay tho cua giao trinh vs ban bang bam) theo n, trung vi + IQR;
    cProfile ban ngay tho de xac dinh diem nong (yeu cau R8)."""
    rnd = random.Random(SEED)
    rows = []
    for n in range(4, 15):
        f = random_function(rnd, n)
        rep = 7 if n <= 10 else 3
        med, q1, q3, primes = timeit(lambda: prime_implicants(f.n, f.on, f.dc), rep)
        row = {"n": n, "minterms": bin(f.on).count("1"), "primes": len(primes),
               "fast_median": med, "fast_q1": q1, "fast_q3": q3}
        if n <= 10:
            rep_n = 5 if n <= 8 else 3
            m2, a2, b2, pn = timeit(lambda: prime_implicants_naive(f.n, f.on, f.dc), rep_n)
            assert pn == primes
            row.update(naive_median=m2, naive_q1=a2, naive_q3=b2)
        t0 = time.perf_counter()
        r = minimize_sop(f, "auto", time_limit=30.0)
        row.update(cover_seconds=time.perf_counter() - t0, literals=r.literals,
                   certified=r.certified, literal_lb=r.literal_lower_bound, method=r.cover.method)
        rows.append(row)
        print(row)
    # profiler
    f = random_function(random.Random(SEED + 1), 9)
    prof = {}
    for label, fn in (("naive", prime_implicants_naive), ("fast", prime_implicants)):
        pr = cProfile.Profile()
        pr.enable()
        fn(f.n, f.on, f.dc)
        pr.disable()
        s = io.StringIO()
        pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(6)
        prof[label] = s.getvalue()
    dump("e3_scaling", {"rows": rows, "profile": prof, "machine": machine()})


# ---------------------------------------------------------------- E4
def e4_prime_lower_bound() -> None:
    """Ho ham nguong T_n (trong so trong [n/3, 2n/3]) co n!/((n/3)!)^3 = Theta(3^n/n)
    implicant nguyen to (Menh de 4.7) - kiem tra bang QM."""
    from math import factorial
    rows = []
    for n in (3, 6, 9, 12):
        k = n // 3
        on = mask_of(m for m in range(1 << n) if k <= bin(m).count("1") <= 2 * k)
        t0 = time.perf_counter()
        ps = prime_implicants(n, on)
        dt = time.perf_counter() - t0
        exact = factorial(n) // factorial(k) ** 3
        rows.append({"n": n, "primes": len(ps), "formula": exact, "ratio_3n_over_n": exact / (3 ** n / n),
                     "seconds": dt})
        print(rows[-1])
    dump("e4_lower_bound", {"rows": rows})


# ---------------------------------------------------------------- E5
def e5_cover_methods() -> None:
    """So sanh phu chinh xac (nhanh can), Petrick va tham lam tren ham ngau nhien;
    ty so tham lam / toi uu va gap khi dung som."""
    rnd = random.Random(SEED + 5)
    rows = []
    for n in (5, 6, 7, 8, 9, 10):
        for k in range(30 if n <= 8 else 12):
            f = random_function(rnd, n, density=rnd.choice([0.3, 0.5, 0.7]), dc=0.1)
            t0 = time.perf_counter()
            ex = minimize_sop(f, "bnb", time_limit=10.0)
            t_ex = time.perf_counter() - t0
            t0 = time.perf_counter()
            gr = minimize_sop(f, "greedy")
            t_gr = time.perf_counter() - t0
            rows.append({"n": n, "primes": len(ex.primes), "exact_lit": ex.literals,
                         "exact_lb": ex.literal_lower_bound, "certified": ex.certified,
                         "exact_s": t_ex, "nodes": ex.cover.nodes,
                         "greedy_lit": gr.literals, "greedy_s": t_gr})
        print(n, "xong")
    dump("e5_cover", {"rows": rows})


# ---------------------------------------------------------------- E6
def e6_hazard() -> None:
    """Huong mo rong: ty le ham co hazard tinh-1 va chi phi tu to cua dang khong chay dua."""
    cnt = 0
    over = []
    for code in range(256):
        f = BoolFunction(3, code)
        r = minimize_sop(f)
        if static1_hazards(f, r.cubes):
            cnt += 1
            hf, _ = hazard_free_sop(f)
            over.append(sum(c.literals for c in hf) - r.literals)
    rnd = random.Random(SEED + 6)
    rows = []
    for n in (4, 5, 6, 7):
        for _ in range(40):
            f = random_function(rnd, n)
            r = minimize_sop(f)
            hf, ok = hazard_free_sop(f)
            rows.append({"n": n, "hazards": len(static1_hazards(f, r.cubes)), "lit": r.literals,
                         "hf_lit": sum(c.literals for c in hf), "hf_certified": ok})
    dump("e6_hazard", {"all3_with_hazard": cnt, "all3_overhead": over, "rows": rows})


# ---------------------------------------------------------------- E7
def e7_yosys() -> None:
    """Doi chung doc lap bang yosys: (a) chung minh tuong duong Verilog sinh ra voi mo hinh
    bang (miter + SAT); (b) so cong NAND sau 'synth; abc -g NAND' (toi uu nhieu muc)."""
    yosys = shutil.which("yosys") or shutil.which("yowasp-yosys")
    if not yosys:
        print("khong co yosys - bo qua E7")
        return
    rows = []
    for name in ["xor5", "rd53", "squar5", "con1", "rd73", "inc", "5xp1", "misex1", "f51m", "clip", "sao2"]:
        p = ROOT / "data" / "mcnc" / f"{name}.pla"
        mf = read_pla(p.read_text())
        per = [minimize_sop(f).cubes for f in mf.outputs]
        nl = map_library(sop_netlist(mf.names, [(f.name, c) for f, c in zip(mf.outputs, per)]), "nand")
        circ = nl.output_masks()
        ref = {f.name: (f.on & ~f.dc) | (circ[f.name] & f.dc) for f in mf.outputs}
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            (tdp / "dut.v").write_text(to_verilog(nl, "dut"))
            (tdp / "ref.v").write_text(reference_verilog(mf.names, ref, {}, "reference"))
            t0 = time.perf_counter()
            pr = subprocess.run([yosys, "-q", "-p",
                                 "read_verilog dut.v ref.v; proc; flatten; "
                                 "miter -equiv -flatten -make_assert reference dut miter; "
                                 "sat -verify -prove-asserts miter"],
                                cwd=td, capture_output=True, text=True, timeout=900)
            t_eq = time.perf_counter() - t0
            st = subprocess.run([yosys, "-p", "read_verilog ref.v; synth -top reference -flatten; "
                                 "abc -g NAND; opt_clean; stat"],
                                cwd=td, capture_output=True, text=True, timeout=900)
            cells = None
            for line in st.stdout.splitlines():
                s = line.strip()
                if s.lower().startswith("number of cells") or (s.endswith("cells") and s.split()[0].isdigit()):
                    try:
                        cells = int(s.split()[0]) if s.split()[0].isdigit() else int(s.split()[-1])
                    except ValueError:
                        pass
        rows.append({"name": name, "equiv_proved": pr.returncode == 0, "equiv_s": t_eq,
                     "ls_nand_gates": len(nl.gates), "ls_depth": nl.depth(), "abc_nand_cells": cells})
        print(rows[-1])
    dump("e7_yosys", {"rows": rows})


ALL = {"e1": e1_exhaustive_small, "e2": e2_benchmarks, "e3": e3_scaling_and_profile,
       "e4": e4_prime_lower_bound, "e5": e5_cover_methods, "e6": e6_hazard, "e7": e7_yosys}

if __name__ == "__main__":
    picks = sys.argv[1:] or list(ALL)
    for k in picks:
        print(f"===== {k}: {ALL[k].__doc__.strip().splitlines()[0]}")
        ALL[k]()
