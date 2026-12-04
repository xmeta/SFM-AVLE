"""Conditional evidence DAG, not an execution plan or transfer authorization."""
import hashlib
import json
from pathlib import Path
from . import local_information_gpu_resolution_obligations as resolution
from . import local_information_gpu_placement_dependency_gate as gate

PINS = {
    'progress_v9': '84895964a8ea740e8d7485cd31d7c32c6b0fc51a1959d75a9dc2940ed145c40b',
    'progress_v10': '22f8a28f8ddc5d0664791f95ce75849745c296576019afc1574ba756f55aa496',
    'durable_observation_v11': '078f469234527e09fd9e708702ee70055ae076062c6ce248d1daa86038db17ad',
    'restart_observation_v12': '905703ebe9b4a8da8b7c0143d4d8a5fa7cb929e43c9b9a648518e58a9c2875bb',
}


def _decode(raw, key):
    gate._require(hashlib.sha256(raw).hexdigest() == PINS[key])
    return json.loads(raw)


def _levels(nodes):
    remaining = {k: set(v['requires']) for k, v in nodes.items()}
    if any(not deps <= nodes.keys() for deps in remaining.values()):
        raise ValueError('unknown prerequisite')
    result = []
    while remaining:
        ready = sorted(k for k, deps in remaining.items() if not deps)
        if not ready:
            raise ValueError('cyclic prerequisite')
        result.append(ready)
        remaining = {k: deps - set(ready) for k, deps in remaining.items() if k not in ready}
    return result


def evaluate():
    directory = Path(__file__).resolve().parent
    records = {k: _decode((directory / ('local_information_gpu_e1_' + k + '.json')).read_bytes(), k)
               for k in PINS}
    a = records['progress_v9']['admission']
    b = records['progress_v10']['admission']
    v11 = records['durable_observation_v11']
    v12 = records['restart_observation_v12']
    r = resolution.evaluate()
    gate._require(r['public_progress_sha256'] == gate.PINS)
    gate._require(all(x['fixture']['actual_runtime_placement_credit'] == 0 for x in (v11, v12)))
    gate._require(v12['backing']['vhd_mapping_verified'] is False and
                  v12['host_memory']['joint_resource_admission'] is False)
    nodes = {}

    def add(key, requires=(), **fields):
        if key in nodes:
            raise ValueError('duplicate obligation')
        nodes[key] = {'requires': sorted(set(requires)), 'satisfied': False, **fields}
        return key

    resource = add('joint-resources', historical_vram_point_pass=v11['resource_point']['point_threshold_met']['vram_free_mib'],
                   backing_mapping_verified=False, sustained_verified=False)
    authorization = add('separate-live-authorization', [resource])
    restart = add('live-restart-reauthentication', [authorization],
                  additional_logical_bytes=None, fixture_only=True,
                  actual_live_executor_implemented=False)
    files = {f['name']: f for f in a['placement']['hypothetical_new_layout_files']}
    gate._require(len(files) == 44 and set(files) == {f['name'] for f in r['placement_plan']})
    verified = {}
    for f in r['placement_plan']:
        name = f['name']
        p = files[name]
        gate._require(p['pin'] == f['pin'] and f['credit_bytes'] == 0)
        copy = add('copy:' + name, [restart], pin=p['pin'],
                   chunks=p['future_chunk_count'], logical_bytes=p['future_copy_and_range_readback_logical_bytes'])
        verified[name] = add('whole:' + name, [copy], pin=p['pin'],
                             independent_source_target_sha=True,
                             logical_bytes=p['future_separate_source_target_hash_logical_bytes'])
    census = add('exact-private-census', verified.values(), separate_regular_inodes=True,
                 same_content_alias_credit=0)
    search = add('actual-search-precedence', [census], reject_unapproved_host_fallback=True,
                 prove_same_name_identity=True, prove_soname_alias_rpath_runpath=True)
    gguf = add('gguf-context', [verified['model']],
               historical_gap_bytes=a['gguf_metadata_gap']['metadata_bytes_beyond_confirmed_prefix'],
               context_equivalence_verified=False)
    edge_keys = {}
    root_edges = {}
    # The same consumer/provider/name can occur under both roots. Actual
    # search and symbol selection are root-specific; object pins are shared.
    for root in r['roots']:
        name = root['root']
        root_edges[name] = []
        for e in root['edges']:
            c, p = e['consumer'], e['candidate_provider']
            key = 'edge:' + name + ':' + c + ':' + e['needed']
            needs = [search] + [verified[x] for x in (c, p) if x in verified]
            edge_keys[(name, c, e['needed'])] = add(key, needs,
                candidate_provider=p, selected_provider=None, policy=e['policy'],
                direct_missing=e['direct_missing'], version_labels=e['version_labels'],
                actual_provider_proof_required=True)
            root_edges[name].append(key)
    rela_keys = {name: [] for name in root_edges}
    for item in r['rela']:
        c = item['consumer']
        key = 'rela:' + c + ':' + item['symbol_sha256'] + ':' + str(item['binding'])
        identity = add(key, [search, verified[c]], binding=item['binding'],
                       visibility=item['visibility'], hidden=item['hidden'])
        for scope in item['root_candidates']:
            root = scope['root']
            rela_keys[root].append(add(key + ':' + root, [identity] + root_edges[root],
                selected_provider=None, actual_scope_proof_required=True))
    roots = {name: add('root:' + name, root_edges[name] + rela_keys[name],
                       actual_loader_proof_required=True) for name in root_edges}
    add('startup-admission', list(roots.values()) + [gguf, census, resource],
        actual_cuda_abi_and_runtime_identity_required=True)
    chunks = sum(n.get('chunks', 0) for n in nodes.values())
    logical = sum(n.get('logical_bytes', 0) for n in nodes.values())
    gate._require(chunks == 3147 and logical == 19672008960 and len(edge_keys) == 114)
    gate._require(sum(nodes[k]['direct_missing'] for k in edge_keys.values()) == 173)
    gate._require(sum(nodes[k]['version_labels'] for k in edge_keys.values()) == 413)
    return {'schema': 'E1-CRITICAL-PATH/1', 'status': 'BLOCKED', 'public_sha256': PINS.copy(),
            'nodes': nodes, 'dependency_layers': _levels(nodes), 'roots': roots,
            'object_count': len(files), 'base_chunks': chunks, 'base_logical_bytes': logical,
            'additional_reauth_logical_bytes': None, 'total_upper_bound_bytes': None,
            'missing_exact_names': r['missing_exact_names'], 'missing_edge_count': 9,
            'direct_missing': 173, 'rela_unique': len(r['rela']),
            'root_rela_count': sum(map(len, rela_keys.values())),
            'actual_loader_verified': False, 'startup_authorized': False,
            'fallback_authorized': False, 'runtime_placement_credit': 0,
            'new_payload_read_bytes': 0, 'evaluation_posts': 0,
            'fixed_180_contract_unchanged': True}


if __name__ == '__main__':
    print(json.dumps(evaluate(), sort_keys=True))
