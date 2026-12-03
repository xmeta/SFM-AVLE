"""Separate GPU E1 draft contract. Pure validation/serialization; no execution."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from . import local_information_pilot as cpu
from . import local_information_gpu_environment as env
from . import local_information_gpu_runtime as runtime_module

PROTOCOL = 'MATCHED-WORLD-LOCAL-INFORMATION-GPU-E1/0.1.0'
ENVIRONMENT = 'SFM-AVLE-LOCAL-GPU-E1'
EXECUTION_READY = False
N = 180
CONTEXT = 4096
BUDGET = {"evaluation_requests":180,"completion_token_ceiling":5760,"context_limit":4096,
          "request_timeout_seconds":90,"total_execution_seconds":3600,"ready_seconds":None,
          "retry":False,"sequence":"fixed sequential","transport_http_envelope_failure":"STOPPED"}
old = cpu.old
require = cpu.require


def sha(value):
    return old.digest(old.encoded(value))


def is_sha(value):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def build(runtime=None):
    parent=cpu.build()
    require(len(parent['requests'])==N and [r['sequence'] for r in parent['requests']]==list(range(N)), 'request census')
    require(sum(r['wire']['max_tokens'] for r in parent['requests'])==5760,'completion ceiling')
    for r in parent['requests']:
        raw=old.encoded(r['wire'])
        require(old.digest(raw)==r['wire_sha256'] and len(raw)==r['wire_utf8_bytes'],'wire pin')
    plan={**deepcopy(parent),'protocol':PROTOCOL,'parent_protocol':cpu.PROTOCOL,
          'cpu_plan_sha256':sha(parent),'cpu_manifest_sha256':sha(cpu.build_manifest(sha(parent))),
          'gpu_contract_sha256':old.file_digest(Path(__file__)),
          'runtime_manifest_sha256':sha(runtime) if runtime is not None else None,
          'execution_status':'DRAFT-NOT-AUTHORIZED','evaluation_posts_authorized':False,
          'context_gate':'PENDING','ready_seconds':None,
          'evaluation_budget':deepcopy(BUDGET),
          'gpu_environment_draft_sha256':sha(env.build()),
          'gpu_runtime_source_sha256':old.file_digest(Path(runtime_module.__file__)),
          'gpu_live_source_sha256':old.file_digest(Path(__file__).with_name('local_information_gpu_live.py')),
          'gpu_replay_source_sha256':old.file_digest(Path(__file__).with_name('local_information_gpu_replay.py')),
          'cost_source_sha256':old.file_digest(Path(__file__).with_name('local_information_costs.py')),
          'publication_source_sha256':old.file_digest(Path(__file__).with_name('local_information_publication.py'))}
    require(plan['requests']==parent['requests'],'parent exact requests')
    if runtime is not None: validate_runtime(runtime)
    return plan


def validate_runtime(runtime):
    runtime_module.validate_manifest(runtime)
    require(type(runtime) is dict and runtime.get('environment')==ENVIRONMENT and runtime.get('status')=='STATIC-VERIFIED','runtime static manifest')
    for key in ('model_sha256','server_sha256'):
        require(is_sha(runtime.get(key)), 'runtime digest '+key)
    require(isinstance(runtime.get('source_commit'),str) and re.fullmatch(r'[0-9a-f]{40}',runtime['source_commit']),'source commit')
    require(runtime.get('cuda_abi') is not None,'CUDA ABI')
    require(runtime.get('source_sha256')==old.file_digest(Path(runtime_module.__file__)),'runtime verifier source pin')
    require(runtime.get('actual_readiness_verified') is False and runtime.get('context_verified') is False,'static proof boundary')
    require(runtime.get('archives')==[{'name':n,'bytes':s,'sha256':h} for n,(s,h) in runtime_module.ARCHIVES.items()],'release archives')
    require(type(runtime.get('server_bytes')) is int and runtime['server_bytes']>0,'server size')
    closure=runtime.get('resolved_dependencies')
    require(type(closure) is list and bool(closure),'loader closure')
    names=set()
    for item in closure:
        require(type(item) is dict and set(item)=={'name','sha256','bytes','origin'},'loader record')
        require(isinstance(item['name'],str) and re.fullmatch(r'[A-Za-z0-9_.+-]+',item['name']) and item['name'] not in names,'loader identity')
        require(is_sha(item['sha256']) and type(item['bytes']) is int and item['bytes']>0 and item['origin'] in ('system','isolated'),'loader pin')
        names.add(item['name'])
    require(runtime_module.CUDA_NAMES|{'libcuda.so.1'}<=names,'CUDA closure')
    libs=runtime.get('libraries'); require(isinstance(libs,list) and bool(libs),'library inventory')
    names=set()
    for lib in libs:
        require(type(lib) is dict and isinstance(lib.get('name'),str) and re.fullmatch(r'[A-Za-z0-9_.+-]+',lib['name']) and lib['name'] not in names,'library name')
        require(is_sha(lib.get('sha256')) and type(lib.get('bytes')) is int and lib['bytes']>0,'library identity')
        names.add(lib['name'])
    args=runtime.get('server_args'); require(isinstance(args,list) and bool(args) and all(isinstance(a,str) and a for a in args),'server args')
    return deepcopy(runtime)


def context_template(plan):
    return {'protocol':PROTOCOL,'plan_sha256':sha(plan),'runtime_manifest_sha256':plan['runtime_manifest_sha256'],
            'method':'NON-GENERATING-RENDER-AND-TOKENIZE','status':'PENDING','evaluation_posts':0,
            'rows':[{'sequence':r['sequence'],'wire_sha256':r['wire_sha256'],'rendered_prompt_sha256':None,
                     'prompt_tokens':None,'completion_cap':r['wire']['max_tokens'],'context_limit':CONTEXT,'fits':None} for r in plan['requests']]}


def validate_context(plan,evidence):
    expected=context_template(plan)
    require(type(evidence) is dict and set(evidence)==set(expected),'context evidence schema')
    for key in ('protocol','plan_sha256','runtime_manifest_sha256','method','evaluation_posts'):
        require(evidence[key]==expected[key],'context binding '+key)
    require(type(evidence['evaluation_posts']) is int,'evaluation posts type')
    require(type(evidence['rows']) is list and len(evidence['rows'])==N,'context census')
    for row,want in zip(evidence['rows'],expected['rows']):
        require(type(row) is dict and set(row)==set(want),'context row schema')
        for key in ('sequence','wire_sha256','completion_cap','context_limit'):
            require(type(row[key]) is type(want[key]) and row[key]==want[key],'context row binding '+key)
        count=row['prompt_tokens']
        if count is None:
            require(row['rendered_prompt_sha256'] is None and row['fits'] is None,'pending context row')
        else:
            require(type(count) is int and count>0 and is_sha(row['rendered_prompt_sha256']),'render/token evidence')
            require(row['fits'] is (count+row['completion_cap']<=CONTEXT),'context arithmetic')
    status='PENDING' if any(r['fits'] is None for r in evidence['rows']) else 'REJECTED' if any(r['fits'] is False for r in evidence['rows']) else 'RECORDED-ALL-FIT'
    require(evidence['status']==status,'context status')
    require(status=='PENDING' or is_sha(plan['runtime_manifest_sha256']),'context runtime binding')
    return status


def build_manifest(plan,runtime=None,context=None):
    require(plan==build(runtime),'draft plan identity')
    evidence=context_template(plan) if context is None else context
    status=validate_context(plan,evidence)
    diagnostic=deepcopy(env.build()['diagnostic'])
    # Public contract uses endpoint identifiers, not filesystem-like strings.
    # Actual adapter adds the leading slash and still only permits these GETs.
    require(diagnostic.pop('allowed_http')==[['GET','/health'],['GET','/v1/models']],'diagnostic endpoint identity')
    diagnostic['allowed_get_endpoint_ids']=['health','v1/models']
    return {'protocol':PROTOCOL,'plan_sha256':sha(plan),'runtime_manifest_sha256':plan['runtime_manifest_sha256'],
            'runtime_static_manifest':validate_runtime(runtime) if runtime is not None else None,
            'runtime_verified_identity':None,'runtime_operational_status':'UNVERIFIED',
            'context_evidence_sha256':sha(evidence),'context_evidence_status':status,
            'context_gate':'PENDING-INDEPENDENT-VERIFICATION','ready_seconds':None,
            'evaluation_budget':deepcopy(BUDGET),
            'diagnostic_policy':diagnostic,
            'resource_policy':env.build()['resource_policy'],
            'execution_status':'DRAFT-NOT-AUTHORIZED','evaluation_posts_authorized':False,
            'run_status':'NOT-RUN','frontier_status':'INCOMPLETE','fidelity_constrained_front':None,'descriptive_front':None,
            'source_pins':{k:v for k,v in plan.items() if k.endswith('_sha256')},
            'replay_status':'CPU scoring retained; GPU synthetic-only replay; actual evaluation runner not authorized or implemented',
            'limits':'Static manifest and recorded context arithmetic do not establish actual device/runtime identity or readiness.'}


def summarize(plan,responses,runtime=None):
    require(plan==build(runtime),'draft plan identity')
    # Pure scoring of explicitly supplied synthetic/external bytes; no POST.
    result=cpu.summarize(cpu.build(),responses)
    return {**result,'protocol':PROTOCOL,'parent_protocol':cpu.PROTOCOL,'evaluation_posts_authorized':False}


def run(*args,**kwargs):
    raise ValueError('GPU draft execution prohibited')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=Path)
    p.add_argument('--context',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    runtime=old.strict_json(a.runtime.read_bytes()) if a.runtime else None
    plan=build(runtime)
    evidence=old.strict_json(a.context.read_bytes()) if a.context else context_template(plan)
    manifest=build_manifest(plan,runtime,evidence)
    with a.output.open('xb') as f:
        f.write(old.encoded({'plan':plan,'manifest':manifest,'context_evidence':evidence}))


if __name__=='__main__': main()
