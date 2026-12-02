"""Upper bound: find a weight-<=WT logical with the SAT solver, then re-verify it with plain GF(2) algebra.
usage: python3 bb_witness.py CODE WT      (needs CADICAL)"""
import sys, json
from bbcheck import par, rref, in_span
from bb_lowerbound import setup, solve
name, wt = sys.argv[1], int(sys.argv[2]); r, n, LZ, LX = setup(name); out = {}
for side, Hc, L, Hother in (('Z', r['HX'], LX, r['HZ']), ('X', r['HZ'], LZ, r['HX'])):
    res = solve(Hc, L, n, wt, [], f'witness{name}{side}', 900, drat=False)
    if res['status'] != 'SAT': out[side] = res; continue
    v = sum(1 << i for i in res['support'])
    chk = dict(commutes=all(par(h & v) == 0 for h in Hc), nontrivial=not in_span(rref(Hother), v), weight=bin(v).count('1'))
    if not (chk['commutes'] and chk['nontrivial']): raise RuntimeError('witness invalid')
    out[side] = dict(support=res['support'], **chk)
print(json.dumps(out))
