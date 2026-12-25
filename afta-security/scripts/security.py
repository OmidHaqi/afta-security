#!/usr/bin/env python3
"""Offline multi-profile report scaffolding; does not scan or certify software."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys
import afta

ROOT = Path(__file__).resolve().parents[1]
ASVS = ROOT / 'references/owasp/asvs-5.0.0-en.csv'
RISKS = ROOT / 'references/owasp/risk-catalog.json'
PROFILES = ('afta', 'owasp-web', 'owasp-asvs', 'owasp-llm', 'owasp-agentic', 'threat-modeling')
VERIFICATION = {'not_run', 'static', 'tested', 'mixed'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalogs(selected, level):
    """Return exact versioned source IDs for the requested profile scope."""
    result = {}
    risk_catalog = {p['id']: p for p in afta.read(RISKS)}
    for profile in selected:
        if profile in risk_catalog:
            p = risk_catalog[profile]
            result[profile] = {'version': p['version'], 'sha256': digest(RISKS),
                               'kind': p['kind'], 'controls': p['controls']}
        elif profile == 'owasp-asvs':
            if type(level) is not int or level not in (1, 2, 3):
                raise ValueError('ASVS level 1, 2 or 3 is required')
            with ASVS.open(encoding='utf-8-sig', newline='') as f:
                rows = [{'id': 'v5.0.0-' + r['req_id'].removeprefix('V'),
                         'title': r['chapter_name'], 'question': r['req_description'],
                         'level': int(r['L'])}
                        for r in csv.DictReader(f) if int(r['L']) <= level]
            result[profile] = {'version': '5.0.0', 'sha256': digest(ASVS),
                               'kind': 'verification_requirements', 'controls': rows}
    return result


def selection_errors(selected, level):
    if (not isinstance(selected, list) or not selected or
            not all(isinstance(p, str) and p in PROFILES for p in selected) or
            len(set(selected)) != len(selected)):
        return ['profiles must be a nonempty list of unique known profiles']
    if 'owasp-asvs' in selected:
        if type(level) is not int or level not in (1, 2, 3):
            return ['ASVS requires an explicit level 1, 2 or 3']
    elif level is not None:
        return ['ASVS level supplied without ASVS profile']
    return []


def project_errors(project):
    if not isinstance(project, dict):
        return ['project must be an object']
    return [f'project.{k}: required' for k in ('project', 'revision', 'environment', 'scope')
            if not afta.nonempty(project.get(k))]


def initialize(project, profiles, level):
    errors = selection_errors(profiles, level) + project_errors(project)
    if errors:
        raise ValueError('\n'.join(errors))
    catalog = catalogs(profiles, level)
    report = {
        'schema_version': 1, 'project': project, 'profiles': profiles,
        'asvs_level': level, 'asvs_level_rationale': '',
        'profile_rationales': {p: '' for p in profiles},
        'assessment_date': '',
        'baselines': {p: {k: v for k, v in data.items() if k != 'controls'}
                      for p, data in catalog.items()},
        'controls': [],
        'afta_assessment': None, 'threat_model': None, 'findings': []
    }
    for p, data in catalog.items():
        for control in data['controls']:
            report['controls'].append({
                'profile': p, 'id': control['id'], 'status': 'needs_review',
                'applicable': None, 'rationale': 'Pending assessment.',
                'evidence': [], 'verification': 'not_run', 'verification_notes': '',
                'next_action': 'Review source and scoped evidence.'
            })
    if 'afta' in profiles:
        legacy = afta.read(afta.CATALOG_PATH)
        errors = afta.profile_errors(project, legacy)
        if errors:
            raise ValueError('\n'.join(errors))
        report['afta_assessment'] = afta.initialize(project, legacy)
    if 'threat-modeling' in profiles:
        report['threat_model'] = {'reference': '', 'status': 'needs_review',
                                  'scope': project['scope'], 'summary': 'Pending threat model.',
                                  'evidence': [], 'risks': []}
    return report


def validate(report):
    if not isinstance(report, dict):
        return ['report must be an object']
    errors = []
    if report.get('schema_version') != 1:
        errors.append('unsupported schema_version')
    selected, level = report.get('profiles'), report.get('asvs_level')
    errors += project_errors(report.get('project')) + selection_errors(selected, level)
    if errors:
        return errors
    catalog = catalogs(selected, level)
    expected_baselines = {p: {k: v for k, v in data.items() if k != 'controls'}
                          for p, data in catalog.items()}
    if report.get('baselines') != expected_baselines:
        errors.append('profile baseline fingerprint mismatch; migrate explicitly')
    rationale = report.get('profile_rationales')
    if not isinstance(rationale, dict) or set(rationale) != set(selected) or not all(isinstance(x, str) for x in rationale.values()):
        errors.append('profile_rationales must contain every selected profile')
    if not isinstance(report.get('asvs_level_rationale'), str):
        errors.append('ASVS level rationale must be a string')
    expected = {(p, c['id']) for p, data in catalog.items() for c in data['controls']}
    controls = report.get('controls')
    if not isinstance(controls, list):
        return errors + ['controls must be a list']
    seen = set()
    for row in controls:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ('profile', 'id')):
            errors.append('invalid control row')
            continue
        key = (row['profile'], row['id'])
        if key in seen or key not in expected:
            errors.append(f'{key}: duplicate or unexpected ID')
        seen.add(key)
        label = '/'.join(key)
        status, applies = row.get('status'), row.get('applicable')
        if not isinstance(status, str) or status not in afta.STATUSES:
            errors.append(f'{label}: invalid status')
            continue
        if applies is not None and type(applies) is not bool:
            errors.append(f'{label}: applicable must be true, false or null')
        if not afta.nonempty(row.get('rationale')):
            errors.append(f'{label}: rationale required')
        verification = row.get('verification')
        if not isinstance(verification, str) or verification not in VERIFICATION:
            errors.append(f'{label}: invalid verification')
        if not isinstance(row.get('verification_notes'), str):
            errors.append(f'{label}: verification notes must be a string')
        evidence = row.get('evidence')
        if not isinstance(evidence, list):
            errors.append(f'{label}: evidence must be a list')
        elif evidence or status != 'needs_review':
            errors += afta.evidence_errors(evidence, label)
        if status in ('satisfied', 'not_satisfied') and applies is not True:
            errors.append(f'{label}: assessed status requires true applicability')
        if status == 'not_applicable' and applies is not False:
            errors.append(f'{label}: not_applicable requires false applicability')
        if status == 'satisfied' and (verification == 'not_run' or not afta.nonempty(row.get('verification_notes'))):
            errors.append(f'{label}: satisfied requires verification and notes')
        if status in ('needs_review', 'not_satisfied') and not afta.nonempty(row.get('next_action')):
            errors.append(f'{label}: next action required')
    if seen != expected:
        errors.append('controls must include every selected source ID exactly once')
    legacy = report.get('afta_assessment')
    if 'afta' in selected:
        errors += afta.validate(legacy, afta.read(afta.CATALOG_PATH))
        if isinstance(legacy, dict) and legacy.get('profile') != report.get('project'):
            errors.append('AFTA assessment project differs from combined report')
    elif legacy is not None:
        errors.append('AFTA assessment present without AFTA profile')
    valid_refs = {f'{p}/{id_}' for p, id_ in expected}
    if 'afta' in selected:
        valid_refs |= {f"afta/{r['id']}" for r in afta.read(afta.CATALOG_PATH)['requirements']}
    tm = report.get('threat_model')
    if 'threat-modeling' in selected:
        if not isinstance(tm, dict):
            errors.append('threat_model object required')
        else:
            status = tm.get('status')
            if status not in ('needs_review', 'documented'):
                errors.append('threat_model.status must be needs_review or documented')
            if not afta.nonempty(tm.get('scope')) or not afta.nonempty(tm.get('summary')):
                errors.append('threat model scope and summary required')
            if status == 'documented':
                if not afta.nonempty(tm.get('reference')):
                    errors.append('documented threat model requires a reference')
                errors += afta.evidence_errors(tm.get('evidence'), 'threat model')
            elif tm.get('evidence'):
                errors += afta.evidence_errors(tm['evidence'], 'threat model')
            risks = tm.get('risks')
            if not isinstance(risks, list) or not all(afta.nonempty(r) for r in risks) or len(set(risks)) != len(risks):
                errors.append('threat_model.risks must contain unique threat IDs')
            else:
                valid_refs |= {f'threat-modeling/{risk}' for risk in risks}
    elif tm is not None:
        errors.append('threat_model present without selected profile')
    findings = report.get('findings')
    if not isinstance(findings, list):
        return errors + ['findings must be a list']
    finding_ids = set()
    for finding in findings:
        if not isinstance(finding, dict):
            errors.append('invalid finding')
            continue
        id_ = finding.get('id')
        if not afta.nonempty(id_) or id_ in finding_ids:
            errors.append('finding requires a unique ID')
        else:
            finding_ids.add(id_)
        for key in ('root_cause', 'component', 'impact', 'likelihood', 'remediation', 'verification'):
            if not afta.nonempty(finding.get(key)):
                errors.append(f'{id_}: {key} required')
        refs = finding.get('references')
        if not isinstance(refs, list) or not refs or not all(isinstance(r, str) and r in valid_refs for r in refs):
            errors.append(f'{id_}: reference selected versioned control IDs or threat IDs')
        elif len(set(refs)) != len(refs):
            errors.append(f'{id_}: duplicate references')
        errors += afta.evidence_errors(finding.get('evidence'), f'finding {id_}')
    return errors


def render(report):
    project = report['project']
    out = ['# Unified security assessment', '',
           'Engineering assessment; not certification or proof of security.', '',
           f"Project: {project['project']} | revision: {project['revision']} | environment: {project['environment']}",
           f"Scope: {project['scope']}", '', '## Profile coverage', '',
           '| Profile | Baseline | Total | Satisfied | Not satisfied | Needs review | Not applicable |',
           '|---|---|---:|---:|---:|---:|---:|']
    for p in report['profiles']:
        if p == 'threat-modeling':
            continue
        rows = (report['afta_assessment']['requirements'] if p == 'afta' else
                [r for r in report['controls'] if r['profile'] == p])
        version = 'AFTA 1.9' if p == 'afta' else report['baselines'][p]['version']
        if p == 'owasp-asvs':
            version += f" L{report['asvs_level']}"
        counts = Counter(r['status'] for r in rows)
        out.append(f"| {p} | {version} | {len(rows)} | " + ' | '.join(str(counts[k]) for k in
                   ('satisfied', 'not_satisfied', 'needs_review', 'not_applicable')) + ' |')
    out += ['', 'Risk-list counts describe scoped screening only, not verified compliance.',
            '', '## Scope decisions', '']
    for p, decision in report['profile_rationales'].items():
        out.append(f'- {p}: {decision or "Pending decision"}')
    if report['asvs_level'] is not None:
        out.append('- ASVS level rationale: ' + (report['asvs_level_rationale'] or 'Pending decision'))
    if report['threat_model']:
        tm = report['threat_model']
        out += ['', '## Threat model', '', f"{tm['status']}: {tm['summary']}",
                f"Reference: {tm['reference'] or 'Pending'}", f"Scope: {tm['scope']}",
                'Risk IDs: ' + (', '.join(tm['risks']) or 'Pending')]
    out += ['', '## Consolidated findings', '']
    for f in report['findings']:
        out += [f"### {f['id']}: {f['root_cause']}", '',
                f"Component: {f['component']}",
                'Related controls/threats: ' + ', '.join(f['references']),
                f"Impact: {f['impact']}", f"Likelihood: {f['likelihood']}",
                f"Remediation: {f['remediation']}", f"Verification: {f['verification']}",
                f"Owner: {f.get('owner') or 'Unassigned'}; due: {f.get('due') or 'Unassigned'}",
                f"Residual risk: {f.get('residual_risk') or 'Pending'}"]
        out.extend(f"- {e['kind']} / {e['reference']}: {e['observation']}" for e in f['evidence'])
        out.append('')
    out += ['', '## OWASP control screening and evidence', '']
    for row in report['controls']:
        out += [f"### {row['profile']}/{row['id']}", '',
                f"{row['status']} — {row['rationale']}",
                f"Verification: {row['verification']} — {row['verification_notes']}",
                f"Next action: {row['next_action']}"]
        out.extend(f"- {e['kind']} / {e['reference']}: {e['observation']}" for e in row['evidence'])
        out.append('')
    if report['afta_assessment']:
        out += ['', '## AFTA detailed assessment (legacy format)', '', afta.render(report['afta_assessment'], afta.read(afta.CATALOG_PATH))]
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    ls = sub.add_parser('list')
    ls.add_argument('--profile', choices=PROFILES)
    ls.add_argument('--asvs-level', choices=(1, 2, 3), type=int)
    ini = sub.add_parser('init')
    ini.add_argument('--profile', required=True, help='JSON project facts (AFTA template if selected)')
    ini.add_argument('--profiles', nargs='+', choices=PROFILES, required=True)
    ini.add_argument('--asvs-level', choices=(1, 2, 3), type=int)
    ini.add_argument('--out', required=True)
    val = sub.add_parser('validate'); val.add_argument('report')
    ren = sub.add_parser('render'); ren.add_argument('report'); ren.add_argument('--out', required=True)
    args = parser.parse_args()
    if args.command == 'list':
        if args.profile is None:
            print('\n'.join(PROFILES))
        elif args.profile == 'afta':
            print('\n'.join(r['id'] for r in afta.read(afta.CATALOG_PATH)['requirements']))
        elif args.profile == 'threat-modeling':
            print('See references/threat-modeling.md and assets/threat-model-template.md')
        else:
            p = catalogs([args.profile], args.asvs_level)[args.profile]
            for control in p['controls']:
                print(f"{control['id']}\t{control['title']}\t{control['question']}")
    elif args.command == 'init':
        report = initialize(afta.read(args.profile), args.profiles, args.asvs_level)
        afta.write_new(args.out, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        print(f'Created {args.out}; assessment pending.')
    else:
        report = afta.read(args.report)
        errors = validate(report)
        if errors:
            raise ValueError('\n'.join(errors))
        if args.command == 'render':
            afta.write_new(args.out, render(report))
        print('Valid report structure; evidence and security conclusions require review.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)
