"""Cube-and-conquer distance LOWER-bound replay for BB codes (own CNF encoding, CaDiCaL + drat-trim).

usage: python3 bb_lowerbound.py CODE WT [WORKERS] [SEED]      CODE in {144, 192}
Claim tested: no nontrivial logical operator of weight <= WT on either the Z or X side.
Symmetry: the translation group of Z_l x Z_m acts regularly on each block, so any nonzero logical
has either v[0]=1 (case 1) or left block == 0 and v[l*m]=1 (case 2). Each case is split into cubes
on the next bits; every cube must be UNSAT with a drat-trim VERIFIED proof.
Environment: CADICAL, DRAT_TRIM = paths to the solver binaries; WORKDIR (default ./work).
"""
import sys, os, json, time, subprocess, random, concurrent.futures as cf
from bbcheck import analyze, logicals, cnf_logical, write_cnf, par, rref, in_span
CAD = os.environ.get('CADICAL', 'cadical'); DT = os.environ.get('DRAT_TRIM', 'drat-trim')
WORK = os.environ.get('WORKDIR', 'work'); PIN = os.environ.get('PIN_CMD', '').split()
CODES = {'144': (12, 6, [(0, 0), (2, 1), (5, 3), (9, 4)], [(0, 0), (1, 2), (3, 5), (4, 3)]),
         '192': (12, 8, [(0, 0), (2, 1), (2, 4), (9, 6)], [(0, 0), (1, 2), (4, 2), (6, 1)])}
def setup(name):
    l, m, A, B = CODES[name]; r = analyze(l, m, A, B); n = r['n']
    return r, n, logicals(r['HX'], r['HZ'], n), logicals(r['HZ'], r['HX'], n)
def solve(Hc, L, n, wt, units, tag, timeout, drat=True):
    nv, cl = cnf_logical(Hc, L, n, wt, units); os.makedirs(WORK, exist_ok=True)
    cnf = f'{WORK}/{tag}.cnf'; dr = f'{WORK}/{tag}.drat'; write_cnf(cnf, nv, cl); t = time.time()
    cmd = PIN + [CAD, '-q', '-t', str(int(timeout))] + (['--no-binary', cnf, dr] if drat else [cnf])
    p = subprocess.run(cmd, capture_output=True, text=True); res = dict(tag=tag, rc=p.returncode, wall=round(time.time() - t, 2))
    if p.returncode == 10:
        vs = set()
        for ln in p.stdout.splitlines():
            if ln.startswith('v '):
                vs.update(int(x) - 1 for x in ln[2:].split() if 0 < int(x) <= n)
        res.update(status='SAT', support=sorted(vs), wt=len(vs))
    elif p.returncode == 20:
        res['status'] = 'UNSAT'
        if drat:
            q = subprocess.run([DT, cnf, dr], capture_output=True, text=True)
            res.update(drat_verified=('s VERIFIED' in q.stdout), drat_bytes=os.path.getsize(dr))
    else: res['status'] = 'OTHER%d' % p.returncode
    return res
def cubes(n, name, wt, r, LZ, LX):
    lm = n // 2; jobs = []
    for side, Hc, L in (('Z', r['HX'], LX), ('X', r['HZ'], LZ)):
        for case, nb in ((1, 6), (2, 4)):
            base = 1 if case == 1 else lm + 1
            for mask in range(1 << nb):
                u = ([1] if case == 1 else [-(i + 1) for i in range(lm)] + [lm + 1]) + [((base + 1 + b) if (mask >> b) & 1 else -(base + 1 + b)) for b in range(nb)]
                jobs.append((f'{name}{side}c{case}m{mask}w{wt}', side, Hc, L, u, base + 1 + nb, 0))
    return jobs
def go(job, n, wt, to):
    tag, side, Hc, L, units, nxt, depth = job
    res = solve(Hc, L, n, wt, units, tag, to)
    if res['status'] in ('UNSAT', 'SAT'): return [dict(side=side, **res)]
    if depth >= 3: return [dict(tag=tag, side=side, status='TIMEOUT_UNRESOLVED', depth=depth)]
    out = []
    for sm in range(8):
        su = units + [((nxt + j) if (sm >> j) & 1 else -(nxt + j)) for j in range(3)]
        out += go((f'{tag}_s{sm}', side, Hc, L, su, nxt + 3, depth + 1), n, wt, to)
    return out
if __name__ == '__main__':
    name, wt = sys.argv[1], int(sys.argv[2]); W = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1; to = int(os.environ.get('CUBE_TIMEOUT', '240'))
    r, n, LZ, LX = setup(name); jobs = cubes(n, name, wt, r, LZ, LX); random.seed(seed); random.shuffle(jobs); res = []
    with cf.ThreadPoolExecutor(W) as ex:
        for out in ex.map(lambda j: go(j, n, wt, to), jobs): res += out
    ok = all(x['status'] == 'UNSAT' and x.get('drat_verified') for x in res)
    print(name, 'wt<=', wt, 'cubes', len(jobs), 'leaves', len(res), 'ALL_UNSAT_DRAT_VERIFIED' if ok else 'NOT_PROVED', flush=True)
    json.dump(dict(code=name, wt=wt, cubes=len(jobs), all_unsat_verified=ok, leaves=res), open(f'bb_lowerbound_{name}_wt{wt}.json', 'w'), indent=1)
    sys.exit(0 if ok else 1)
