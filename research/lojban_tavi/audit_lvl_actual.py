"""Offline audit of one registered actual LVL census artifact, not proof replay."""
import argparse
from collections import Counter
from hashlib import sha256
import io
from itertools import product
import json
from pathlib import Path
import struct
import zipfile

ZIP_SHA256 = 'b64b6d0e438c94b323d8ca3d35b38f2a02765373543200cf155f714fd729d160'
LVL_SHA256 = '9d6db6ab6a12edf6d506a83854c4819209ae9e81d95a3b5aac896ce0ef6b72ae'
NEMO_SHA256 = 'c40cf3c07d52d4e78d8562353beeed53d0db1ec96d9364b04e1a063c4fb37308'
SFM_COMMIT = 'fc40b7315b78d2684c4c4b3873587dd0ed107e9b'
LVL_COMMIT = 'c0f203d9297bf78b69a57ab125476ec5fca5b640'
DRIVER_MERGE = '9401c93b00b03ff74fd11d1c6d36dcfb494556e4'
SOURCE_MANIFEST_SHA256 = '8b8da623ac1d0e04262e82362ff51ee65e9524121fd913bb104071d5559fa18b'


def digest(raw):
    return sha256(raw).hexdigest()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def gold(scope, negated, mask):
    grid = [[bool(mask & (1 << (2*i+j))) for j in range(2)] for i in range(2)]
    truth = all(any(row) for row in grid) if scope == 'xy' else any(all(grid[i][j] for i in range(2)) for j in range(2))
    return truth != negated


def audit(path):
    raw = Path(path).read_bytes()
    require(digest(raw) == ZIP_SHA256, 'registered ZIP digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) == 1545 and z.testzip() is None, 'ZIP inventory or CRC')
        expected = {'build-context.txt','source-manifest.json','reference-report.json','closure-report.json','replay-report.json'}
        get = lambda n: json.loads(z.read(n))
        source = get('source-manifest.json')
        require(digest(z.read('source-manifest.json')) == SOURCE_MANIFEST_SHA256 and source['sfm_commit'] == SFM_COMMIT and source['lvl_commit'] == LVL_COMMIT and len(source['files']) == 20, 'source binding')
        require(source['nemo']['binary_sha256'] == NEMO_SHA256, 'Nemo binding')
        build = z.read('build-context.txt').decode().splitlines()
        require('driver_commit='+DRIVER_MERGE in build and 'lvl_commit='+LVL_COMMIT in build and 'lvl_sha256='+LVL_SHA256 in build and 'nemo-cli 0.10.1' in build, 'build context')
        axes = [(p,d,s,n,m) for p,d,s,n in product(('see','help'),('xy','yx'),('xy','yx'),(False,True)) for m in range(16)]
        refs = []
        strata = Counter()
        for mode in ('reference','closure'):
            closed = mode == 'closure'
            report = get(mode+'-report.json')
            require(report == get(mode+'/manifest.json'), 'report/manifest mismatch')
            expected.update({mode+'/manifest.json',mode+'/context.json'})
            ctxraw = z.read(mode+'/context.json')
            ctx = json.loads(ctxraw)
            require(digest(ctxraw)==report['evidence_context_sha256'] and ctx['lvl_expected_source_commit']==LVL_COMMIT and ctx['lvl_executable_sha256']==report['lvl_executable_sha256']==LVL_SHA256 and ctx['nemo_executable_sha256']==report['nemo_executable_sha256']==(NEMO_SHA256 if closed else None), 'context mismatch')
            require(report['lvl_status']==('VERIFIED-COMPLETE' if closed else 'REFERENCE-UNVERIFIED') and report['certification_effect']=='NONE' and report['local_ground_horn_matches']==report['matched_target_cells']==report['lvl_cells']==256, 'report status')
            require(len(report['lvl_records']) == 256, 'record census')
            for i,(r,(p,d,s,n,m)) in enumerate(zip(report['lvl_records'],axes,strict=True)):
                name = f'cell-{i:03d}'
                cell = r['cell']
                require(r['directory']==name and (cell['predicate'],cell['direction'],cell['scope'],cell['negated'],cell['mask'])==(p,d,s,n,m) and type(cell['negated']) is bool and type(cell['mask']) is int, 'cell identity')
                truth = gold(s,n,m)
                require(r['answer'] is truth, 'independent truth oracle')
                prefix = mode+'/'+name+'/'
                fields = [('input.json','input_sha256'),('run.json','run_response_sha256')]
                if closed:
                    fields += [('proof.bin','proof_sha256'),('verify.json','verify_response_sha256')]
                for f,k in fields:
                    expected.add(prefix+f)
                    require(digest(z.read(prefix+f))==r[k], 'cell file hash: '+prefix+f)
                run = get(prefix+'run.json')
                status = 'verified_complete' if closed else 'unverified_result'
                require(run['status']==r['status']==status and run['answer']=={'kind':'exists','value':truth} and run['answer']['value'] is truth and run['ids']==r['ids'], 'run response')
                require(type(run['model_atoms']) is int and run['model_atoms'] >= 16, 'model count')
                key = (cell,r['input_sha256'],r['ids'],truth,run['model_atoms'])
                if closed:
                    require(key==refs[i], 'reference/closure mismatch')
                    check = get(prefix+'verify.json')
                    require(check==run, 'verify response mismatch')
                    proof = z.read(prefix+'proof.bin')
                    ids = r['ids']
                    require(proof[:96]==bytes.fromhex(ids['program']+ids['facts']+ids['query']), 'closure context header')
                    tag = b'LVL/closure/v1'
                    require(digest(struct.pack('<I',len(tag))+tag+proof)==r['closure_id']==run['closure_id'], 'closure ID mismatch')
                    require(struct.unpack('<I',proof[96:100])[0]==run['model_atoms'], 'proof model count')
                    strata[(s,n,truth)] += 1
                else:
                    refs.append(key)
        replay = get('replay-report.json')
        require(replay['bundle_cells']==replay['independent_proof_cells']==256 and replay['recorded_lvl_status']==replay['independent_proof_replay']=='VERIFIED-COMPLETE' and replay['manifest_sha256']==digest(z.read('closure/manifest.json')) and replay['certification_effect']=='NONE', 'replay report')
        require(set(names)==expected, 'unexpected ZIP files')
        return {'protocol':'SFM-AVLE-REAL-LVL-ZIP-AUDIT/0.1.0','zip_sha256':ZIP_SHA256,'zip_bytes':len(raw),'files':len(names),'source_files':20,'reference_cells':256,'closure_cells':256,'cross_mode_matches':256,'closure_id_and_header_matches':256,'cell_file_hashes':1536,'recorded_ci_replay_cells':256,'local_proof_replay':'NOT-RUN','truth_strata':[{'scope':s,'negated':n,'true':strata[s,n,True],'false':strata[s,n,False]} for s,n in product(('xy','yx'),(False,True))], 'certification_effect':'NONE'}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('artifact',type=Path)
    print(json.dumps(audit(cli.parse_args().artifact),sort_keys=True,indent=2))
