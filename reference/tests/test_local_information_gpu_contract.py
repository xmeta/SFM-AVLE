"""Synthetic contract regression. No device access, subprocess or POST."""
from copy import deepcopy
import unittest

from research.lojban_tavi import local_information_gpu_contract as g


def runtime():
    r=g.runtime_module
    libs=[dict(name=n,sha256=h,bytes=1) for n,h in r.parent_library_pins().items()]
    libs.extend(dict(name=n,sha256='c'*64,bytes=1) for n in sorted(r.CUDA_NAMES))
    return dict(environment=g.ENVIRONMENT,status='STATIC-VERIFIED',model_sha256=g.env.MODEL_PIN,
                model_bytes=r.MODEL_BYTES,server_sha256=g.env.CPU_SERVER_PIN,server_bytes=1,
                libraries=libs,server_args=g.env.build()['server_args'],source_commit=r.SOURCE_COMMIT,
                cuda_abi=r.CUDA_ABI,source_sha256=g.old.file_digest(g.Path(r.__file__)),
                archives=[dict(name=n,bytes=s,sha256=h) for n,(s,h) in r.ARCHIVES.items()],
                resolved_dependencies=[dict(name=n,sha256='d'*64,bytes=1,origin='isolated' if n!='libcuda.so.1' else 'system')
                                       for n in sorted(r.CUDA_NAMES|{'libcuda.so.1'})],
                startup_authorized=False,evaluation_posts_authorized=False,actual_readiness_verified=False,
                context_verified=False)


class GPUContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=g.cpu.build(); cls.runtime=runtime(); cls.plan=g.build(cls.runtime)

    def test_preservation(self):
        self.assertEqual(self.plan['requests'],self.parent['requests'])
        self.assertEqual(len(self.plan['requests']),180)
        self.assertEqual(self.plan['cpu_plan_sha256'],g.sha(self.parent))
        self.assertNotEqual(self.plan['protocol'],self.parent['protocol'])
        m=g.build_manifest(self.plan,self.runtime)
        self.assertFalse(m['evaluation_posts_authorized']); self.assertIsNone(m['runtime_verified_identity'])
        self.assertEqual(m['frontier_status'],'INCOMPLETE'); self.assertIsNone(m['descriptive_front'])
        self.assertFalse(g.EXECUTION_READY)
        with self.assertRaises(ValueError): g.run()

    def test_pending_and_full_context(self):
        e=g.context_template(self.plan); self.assertEqual(len(e['rows']),180)
        self.assertEqual(g.validate_context(self.plan,e),'PENDING')
        for r in e['rows']: r.update(prompt_tokens=4096-r['completion_cap'],rendered_prompt_sha256='e'*64,fits=True)
        e['status']='RECORDED-ALL-FIT'
        self.assertEqual(g.validate_context(self.plan,e),'RECORDED-ALL-FIT')
        m=g.build_manifest(self.plan,self.runtime,e)
        self.assertFalse(m['evaluation_posts_authorized']); self.assertIsNone(m['runtime_verified_identity'])
        e['rows'][0]['prompt_tokens']+=1; e['rows'][0]['fits']=False; e['status']='REJECTED'
        self.assertEqual(g.validate_context(self.plan,e),'REJECTED')

    def test_context_tamper(self):
        for key,value in [('wire_sha256','f'*64),('sequence',False),('completion_cap',1),('prompt_tokens',True),('fits',True)]:
            e=g.context_template(self.plan); e['rows'][0][key]=value
            with self.assertRaises(ValueError): g.validate_context(self.plan,e)
        e=g.context_template(self.plan); e['rows'].pop()
        with self.assertRaises(ValueError): g.validate_context(self.plan,e)

    def test_runtime_tamper_and_missing(self):
        for key,value in [('status','VERIFIED'),('model_sha256','invalid'),('libraries',[]),('source_commit','invalid')]:
            r=runtime(); r[key]=value
            with self.assertRaises(ValueError): g.validate_runtime(r)
        p=g.build(); m=g.build_manifest(p)
        self.assertIsNone(m['runtime_manifest_sha256']); self.assertIsNone(m['runtime_verified_identity'])
        p=deepcopy(self.plan); p['requests'][0]['gold']='wrong'
        with self.assertRaises(ValueError): g.build_manifest(p,self.runtime)

    def test_scoring_preserved(self):
        responses={}
        for req in self.parent['requests'][:18]:
            responses[req['sequence']]=g.old.encoded({'model':req['wire']['model'],'choices':[{'message':{'role':'assistant','content':req['gold']},'finish_reason':'stop'}],'usage':{'prompt_tokens':10,'completion_tokens':8,'total_tokens':18}})
        actual=g.summarize(self.plan,responses,self.runtime); expected=g.cpu.summarize(self.parent,responses)
        self.assertEqual(actual['rows'],expected['rows']); self.assertEqual(actual['comparison'],expected['comparison'])
        self.assertEqual(actual['observed_batches'],18)

    def test_public_draft_lock(self):
        from research.lojban_tavi import local_information_publication as p
        plan=g.build(); context=g.context_template(plan); manifest=g.build_manifest(plan,None,context)
        raw=g.Path(g.__file__).with_name('local_information_gpu_contract_lock.json').read_bytes()
        lock=g.old.strict_json(raw)
        p.privacy_scan('lock.json',raw)
        p.privacy_scan('runtime-manifest.json',g.old.encoded(manifest))
        for k,v in (('plan',plan),('manifest',manifest),('context_evidence',context)):
            self.assertEqual(lock[k],p.metadata(g.old.encoded(v)))
        self.assertEqual(lock['wire_sha256_order'],[q['wire_sha256'] for q in plan['requests']])
        self.assertEqual(lock['source_pins'],manifest['source_pins'])
        self.assertIsNone(lock['runtime_manifest_sha256'])
        self.assertFalse(lock['evaluation_posts_authorized'])


if __name__=='__main__': unittest.main()
