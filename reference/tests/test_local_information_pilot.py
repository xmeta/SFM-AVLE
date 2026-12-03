"""v050 draft contract regression; synthetic only, never real model execution."""
import copy
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from research.lojban_tavi import local_axis_pilot as parent
from research.lojban_tavi import local_information_pilot as p


class InformationPilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=p.build()
        cls.raw=p.old.encoded(cls.plan)
        cls.pin=p.old.digest(cls.raw)
        cls.manifest=p.build_manifest(cls.pin)

    def answer(self, req, content=None, finish='stop'):
        return p.old.encoded({'model':req['wire']['model'],'choices':[{'message':{'role':'assistant','content':req['gold'] if content is None else content},'finish_reason':finish}], 'usage':{'prompt_tokens':10,'completion_tokens':8,'total_tokens':18}})

    def test_design(self):
        self.assertEqual(p.PROTOCOL,'MATCHED-WORLD-LOCAL-INFORMATION/0.5.0')
        self.assertEqual(p.N,180)
        self.assertFalse(p.EXECUTION_READY)
        self.assertEqual(self.manifest['execution_status'],'DRAFT-NOT-AUTHORIZED')
        self.assertIsNone(self.manifest['ready_seconds'])
        self.assertEqual(self.raw,p.old.encoded(p.build()))
        reqs=self.plan['requests']
        self.assertEqual(reqs[:144],parent.build()['requests'])
        self.assertEqual(len(reqs),180)
        self.assertEqual(self.plan['completion_token_ceiling'],5760)
        self.assertEqual([r['sequence'] for r in reqs],list(range(180)))
        self.assertEqual(set(Counter(r['arm'] for r in reqs).values()),{20})
        masked={}
        for r in reqs[144:]:
            o=reqs[r['matched_sequence']]
            self.assertLess(r['matched_sequence'],144)
            self.assertEqual(r['information'],'withheld')
            self.assertIn('scoring_role',r)
            for k in ('arm','task','constraint','mode','gold','cell_indices','axis_indices'):
                self.assertEqual(r[k],o[k])
            self.assertEqual(r['mode'],'batch')
            key=(r['arm'],r['task'],r['constraint'])
            self.assertNotIn(key,masked); masked[key]=r
            self.assertEqual({k:v for k,v in r['wire'].items() if k!='messages'},{k:v for k,v in o['wire'].items() if k!='messages'})
            self.assertEqual(r['wire']['messages'][0]['content'].count('[WITHHELD]'),2 if r['task']=='decode' else 17)
            raw=p.old.encoded(r['wire']); self.assertEqual(r['wire_sha256'],p.old.digest(raw)); self.assertEqual(r['wire_utf8_bytes'],len(raw))
        self.assertEqual(len(masked),36)
        for (arm,task,constraint),r in masked.items():
            if constraint=='grammar': self.assertEqual({k:v for k,v in r['wire'].items() if k!='grammar'},masked[arm,task,'free']['wire'])

    def test_draft_gate(self):
        with patch.object(p,'verify_runtime') as runtime,patch.object(p,'http') as http,patch.object(p.subprocess,'Popen') as popen:
            with self.assertRaises(ValueError): p.run(SimpleNamespace())
            runtime.assert_not_called(); http.assert_not_called(); popen.assert_not_called()

    def test_pins(self):
        self.assertEqual(p.load_plan(self.raw,self.pin),self.plan)
        raw=p.old.encoded(self.manifest); pin=p.old.digest(raw)
        self.assertEqual(p.load_manifest(raw,pin,self.pin),self.manifest)
        for i in (0,144):
            d=copy.deepcopy(self.plan); d['requests'][i]['gold']='X'; altered=p.old.encoded(d)
            with self.assertRaises(ValueError): p.load_plan(altered,p.old.digest(altered))
        changed={**self.manifest,'ready_seconds':120}; altered=p.old.encoded(changed)
        with self.assertRaises(ValueError): p.load_manifest(altered,p.old.digest(altered),self.pin)

    def test_scoring(self):
        reqs=self.plan['requests']
        responses={r['sequence']:self.answer(r) for r in reqs}
        result=p.summarize(self.plan,responses)
        old=parent.summarize(parent.build(),{i:responses[i] for i in range(144)})
        self.assertEqual(result['rows'][:144],old['rows'])
        self.assertEqual(len(result['rows']),180)
        for r in result['rows'][144:]+result['comparison']['masked_controls']:
            self.assertNotIn('correct',r); self.assertIsNone(r['semantic_correct']); self.assertEqual(r['latent_label_matches'],r['decision_denominator'])
        for r in (reqs[0],reqs[144]):
            for content in (' '+r['gold'],r['gold'].lower(),r['gold']+'A',''):
                score=p.score_response(self.answer(r,content),r); self.assertFalse(score['format_valid']); self.assertEqual(sum(score['correct']),0)
            self.assertFalse(p.score_response(self.answer(r,finish='length'),r)['format_valid'])
            with self.assertRaises(ValueError): p.score_response(b'{}',r)
        result=p.summarize(self.plan,{})
        self.assertTrue(all(r['correct'] is None for r in result['rows'][:144]))
        self.assertTrue(all('correct' not in r and r['latent_label_matches'] is None and r['semantic_correct'] is None for r in result['rows'][144:]+result['comparison']['masked_controls']))
        self.assertEqual(result['comparison']['frontier_status'],'INCOMPLETE')

    @unittest.skipUnless(os.name=='posix','POSIX signal handling')
    def test_synthetic_runs(self):
        # All process/runtime/network entrypoints are mocked BEFORE enabling
        # the execution gate. No real server is spawned, no model is loaded.
        for fail_at,failure in ((None,None),(-1,'STARTUP'),(5,'ENVELOPE'),(145,'HTTP_STATUS'),(0,'HTTP_STATUS')):
            with self.subTest(fail_at=fail_at),tempfile.TemporaryDirectory() as td:
                root=Path(td); out=root/'out'; plan=root/'plan'; manifest=root/'manifest'; plan.write_bytes(self.raw)
                fixed={**self.manifest,'ready_seconds':120}; raw=p.old.encoded(fixed); mpin=p.old.digest(raw); manifest.write_bytes(raw)
                args=SimpleNamespace(plan=plan,plan_pin=self.pin,manifest=manifest,manifest_pin=mpin,output=out,model=root/'model',server=root/'server')
                posted=[]; model=self.plan['requests'][0]['wire']['model']
                def fake_http(method,path,body,deadline,raw_path):
                    if method=='POST':
                        i=len(posted); posted.append(body)
                        if i==fail_at and failure=='HTTP_STATUS': raw_path.write_bytes(b'error'); return 503,b'error'
                        raw=b'bad' if i==fail_at else self.answer(self.plan['requests'][i], 'Z' if i==144 else None)
                    else: raw=p.old.encoded({'status':'ok'} if path=='/health' else {'data':[{'id':model}]})
                    raw_path.write_bytes(raw); return 200,raw
                proc=Mock(); proc.poll.return_value=None
                with patch.object(p,'verify_runtime'),patch.object(p.socket,'socket'),patch.object(p.subprocess,'Popen',return_value=proc,side_effect=OSError('synthetic startup') if fail_at==-1 else None),patch.object(p,'stop',side_effect=p.subprocess.TimeoutExpired('synthetic',5) if fail_at==0 else None) as stop,patch.object(p,'http',side_effect=fake_http),patch.object(p,'build_manifest',return_value=fixed):
                    with patch.object(p,'EXECUTION_READY',True): self.assertEqual(p.run(args),0 if fail_at is None else 2)
                    stop.assert_called_once_with(None if fail_at==-1 else proc)
                    n=180 if fail_at is None else max(0,fail_at)
                    report=p.replay(out,self.pin,mpin)
                    self.assertEqual(report,p.old.strict_json((out/'summary.json').read_bytes()))
                    self.assertEqual(report['observed_batches'],n)
                    self.assertEqual(report['cleanup']['status'],'UNCONFIRMED' if fail_at==0 else 'NOT-STARTED' if fail_at==-1 else 'OWNED-LEADER-EXITED')
                    self.assertEqual(report['parent_protocol'],parent.PROTOCOL)
                    self.assertEqual(posted,[p.old.encoded(r['wire']) for r in self.plan['requests'][:180 if fail_at is None else 0 if fail_at==-1 else n+1]])
                    self.assertTrue(all(r['status']=='MISSING' and r.get('correct' if r['sequence']<144 else 'latent_label_matches') is None for r in report['rows'][n:]))
                    self.assertEqual(report['comparison']['frontier_status'],'INCOMPLETE' if n<18 else 'COMPUTED')
                    if fail_at==-1:
                        self.assertEqual(report['failure_stage'],'STARTUP'); self.assertEqual(report['attempts'],[])
                    elif fail_at is not None:
                        self.assertEqual(report['failure_message'],failure); self.assertFalse((out/f'{n+1:03d}-attempt.json').exists())
                    if n>144:
                        self.assertEqual(report['rows'][144]['latent_label_matches'],0); self.assertIsNone(report['rows'][144]['semantic_correct']); self.assertNotIn('correct',report['rows'][144])
                    endpath=out/'end.json'; endraw=endpath.read_bytes(); end=p.old.strict_json(endraw)
                    # Reject metadata contradictions even if artifact hashes are recomputed.
                    for change in ({'run_status':'BOGUS'}, {'failure_stage':'READINESS' if n else 'BOGUS'}, {'failure_message':None if fail_at is not None else 'DEADLINE'}):
                        endpath.write_bytes(p.old.encoded({**end,**change}))
                        with self.assertRaises(ValueError): p.replay(out,self.pin,mpin)
                    endpath.write_bytes(endraw)
                    endpath.write_bytes(p.old.encoded({**end,'cleanup':{'status':'UNCONFIRMED','failure':None}}))
                    with self.assertRaises(ValueError): p.replay(out,self.pin,mpin)
                    endpath.write_bytes(endraw)
                    unknown=out/'unexpected.json'; unknown.write_bytes(b'{}')
                    endpath.write_bytes(p.old.encoded({**end,'artifacts':{**end['artifacts'],'unexpected.json':p.artifact(unknown)}}))
                    with self.assertRaises(ValueError): p.replay(out,self.pin,mpin)
                    unknown.unlink(); endpath.write_bytes(endraw)
                    omitted=[name for name in ('models.json','server-local.log') if (out/name).exists()]
                    for name in omitted: (out/name).unlink()
                    with self.assertRaises(ValueError): p.replay(out,self.pin,mpin)
                    self.assertEqual(p.replay(out,self.pin,mpin,omitted),{**report,'omitted_artifacts':sorted(omitted),'artifact_verification':'PARTIAL-ORIGINALS-NOT-VERIFIED'})
                    with self.assertRaises(ValueError): p.replay(out,self.pin,mpin,omitted+['000-wire.json'])
                    (out/'000-wire.json').write_bytes(b'tampered')
                    with self.assertRaises(ValueError): p.replay(out,self.pin,mpin,omitted)

    def test_bounded_owned_cleanup(self):
        proc=Mock()
        proc.poll.return_value=None
        proc.wait.side_effect=[p.subprocess.TimeoutExpired('synthetic',5),p.subprocess.TimeoutExpired('synthetic',5)]
        with self.assertRaises(p.subprocess.TimeoutExpired): p.stop(proc)
        proc.terminate.assert_called_once_with()
        proc.kill.assert_called_once_with()
        self.assertEqual([c.kwargs for c in proc.wait.call_args_list],[{'timeout':5},{'timeout':5}])
        proc.reset_mock()
        proc.poll.return_value=0
        p.stop(proc)
        proc.terminate.assert_not_called()
        proc.kill.assert_not_called()
        p.stop(None)

    @unittest.skipUnless(os.name=='posix','POSIX deadline transport')
    def test_loopback_only(self):
        req=self.plan['requests'][144]; response=self.answer(req); posts=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                posts.append(self.rfile.read(int(self.headers['Content-Length']))); self.send_response(200); self.send_header('Content-Length',str(len(response))); self.end_headers(); self.wfile.write(response)
        server=HTTPServer(('127.0.0.1',0),Handler); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            with tempfile.TemporaryDirectory() as td,patch.object(parent.prior.parent.runtime,'PORT',server.server_port):
                self.assertIs(p.http,parent.http)
                path=Path(td)/'response.json'; body=p.old.encoded(req['wire'])
                self.assertEqual(p.http('POST','/v1/chat/completions',body,time.monotonic()+5,path),(200,response)); self.assertEqual(path.read_bytes(),response); self.assertEqual(posts,[body])
        finally: server.shutdown(); thread.join(5); server.server_close()


if __name__=='__main__': unittest.main()
