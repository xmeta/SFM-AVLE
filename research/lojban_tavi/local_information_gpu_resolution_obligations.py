"""Derive non-executing resolution obligations from immutable public evidence."""
import json
from pathlib import Path
from . import local_information_gpu_placement_dependency_gate as gate


def _layers(nodes, edges):
    """Dependency-first SCC layers; cycles are joint obligations, never load order."""
    reach = {n: {n} for n in nodes}
    for consumer, provider in edges:
        if consumer not in reach or provider not in reach:
            raise ValueError('unknown graph endpoint')
        reach[consumer].add(provider)
    for k in sorted(nodes):
        for n in nodes:
            if k in reach[n]:
                reach[n].update(reach[k])
    groups = sorted({tuple(sorted(m for m in reach[n] if n in reach[m]))
                     for n in nodes})
    owner = {n: g for g in groups for n in g}
    deps = {g: set() for g in groups}
    for c, p in edges:
        if owner[c] != owner[p]:
            deps[owner[c]].add(owner[p])
    layers = []
    while deps:
        ready = sorted(g for g, needs in deps.items() if not needs)
        if not ready:
            raise ValueError('cyclic condensation')
        layers.append([list(g) for g in ready])
        deps = {g: needs - set(ready) for g, needs in deps.items() if g not in ready}
    return layers


def evaluate():
    base = gate.evaluate()
    directory = Path(__file__).resolve().parent
    a, b = [gate._decode((directory / f'local_information_gpu_e1_progress_v{v}.json')
                         .read_bytes(), v)['admission'] for v in (9, 10)]
    plan = a['dependency_plan']
    files = {f['name']: f for f in base['files']}
    metadata = b['dependencies']['dynamic_metadata']['rows']
    edges = b['dependencies']['edge_rows']
    # The historical candidate order covers runtime files; model is a separate pin.
    runtime_order = plan['future_fresh_layout_order']
    gate._require(len(runtime_order) == 43 and set(files) - set(runtime_order) == {'model'})
    order = runtime_order + ['model']
    gate._require(len(order) == len(set(order)) == len(files) == 44 and set(order) == set(files))
    gate._require(plan['provider_name_identity_conflicts'] == 0)
    root_reports = []
    for root in plan['roots']:
        name = root['root']
        selected = [e for e in edges if e['root'] == name]
        nodes = {name} | {e[k] for e in selected for k in ('consumer', 'provider')}
        local = set(root['required_local_names'])
        gate._require(local <= nodes and local <= set(files))
        layers = _layers(nodes, [(e['consumer'], e['provider']) for e in selected])
        obligations = []
        for e in selected:
            c, p = e['consumer'], e['provider']
            actions = ['verify-exact-needed-name-and-provider-identity']
            if p in files:
                actions += ['verify-separate-pinned-inode-and-soname-no-alias-substitution']
            else:
                actions += ['verify-host-provider-pin-and-cache-hwcaps-precedence']
            if c in metadata:
                actions += ['verify-rpath-runpath-origin-and-dynamic-flags']
            else:
                actions += ['obtain-unobserved-consumer-search-policy']
            if e['direct_versioned_symbol_missing']:
                actions += ['resolve-direct-versioned-symbol-deficit-without-legacy-credit']
            actions += ['verify-actual-search-and-relocation-separately']
            obligations.append({'consumer': c, 'needed': e['needed'], 'candidate_provider': p,
                                'policy': e['conditional_policy'], 'actions': actions,
                                'version_labels': e['version_label_matches'] + e['version_label_missing'],
                                'direct_missing': e['direct_versioned_symbol_missing'],
                                'selected_provider': None})
        root_reports.append({'root': name, 'dependency_first_scc_layers': layers,
                             'missing_local_names': root['missing_required_local_names'],
                             'edges': obligations})
    symbol_rows = a['symbol_observation']['rows']
    scopes = a['conditional_symbol_scope']['scope_rows']
    rela = []
    for row in symbol_rows:
        matching = [s for s in scopes if (s['consumer_content_representative'], s['symbol_sha256'], s['binding']) ==
                    (row['consumer'], row['symbol_sha256'], row['binding'])]
        rela.append({'consumer': row['consumer'], 'symbol_sha256': row['symbol_sha256'],
                     'binding': row['binding'], 'visibility': row['visibility'], 'hidden': row['hidden'],
                     'root_candidates': matching, 'selected_provider': None,
                     'action': 'verify-relocation-scope-visibility-binding-and-provider-before-credit'})
    placement = []
    for index, name in enumerate(order):
        f = files[name]
        placement.append({'name': name, 'pin': f['pin'], 'candidate_order': index,
                          'priority': f['priority'], 'priority_basis':
                          'separate-model-pin-not-static-loader-node' if name == 'model' else
                          'root-or-missing-required-name' if f['priority'] == 0 else
                          'other-static-edge' if f['priority'] == 1 else 'full-layout-census',
                          'same_content_names': f['same_content_names'],
                          'dynamic_policy': metadata.get(name), 'credit_bytes': 0})
    return {'schema': 'E1-RESOLUTION-OBLIGATIONS/1', 'status': 'BLOCKED',
            'public_progress_sha256': base['public_progress_sha256'],
            'roots': root_reports, 'placement_plan': placement, 'rela': rela,
            'direct_symbol_missing': base['direct_symbol_missing'],
            'legacy_symbol_observation': base['legacy_symbol_observation'],
            'missing_exact_names': base['distinct_missing_exact_names'],
            'identity_conflicts_observed': 0, 'identity_conflicts_excluded_at_runtime': False,
            'candidate_order_is_loader_order': False, 'actual_loader_verified': False,
            'actual_relocation_verified': False, 'fallback_authorized': False,
            'startup_authorized': False, 'evaluation_posts': 0,
            'fixed_180_contract_unchanged': True, 'new_payload_read_bytes': 0}


if __name__ == '__main__':
    print(json.dumps(evaluate(), sort_keys=True))
