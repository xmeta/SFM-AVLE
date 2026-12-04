"""Read-only join of pinned public placement and dependency evidence."""
import hashlib
import json
from collections import Counter
from pathlib import Path

PINS = {
    9: '84895964a8ea740e8d7485cd31d7c32c6b0fc51a1959d75a9dc2940ed145c40b',
    10: '22f8a28f8ddc5d0664791f95ce75849745c296576019afc1574ba756f55aa496',
}


def _require(condition):
    if not condition:
        raise ValueError('public placement/dependency evidence mismatch')


def _decode(raw, version):
    _require(hashlib.sha256(raw).hexdigest() == PINS[version])
    return json.loads(raw)


def _join(v9, v10):
    a, b = v9['admission'], v10['admission']
    _require(v10['prior_progress_sha256'] == PINS[9])
    _require(b['prior_admission_sha256'] == v9['admission_sha256'])
    _require(a['binding_sha256'] == b['binding_sha256'])
    _require(all(x['fixed_180_contract_unchanged'] is True and
                 x['startup_authorized'] is False and x['evaluation_posts'] == 0
                 for x in (a, b)))
    files = a['placement']['hypothetical_new_layout_files']
    by_name = {f['name']: f for f in files}
    _require(len(files) == len(by_name) == 44)
    _require(all(f['fresh_target_confirmed_bytes'] == 0 and
                 f['current_transfer_authorized'] is False for f in files))
    _require(sum(f['pin']['bytes'] for f in files) == a['placement']['fresh_layout_payload_bytes'])
    placement = a['placement']
    _require(sum(f['future_chunk_count'] for f in files)==placement['future_chunk_count']==3147
             and sum(f['future_total_logical_bytes'] for f in files)==placement['future_total_logical_bytes']==19672008960
             and sum(f['future_copy_calls_minimum'] for f in files)==placement['future_copy_calls_minimum']==811
             and sum(f['future_whole_hash_calls_minimum'] for f in files)==placement['future_whole_hash_calls_minimum']==811)
    d = b['dependencies']
    edges = d['edge_rows']
    roots = {'llama-server', 'libggml-cuda.so'}
    _require({r['root'] for r in d['roots']} == roots)
    _require(len(edges) == d['edge_count'] == 114 and
             len({(e['root'], e['consumer'], e['needed']) for e in edges}) == 114)
    _require(sum(e['version_label_matches'] + e['version_label_missing'] for e in edges) == d['version_labels_bound'] == 413)
    _require(dict(Counter(e['conditional_policy'] for e in edges)) == d['edge_policy_counts'])
    _require(all(e['root'] in roots and e['eligible_for_actual_selection'] is False for e in edges))
    local = d['dynamic_metadata']['rows']
    _require(set(local)==set(a['dependency_plan']['paired_required_local_names']))
    for name, row in local.items():
        _require(name in by_name and row['pin'] == by_name[name]['pin'])
        _require(row['name']==name and row['soname'] in (None,name))
        for root in roots:
            consumer_edges=[e for e in edges if e['root']==root and e['consumer']==name]
            if consumer_edges:
                _require([e['needed'] for e in consumer_edges]==row['needed'])
    for e in edges:
        if e['needed'] in local:
            _require(e['provider']==e['needed'])
        if e['conditional_policy']=='EXACT-LOCAL-CANDIDATE-CONDITIONAL':
            _require(e['needed'] in local and by_name[e['needed']]['prior_in_partial_flat'] is True)
        if e['conditional_policy']=='EXACT-LOCAL-ABSENT-NO-FALLBACK':
            _require(e['needed'] in local and by_name[e['needed']]['prior_in_partial_flat'] is False)
        _require(type(e['version_label_missing']) is int and e['version_label_missing']==0)
    _require(sum(e['direct_versioned_symbol_missing'] for e in edges)==d['direct_symbol_missing']==173)
    _require(d['direct_symbol_matches']==3771 and d['actual_loader_verified'] is False
             and d['fallback_authorized'] is False)
    groups = {}
    for f in files:
        groups.setdefault(f['pin']['sha256'], []).append(f['name'])
    scope = a['conditional_symbol_scope']['scope_rows']
    _require(all(r['selected_provider'] is None for r in scope))
    symbol_rows = a['symbol_observation']['rows']
    by_symbol = {(r['consumer'],r['symbol_sha256'],r['binding']):r for r in symbol_rows}
    _require(len(by_symbol)==len(symbol_rows)==b['prior_unversioned_rela_count']==22)
    _require(len(scope)==25 and all((r['consumer_content_representative'],r['symbol_sha256'],r['binding'])
                                  in by_symbol for r in scope))
    obligations = []
    for name, f in sorted(by_name.items()):
        incoming = [e for e in edges if e['needed'] == name]
        outgoing = [e for e in edges if e['consumer'] == name]
        aliases = sorted(groups[f['pin']['sha256']])
        conditional = [r for r in scope if r['consumer_content_representative'] in aliases]
        # Alias rows share content-level obligations, not additive evidence.
        symbols = [r for r in symbol_rows if r['consumer'] in aliases]
        missing = sum(e['conditional_policy'] == 'EXACT-LOCAL-ABSENT-NO-FALLBACK' for e in incoming)
        obligations.append({'name': name, 'pin': f['pin'], 'same_content_names': aliases,
                            'incoming_edges': len(incoming), 'outgoing_edges': len(outgoing),
                            'absent_required_name_edges': missing,
                            'outgoing_direct_missing_edge_counts': sum(e['direct_versioned_symbol_missing'] for e in outgoing),
                            'conditional_scope_rows': len(conditional),
                            'scope_binding_counts': dict(Counter(str(r['binding']) for r in conditional)),
                            'scope_classifications': dict(Counter(r['classification'] for r in conditional)),
                            'content_symbol_visibility_counts': dict(Counter(str(r['visibility']) for r in symbols)),
                            'content_weak_obligations': sum(r['binding']==2 for r in symbols),
                            'content_strong_obligations': sum(r['binding']==1 for r in symbols),
                            'content_hidden_obligations': sum(r['hidden'] is True for r in symbols),
                            'content_obligations_nonadditive_across_aliases': True,
                            'incoming_version_label_missing': sum(e['version_label_missing'] for e in incoming),
                            'outgoing_edge_policies': dict(Counter(e['conditional_policy'] for e in outgoing)),
                            'observed_dynamic_policy': d['dynamic_metadata']['rows'].get(name),
                            'future_chunk_count': f['future_chunk_count'],
                            'future_logical_io_bytes': f['future_total_logical_bytes'],
                            'priority': 0 if missing or name in roots else 1 if incoming or outgoing else 2,
                            'separate_exact_placement_required': True,
                            'selected_provider': None, 'placement_credit_bytes': 0})
    return {'schema': 'E1-PLACEMENT-DEPENDENCY-GATE/1', 'status': 'BLOCKED',
            'public_progress_sha256': dict(PINS), 'files': obligations,
            'edge_count': 114, 'version_labels_bound': 413,
            'direct_symbol_missing': d['direct_symbol_missing'],
            'legacy_symbol_observation': b['legacy_symbol_observation'],
            'rela_obligation_count': b['prior_unversioned_rela_count'],
            'rela_visibility_counts': dict(Counter(str(r['visibility']) for r in symbol_rows)),
            'rela_binding_counts': dict(Counter(str(r['binding']) for r in symbol_rows)),
            'distinct_missing_exact_names': sorted({e['needed'] for e in edges if e['conditional_policy']=='EXACT-LOCAL-ABSENT-NO-FALLBACK'}),
            'future_chunk_count': placement['future_chunk_count'],
            'future_logical_io_bytes': placement['future_total_logical_bytes'],
            'actual_search_precedence_verified': False,
            'actual_relocation_verified': False,
            'actual_loader_verified': False, 'fallback_authorized': False,
            'startup_authorized': False, 'evaluation_posts': 0,
            'fixed_180_contract_unchanged': True, 'new_payload_read_bytes': 0}


def evaluate():
    """Evaluate only the immutable public JSON records adjacent to this module."""
    root = Path(__file__).resolve().parent
    records = [_decode((root / f'local_information_gpu_e1_progress_v{v}.json').read_bytes(), v)
               for v in (9, 10)]
    return _join(*records)


if __name__ == '__main__':
    print(json.dumps(evaluate(), sort_keys=True))
