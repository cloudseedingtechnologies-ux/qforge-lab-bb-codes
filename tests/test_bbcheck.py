import json, os, sys, unittest, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from bbcheck import analyze, logicals, par, rref, in_span, cnf_logical
from bb_lowerbound import CODES
DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
GROSS = (12, 6, [(3, 0), (0, 1), (0, 2)], [(0, 3), (1, 0), (2, 0)])

class T(unittest.TestCase):
    def test_reference_gross_k12(self):
        r = analyze(*GROSS); self.assertEqual((r['n'], r['k']), (144, 12))
    def test_code_parameters(self):
        for name, k in (('144', 16), ('192', 24)):
            r = analyze(*CODES[name]); self.assertEqual(r['k'], k)
    def test_witnesses_are_valid_logicals(self):
        w = json.load(open(os.path.join(DATA, 'weight12_witnesses.json')))
        for key, e in w.items():
            name = key[:3]; r = analyze(*CODES[name]); v = sum(1 << i for i in e['support'])
            Hc, Ho = (r['HX'], r['HZ']) if key[3] == 'Z' else (r['HZ'], r['HX'])
            self.assertEqual(bin(v).count('1'), 12, key)
            self.assertTrue(all(par(h & v) == 0 for h in Hc), key)
            self.assertFalse(in_span(rref(Ho), v), key)
    def test_planted_tampered_witness_rejected(self):
        w = json.load(open(os.path.join(DATA, 'weight12_witnesses.json')))['144Zwt12']
        r = analyze(*CODES['144']); sup = list(w['support']); sup[0] = (sup[0] + 1) % 144
        v = sum(1 << i for i in set(sup))
        self.assertFalse(all(par(h & v) == 0 for h in r['HX']) and not in_span(rref(r['HZ']), v))
    def test_planted_mutated_code_changes_parameters(self):
        l, m, A, B = CODES['144']; r = analyze(l, m, [(0, 0), (2, 1), (5, 3), (9, 5)], B)
        self.assertNotEqual(r['k'], 16)
    def test_cnf_finds_logical_in_mutated_code_when_solver_present(self):
        cad = shutil.which(os.environ.get('CADICAL', 'cadical'))
        if not cad: self.skipTest('no cadical')
        import subprocess, tempfile
        from bb_lowerbound import solve
        l, m, A, B = CODES['144']; r = analyze(l, m, [(0, 0), (2, 1), (5, 3), (9, 5)], B); n = r['n']
        L = logicals(r['HZ'], r['HX'], n); res = solve(r['HX'], L, n, 11, [], 'unittest_mut', 120, drat=False)
        self.assertEqual(res['status'], 'SAT'); self.assertLessEqual(res['wt'], 11)
    def test_recorded_cubes_all_unsat_verified(self):
        c = json.load(open(os.path.join(DATA, 'bb144_no_logical_below_12_cubes.json')))
        self.assertEqual(len(c), 160); self.assertTrue(all(x['status'] == 'UNSAT' and x['drat_verified'] for x in c))
if __name__ == '__main__': unittest.main()
