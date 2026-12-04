"""Synthetic offline GPU artifacts; no process, HTTP, or inference."""
from pathlib import Path
import tempfile
import unittest

from research.lojban_tavi import local_information_gpu_replay as g


class GPUReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=g.contract.build()
        cls.context=g.contract.context_template(cls.plan)
        cls.manifest=g.contract.build_manifest(cls.plan,None,cls.context)
        cls.pin=g.contract.sha(cls.plan); cls.mpin=g.contract.sha(cls.manifest)

    def fixture(self,root,n):
        def write(name,obj): (root/name).write_bytes(g.old.encoded(obj))
        write('plan.json',self.plan); write('runtime-manifest.json',self.manifest); write('context-evidence.json',self.context)
        start=dict(protocol=g.PROTOCOL,plan_sha256=self.pin,manifest_sha256=self.mpin,wrapper_sha256=g.old.file_digest(Path(g.__file__)),evidence_kind='SYNTHETIC',runtime_manifest_sha256=None,context_evidence_sha256=self.manifest['context_evidence_sha256'],started_utc='2026-12-04T00:00:00Z')
        write('start.json',start)
        (root/'server-local.log').write_bytes(b'synthetic private log')
        attempts=[]; responses={}
        for i,r in enumerate(self.plan['requests']):
            (root/f'{i:03d}-wire.json').write_bytes(g.old.encoded(r['wire']))
            if i>=n: continue
            raw=g.old.encoded({'model':r['wire']['model'],'choices':[{'message':{'role':'assistant','content':r['gold']},'finish_reason':'stop'}],'usage':{'prompt_tokens':10,'completion_tokens':8,'total_tokens':18}})
            path=root/f'{i:03d}-response.json'; path.write_bytes(raw); responses[i]=raw
            a=dict(sequence=i,arm=r['arm'],task=r['task'],wire_sha256=r['wire_sha256'],started_utc=start['started_utc'],ended_utc=start['started_utc'],elapsed_ns=100,http_status=200,state='OBSERVED',failure_message=None,response=g.artifact(path))
            attempts.append(a); write(f'{i:03d}-attempt.json',a)
        end=dict(evidence_kind='SYNTHETIC',run_status='COMPLETE' if n==180 else 'STOPPED',failure_stage=None if n==180 else 'REQUEST' if n else 'READINESS',failure_message=None if n==180 else 'DEADLINE',ended_utc=start['started_utc'],elapsed_seconds=1,attempts=attempts,cleanup={'status':'OWNED-LEADER-EXITED','failure':None},artifacts={p.name:g.artifact(p) for p in root.iterdir()})
        write('end.json',end)
        full=g.replay(root,self.pin,self.mpin); write('summary.json',full)
        return full,responses

    def test_full_and_limited(self):
        for n in (0,145,180):
            with self.subTest(n=n),tempfile.TemporaryDirectory() as td:
                root=Path(td); full,responses=self.fixture(root,n)
                self.assertEqual(full['observed_batches'],n); self.assertFalse(full['observed_evidence'])
                expected=g.contract.summarize(self.plan,responses)
                self.assertEqual(full['comparison'],expected['comparison'])
                self.assertEqual(full['comparison']['frontier_status'],'INCOMPLETE' if n==0 else 'COMPUTED')
                self.assertEqual(len(full['rows']),180)
                for row in full['rows'][144:]:
                    self.assertNotIn('correct',row); self.assertIsNone(row['semantic_correct'])
                m,mapping=g.build_publication(root,self.pin,self.mpin)
                self.assertFalse(m['observed_evidence']); self.assertIsNone(m['observed_batches']); self.assertEqual(m['synthetic_observed_batches'],n)
                self.assertEqual(len(mapping),185+2*n+1)
                self.assertTrue(all(k.startswith(g.PREFIX) for k in mapping))
                self.assertIn(g.PREFIX+'context-evidence.json',mapping)
                with self.assertRaises(ValueError): g.build_publication(root,self.pin,self.mpin,evidence_kind='OBSERVED')
                (root/'server-local.log').unlink()
                with self.assertRaises(ValueError): g.replay(root,self.pin,self.mpin)
                partial=g.replay(root,self.pin,self.mpin,['server-local.log']); g.publication.equivalent(full,partial,['server-local.log'])
                with self.assertRaises(ValueError): g.replay(root,self.pin,self.mpin,['server-local.log','000-wire.json'])

    def test_tamper_and_secret(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); full,_=self.fixture(root,0)
            endpath=root/'end.json'; original=endpath.read_bytes(); end=g.old.strict_json(original)
            unknown=root/'unknown.json'; unknown.write_bytes(b'{}'); endpath.write_bytes(g.old.encoded({**end,'artifacts':{**end['artifacts'],'unknown.json':g.artifact(unknown)}}))
            with self.assertRaises(ValueError): g.replay(root,self.pin,self.mpin)
            unknown.unlink(); endpath.write_bytes(original)
            path=root/'000-wire.json'; raw=path.read_bytes(); path.write_bytes(b'{}')
            with self.assertRaises(ValueError): g.replay(root,self.pin,self.mpin)
            path.write_bytes(raw)
            startpath=root/'start.json'; start=g.old.strict_json(startpath.read_bytes()); start['password']='synthetic-test-secret'
            startpath.write_bytes(g.old.encoded(start)); end['artifacts']['start.json']=g.artifact(startpath); endpath.write_bytes(g.old.encoded(end))
            full=g.replay(root,self.pin,self.mpin); (root/'summary.json').write_bytes(g.old.encoded(full))
            with self.assertRaisesRegex(ValueError,'privacy blocked'): g.build_publication(root,self.pin,self.mpin)


if __name__=='__main__': unittest.main()
