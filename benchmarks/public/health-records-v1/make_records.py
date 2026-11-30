#!/usr/bin/env python3
"""Turn a Synthea FHIR R4 cohort into records.json, the builder's input.

Standard library only. Reads the patient bundles Synthea wrote (one JSON file per person) and the
manifest.json that Opening-Science/opentwin-synthea's generate.sh leaves beside them, and writes one
compact record per selected person: who they are, active conditions, active medicines, allergies and
the results of their most recent visits for the analytes listed in config.json.

    python make_records.py SYNTHEA_OUT_DIR [--out records.json] [--recipe-commit SHA]

Every person here is made up by Synthea. This script reads the patient bundles, the manifest.json
beside them and config.json, and nothing else. The rules, all of them fixed:
  - living people only (no deceasedDateTime);
  - a visit is one calendar day, as the time stamp of a result writes it, with at least
    `min_analytes_per_visit` of the listed laboratory analytes; the listed vital signs are kept when a
    visit has them and do not count towards that number;
  - a person needs at least `min_visits` such visits; the newest `visits_per_record` are kept;
  - people are ordered by sha256("<set name>|<seed>|record|<synthea id>") and the first `records` are
    kept; how many people each rule left out is recorded in the output under `selection`;
  - a value is rounded half up to the analyte's `decimals` and stored as text, so a prompt, a gold
    answer and a rule all read the same characters;
  - a day with two values of one analyte keeps the first in bundle order;
  - the unit of every value read is checked against the units config.json accepts for its analyte,
    and an unknown unit stops the run, because the prompts print the unit from config.json;
  - active conditions are the ones Synthea marks active and names as a disorder. Synthea never closes
    some acute episodes: one whose name matches `records.acute_condition_patterns` is left out once
    it began more than `records.acute_condition_days` before the person's last kept visit;
  - active medicines are the active medication requests, one per name; allergies are all recorded
    allergies, whatever their status.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUFFIX = re.compile(r'\s*\((disorder|finding|situation|procedure|person|environment|substance|organism|qualifier value|'
                    r'regime/therapy|morphologic abnormality)\)$')


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def quant(value, decimals):
    """Round half up to a fixed number of decimals and return text."""
    return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP))


def day(stamp):
    return stamp[:10]


def clean(text):
    return SUFFIX.sub('', text).strip()


def frequency(dosage):
    repeat = (dosage or {}).get('timing', {}).get('repeat', {})
    key = (repeat.get('frequency'), repeat.get('period'), repeat.get('periodUnit'))
    return {(1, 1.0, 'd'): 'once daily', (2, 1.0, 'd'): 'twice daily', (3, 1.0, 'd'): 'three times daily',
            (4, 1.0, 'd'): 'four times daily'}.get(key)


def read_person(path, config, by_loinc):
    bundle = json.loads(path.read_text(encoding='utf-8'))
    resources = [entry['resource'] for entry in bundle['entry']]
    patient = next(r for r in resources if r['resourceType'] == 'Patient')
    if patient.get('deceasedDateTime'):
        return None, 'deceased'
    official = next(n for n in patient['name'] if n.get('use') == 'official')
    address = patient['address'][0]
    identifiers = {i.get('type', {}).get('text'): i['value'] for i in patient['identifier']}
    encounters = {r['id']: r for r in resources if r['resourceType'] == 'Encounter'}

    visits = {}
    for r in resources:
        if r['resourceType'] != 'Observation' or r.get('status') != 'final':
            continue
        parts = r.get('component') or [r]
        for part in parts:
            code = part['code']['coding'][0]['code']
            analyte = by_loinc.get(code)
            if analyte is None or 'valueQuantity' not in part:
                continue
            spec, unit = config['analytes'][analyte], part['valueQuantity'].get('code')
            if unit not in spec.get('ucum', [spec['unit']]):
                raise ValueError(f"{path.name}: {analyte} ({code}) is reported in {unit!r}, a unit config.json does not accept for it")
            visit = visits.setdefault(day(r['effectiveDateTime']), {'encounter': r.get('encounter', {}).get('reference', ''), 'results': {}})
            # One value per analyte and day: the first in bundle order.
            visit['results'].setdefault(analyte, [quant(part['valueQuantity']['value'], config['analytes'][analyte]['decimals']), code])
    kept = []
    for when in sorted(visits):
        visit = visits[when]
        labs = [a for a in visit['results'] if not config['analytes'][a].get('vital')]
        if len(labs) < config['caps']['min_analytes_per_visit']:
            continue
        encounter = encounters.get(visit['encounter'].replace('urn:uuid:', ''), {})
        kind = clean((encounter.get('type') or [{}])[0].get('text', 'visit')).lower()
        ordered = [a for a in config['analytes'] if a in visit['results']]
        # analyte -> [value as text, LOINC code]; the unit is the analyte's in config.json.
        kept.append({'date': when, 'type': kind, 'results': {a: visit['results'][a] for a in ordered}})
    if len(kept) < config['caps']['min_visits']:
        return None, 'too few visits with results'
    kept = kept[-config['caps']['visits_per_record']:]

    conditions, seen = [], set()
    acute, last = config['records'], date.fromisoformat(kept[-1]['date'])
    for r in resources:
        if r['resourceType'] != 'Condition' or r['clinicalStatus']['coding'][0]['code'] != 'active':
            continue
        text = r['code'].get('text', '')
        if not text.endswith('(disorder)') or clean(text) in seen:
            continue
        since = day(r.get('onsetDateTime') or r['recordedDate'])
        # An acute episode that Synthea left open: not an active condition a year and more later.
        if (any(re.search(pattern, clean(text)) for pattern in acute['acute_condition_patterns'])
                and (last - date.fromisoformat(since)).days > acute['acute_condition_days']):
            continue
        seen.add(clean(text))
        conditions.append({'name': clean(text), 'since': since})
    conditions.sort(key=lambda c: (c['since'], c['name']))

    medicines, seen = [], set()
    for r in sorted((r for r in resources if r['resourceType'] == 'MedicationRequest'), key=lambda r: r['authoredOn']):
        name = r.get('medicationCodeableConcept', {}).get('text')
        if r['status'] != 'active' or not name or name in seen:
            continue
        seen.add(name)
        medicines.append({'name': name, 'frequency': frequency((r.get('dosageInstruction') or [None])[0]), 'since': day(r['authoredOn'])})

    allergies = sorted({clean(r['code'].get('text', '')) for r in resources
                        if r['resourceType'] == 'AllergyIntolerance' and r.get('code', {}).get('text')})

    return {
        'synthea_id': patient['id'],
        'name': {'prefix': (official.get('prefix') or [''])[0], 'given': official['given'][0], 'family': official['family']},
        'birth_date': patient['birthDate'],
        'sex': patient['gender'],
        'address': {'line': address['line'][0], 'city': address['city'], 'state': address['state']},
        'phone': (patient.get('telecom') or [{}])[0].get('value', ''),
        'ssn': identifiers.get('Social Security Number', ''),
        'conditions': conditions,
        'medications': medicines,
        'allergies': allergies,
        'visits': kept,
    }, None


def make(source, config, recipe_commit=None):
    by_loinc = {code: key for key, spec in config['analytes'].items() for code in spec['loinc']}
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    people, skipped = [], {}
    for path in sorted((source / 'fhir').glob('*.json')):
        if path.name.startswith(('hospitalInformation', 'practitionerInformation')):
            continue
        person, why = read_person(path, config, by_loinc)
        if person is None:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        people.append(person)
    people.sort(key=lambda p: sha(f"{config['name']}|{config['seed']}|record|{p['synthea_id']}"))
    over = max(0, len(people) - config['caps']['records'])
    if over:
        skipped['over the record cap, by sha256 order'] = over
    people = people[:config['caps']['records']]
    for number, person in enumerate(people, 1):
        person['id'] = f'p{number:03d}'
    people = [{'id': p['id'], **{k: v for k, v in p.items() if k != 'id'}} for p in people]
    return {
        'schema': 'health-records-v1.records',
        'synthetic': True,
        'source': {
            'generator': 'Synthea',
            'synthea_version': manifest['syntheaVersion'],
            'synthea_jar_sha256': manifest['jarSha256'],
            'recipe': 'https://github.com/Opening-Science/opentwin-synthea generate.sh',
            'recipe_commit': recipe_commit,
            'recipe_config_hash': manifest['configHash'],
            'seed': manifest['seed'],
            'clinician_seed': manifest['clinicianSeed'],
            'population': manifest['population'],
            'state': manifest['state'],
            'age': manifest['age'],
            'reference_date': manifest['referenceDate'],
            'end_date': manifest['endDate'],
            'patient_file_count': manifest['patientFileCount'],
            'fhir_content_sha256': manifest['fhirContentSha256'],
        },
        'selection': {'kept': len(people), 'skipped': dict(sorted(skipped.items()))},
        'records': people,
    }


def dump(data):
    """One record per line, so the file stays small and a changed record is one changed line."""
    head = {k: v for k, v in data.items() if k != 'records'}
    lines = [json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in data['records']]
    return json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "records": [\n' + ',\n'.join(lines) + '\n ]\n}\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('source', type=Path, help='the folder generate.sh wrote: fhir/ and manifest.json')
    parser.add_argument('--out', type=Path, default=HERE / 'records.json')
    parser.add_argument('--recipe-commit', help='commit of opentwin-synthea whose generate.sh was run')
    args = parser.parse_args(argv)
    if sys.version_info < (3, 10):
        sys.exit('make_records.py needs Python 3.10 or newer')
    config = json.loads((HERE / 'config.json').read_text(encoding='utf-8'))
    text = dump(make(args.source, config, args.recipe_commit))
    with open(args.out, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    print(f'{args.out}: {len(json.loads(text)["records"])} records, sha256 {sha(text)}')


if __name__ == '__main__':
    sys.exit(main())
