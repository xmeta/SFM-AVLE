"""Export/replay the public-development pilot's exact JSON records, not the local log."""
import argparse
from pathlib import Path
from . import local_world_pilot as pilot


def replay(plan, pin, records):
    start = pilot.strict_json(records['start.json'])
    summary = pilot.strict_json(records['summary.json'])
    pilot.require(start['plan_sha256'] == summary['plan_sha256'] == pin, 'plan pin')
    contract = pilot.strict_json(pilot.CONTRACT.read_bytes())
    pilot.require(start['protocol'] == plan['protocol'] and
                  start['model_sha256'] == contract['model']['model_sha256'] and
                  start['server_sha256'] == contract['model']['server_sha256'] and
                  start['server_args'] == contract['model']['server_args'], 'runtime pins')
    used = {'start.json', 'summary.json'}
    attempts, responses = [], {}
    for i, req in enumerate(plan['requests']):
        name, response_name = f'{i:02d}-attempt.json', f'{i:02d}-response.json'
        if name not in records:
            break
        used.add(name)
        attempt = pilot.strict_json(records[name])
        pilot.require(attempt['sequence'] == i and attempt['arm'] == req['arm'] and
                      attempt['wire_sha256'] == req['wire_sha256'], 'attempt binding')
        attempts.append(attempt)
        if response_name in records:
            used.add(response_name)
            raw = records[response_name]
            pilot.require(attempt['response_sha256'] == pilot.digest(raw) and
                          attempt['response_bytes'] == len(raw), 'response binding')
        else:
            raw = None
            pilot.require('response_sha256' not in attempt, 'missing response')
        if attempt['state'] == 'OBSERVED':
            pilot.require(raw is not None and attempt['http_status'] == 200, 'observed response')
            responses[req['arm']] = raw
        else:
            pilot.require(attempt['state'] == 'FAILED', 'attempt state')
            break
    pilot.require(set(records) == used and summary['attempts'] == attempts, 'attempt inventory')
    if summary['run_status'] == 'COMPLETE':
        pilot.require(len(responses) == len(plan['requests']), 'complete census')
    else:
        pilot.require(summary['run_status'].startswith('STOPPED-'), 'run status')
    expected = pilot.summarize(plan, responses)
    pilot.require(all(summary[k] == v for k, v in expected.items()), 'summary mismatch')
    return expected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--pin', required=True)
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--export-run', type=Path)
    a = p.parse_args()
    plan = pilot.verified_plan(a.plan, a.pin)
    if a.export_run is not None:
        paths = [a.export_run / n for n in ('start.json', 'summary.json')]
        paths += [a.export_run / f'{i:02d}-{kind}.json' for i in range(len(plan['requests']))
                  for kind in ('attempt', 'response') if (a.export_run / f'{i:02d}-{kind}.json').is_file()]
        records = {path.name: path.read_bytes() for path in paths}
        result = replay(plan, a.pin, records)
        pilot.write(a.evidence, {'plan_sha256': a.pin, 'records': {
            name: {'sha256': pilot.digest(raw), 'utf8': raw.decode('utf-8')}
            for name, raw in records.items()}})
    else:
        package = pilot.strict_json(a.evidence.read_bytes())
        pilot.require(package['plan_sha256'] == a.pin, 'package pin')
        records = {name: entry['utf8'].encode('utf-8') for name, entry in package['records'].items()}
        pilot.require(all(pilot.digest(raw) == package['records'][name]['sha256']
                          for name, raw in records.items()), 'record digest')
        result = replay(plan, a.pin, records)
    print(pilot.encoded(result).decode(), end='')


if __name__ == '__main__':
    main()
