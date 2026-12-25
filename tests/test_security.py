"""Regression tests for the original AFTA catalog and new multi-profile reports."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'afta-security'
sys.path.insert(0, str(SKILL / 'scripts'))
import afta
import security

CATALOG = afta.read(afta.CATALOG_PATH)
PROFILE = afta.read(SKILL / 'assets/project-profile.json')
PROFILE.update(project='Synthetic test', revision='test-1', environment='test', scope='Example')

class SecurityTests(unittest.TestCase):
    def test_afta_catalog_fingerprint_and_sizes(self):
        self.assertEqual(hashlib.sha256(afta.CATALOG_PATH.read_bytes()).hexdigest(),
                         '496375572e31c0142cee1e843853adb19fda2536e3bdda5f76ac2092be12502e')
        self.assertEqual(len(CATALOG['requirements']), 79)
        self.assertEqual(sum(len(x['details']) for x in CATALOG['requirements']), 307)
        legacy = afta.initialize(PROFILE, CATALOG)
        self.assertEqual(afta.validate(legacy, CATALOG), [])
        combined = security.initialize(PROFILE, ['afta'], None)
        self.assertEqual(combined['afta_assessment'], legacy)
        self.assertEqual(security.validate(combined), [])

    def test_asvs_cumulative_and_source(self):
        self.assertEqual(hashlib.sha256(security.ASVS.read_bytes()).hexdigest(),
                         '98c8fe911b9edb403af8ee05d3ce8201ecac2659e313b053890a62847cdcf680')
        prev = set()
        for level, count in [(1, 70), (2, 253), (3, 345)]:
            data = security.catalogs(['owasp-asvs'], level)['owasp-asvs']['controls']
            ids = {x['id'] for x in data}
            self.assertEqual(len(ids), count)
            self.assertTrue(prev <= ids)
            prev = ids

    def test_all_profiles_and_pending_default(self):
        combined = security.initialize(PROFILE, list(security.PROFILES), 3)
        self.assertEqual(len(combined['controls']), 375)
        self.assertTrue(all(x['status'] == 'needs_review' for x in combined['controls']))
        self.assertEqual(security.validate(combined), [])
        self.assertIn('needs_review', security.render(combined))
        self.assertEqual(len(security.catalogs(['owasp-llm'], None)['owasp-llm']['controls']), 10)

    def test_invalid_selection(self):
        for profiles, level in [(['owasp-asvs'], None), (['owasp-web'], 1), (['owasp-web']*2, None), ([], None), (['unknown'], None)]:
            with self.subTest(profiles=profiles, level=level):
                with self.assertRaises(ValueError):
                    security.initialize(PROFILE, profiles, level)

    def test_evidence_and_coverage_rejection(self):
        base = security.initialize(PROFILE, ['owasp-web'], None)
        for modify in [
            lambda r: r['controls'][0].update(status='satisfied', applicable=True),
            lambda r: r['controls'].pop(),
            lambda r: r['controls'].append(r['controls'][0]),
            lambda r: r['baselines']['owasp-web'].update(sha256='invalid'),
            lambda r: r['controls'][0].update(status='not_applicable', applicable=None),
        ]:
            with self.subTest(modify=modify):
                report = copy.deepcopy(base); modify(report)
                self.assertTrue(security.validate(report))

    def test_finding_refs_and_dedup(self):
        report = security.initialize(PROFILE, ['owasp-llm','owasp-agentic','threat-modeling'], None)
        report['threat_model']['risks'] = ['TM-001']
        evidence = [{'kind':'document','reference':'design.md:1','observation':'Example design claim, not runtime test.'}]
        report['findings'] = [{'id':'SEC-001','root_cause':'Missing scoped grant design','component':'tool runner',
            'impact':'Potential data exposure','likelihood':'Depends on untrusted input',
            'remediation':'Design explicit grants','verification':'Review and negative test',
            'evidence':evidence, 'references':['owasp-llm/LLM03:2026','owasp-agentic/ASI03:2026','threat-modeling/TM-001']}]
        self.assertEqual(security.validate(report), [])
        self.assertIn('SEC-001', security.render(report))
        report['findings'][0]['references'].append('owasp-llm/LLM99:2026')
        self.assertTrue(security.validate(report))

    def test_cli_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            profile, report, md = temp/'profile.json', temp/'report.json', temp/'report.md'
            profile.write_text(json.dumps(PROFILE))
            base = [sys.executable, str(SKILL/'scripts/security.py')]
            init = base + ['init','--profile',str(profile),'--profiles','owasp-agentic','--out',str(report)]
            for cmd in (init, base+['validate',str(report)], base+['render',str(report),'--out',str(md)]):
                result = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            before = report.read_bytes()
            self.assertNotEqual(subprocess.run(init, capture_output=True).returncode, 0)
            self.assertEqual(before, report.read_bytes())
            self.assertIn('Unified security assessment', md.read_text())

if __name__ == '__main__':
    unittest.main()
