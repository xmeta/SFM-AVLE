import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_missing_dependencies as m


class MissingTest(unittest.TestCase):
    def fixture(self,root):
        names=['llama-server','liba.so.1','libb.so.1','liba.so']
        pins={n:{'bytes':3000000,'sha256':'a'*64} for n in names}
        inv={'schema':'E1-FINAL-LAYOUT/1','expected':pins,'candidates':{n:{'kind':'exact-copy'} for n in names}}
        raw=m.p.r.encoded(inv); ip=root/'inventory.json'; ip.write_bytes(raw); ih=m.p.r.digest(raw)
        needed={names[0]:[names[1]],names[1]:[names[2]],names[2]:[]}
        obs={}; vers={}; evidence={}; nodes=[]; edges=[]
        for n,needs in needed.items():
            o={'filename':n,'soname':n,'needed':needs,'runpath':'ORIGIN','rpath':'ABSENT','dynamic_tables_sha256':'b'*64,'logical_read_bytes':64,'source_bytes':pins[n]['bytes'],'provider_class':'EXPLICIT-LOCAL-CANDIDATE','stat_pin_matched':True,'stat_continuity':True}
            o['metadata_sha256']=m.p.loader.sha(o); obs[n]=o
            v={'logical_read_bytes':32,'versioned_undefined_imports':[],'versioned_exports':[]}; vers[n]=v
            evidence[n]={'source_metadata_sha256':o['metadata_sha256'],'proposed_metadata_sha256':o['metadata_sha256'],'version_metadata_sha256':m.p.loader.sha(v),'content_pin':pins[n],'stat_continuity_verified':True,'kind':'exact-copy','actual_flat_placement_verified':False}
            nodes.append({'id':n,'filename':n,'source_bytes':pins[n]['bytes'],'provider_class':'EXPLICIT-LOCAL-CANDIDATE','stat_pin_matched':True,'metadata_sha256':o['metadata_sha256']})
            edges.extend({'consumer':n,'provider':b,'needed':b,'status':'CANDIDATE','search':'ORIGIN','inherited_rpath':False} for b in needs)
        graph={'root_id':names[0],'flat_layout_sha256':ih,'unresolved_count':0,'nodes':nodes,'edges':edges}
        rep={'schema':'E1-PROPOSED-PROVIDER-CLOSURE/1','layout_inventory_sha256':ih,'provider_evidence':evidence,'proposed_graph':{'flat_layout_sha256':ih,'graphs':[graph]}}
        return ip,ih,rep,obs,vers

    def run_fixture(self,root,*,mutate=None,budget=m.TOTAL_CAP,shared=False,damaged=False):
        ip,ih,rep,obs,vers=self.fixture(root)
        if mutate: mutate(rep,obs,vers)
        pp=root/'provider.json'; raw=m.p.r.encoded(rep); pp.write_bytes(raw); ph=m.p.r.digest(raw)
        if damaged: pp.write_bytes(raw+b' ')
        for name in obs:
            with (root/name).open('xb') as f: f.truncate(3000000)
        def candidate(name,pin,entry):
            path=root/name; st=path.stat()
            fp={k:getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mode','st_nlink','st_mtime_ns','st_ctime_ns')}
            if shared: fp['st_ino']=(root/'liba.so.1').stat().st_ino
            return {'path':path,'stat':fp}
        def snapshot(path): return candidate(path.name,None,None)['stat']
        active=[]
        def parse(rd):
            rd.read(0,64)
            name=Path(rd.f.name).name if isinstance(rd.f.name,str) else next(n for n in obs if (root/n).stat().st_ino==m.os.fstat(rd.f.fileno()).st_ino)
            active[:]=[name,rd.f]
            return {k:copy.deepcopy(v) for k,v in obs[name].items() if k not in ('filename','source_bytes','provider_class','stat_pin_matched','stat_continuity','metadata_sha256')}
        def versions(rd):
            assert rd.count==0 and rd.f is active[1]
            rd.read(0,32)
            return copy.deepcopy(vers[active[0]])
        with patch.object(m.p.layout,'historical_inventory_matches',return_value=True), patch.object(m.p.layout,'candidate',side_effect=candidate), patch.object(m.p.layout,'snapshot',side_effect=snapshot), patch.object(m.p.loader,'parse',side_effect=parse), patch.object(m.p,'version_labels',side_effect=versions):
            return m.observe(ip,ih,pp,ph,['llama-server'],budget_limit=budget)

    def test_recursive_exact_names(self):
        with tempfile.TemporaryDirectory() as td:
            r=self.run_fixture(Path(td))
            self.assertEqual(r['missing_names'],['liba.so.1','libb.so.1'])
            self.assertEqual(r['total_elf_metadata_bytes'],192)
            self.assertEqual(r['missing_required_bytes'],6000000)
            self.assertEqual(r['minimum_combined_selection_cap'],9000000)
            self.assertFalse(r['actual_loader_verified'])
            self.assertFalse(r['staged_names_independently_validated'])

    def test_damaged_pin(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'record digest'): self.run_fixture(Path(td),damaged=True)

    def test_missing_unknown_provider(self):
        for provider in (None,'unknown'):
            with tempfile.TemporaryDirectory() as td:
                def mutate(rep,obs,vers): rep['proposed_graph']['graphs'][0]['edges'][0]['provider']=provider
                with self.assertRaisesRegex(ValueError,'unknown provider'): self.run_fixture(Path(td),mutate=mutate)

    def test_budget_and_alias(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'read budget'): self.run_fixture(Path(td),budget=100)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'shared candidate inode'): self.run_fixture(Path(td),shared=True)
        with tempfile.TemporaryDirectory() as td:
            def mutate(rep,obs,vers):
                name='liba.so.1'; o=obs[name]; o['soname']='liba.so'
                o.pop('metadata_sha256'); o['metadata_sha256']=m.p.loader.sha(o)
                ev=rep['provider_evidence'][name]
                ev['source_metadata_sha256']=ev['proposed_metadata_sha256']=o['metadata_sha256']
                for node in rep['proposed_graph']['graphs'][0]['nodes']:
                    if node['id']==name: node['metadata_sha256']=o['metadata_sha256']
            with self.assertRaisesRegex(ValueError,'alias or dependency'): self.run_fixture(Path(td),mutate=mutate)

    def test_metadata_pin(self):
        with tempfile.TemporaryDirectory() as td:
            def mutate(rep,obs,vers): vers['liba.so.1']['versioned_exports']=[['x','v']]
            with self.assertRaisesRegex(ValueError,'metadata pin'): self.run_fixture(Path(td),mutate=mutate)

    def test_edge_policy_and_evidence_class(self):
        with tempfile.TemporaryDirectory() as td:
            def mutate(rep,obs,vers): rep['proposed_graph']['graphs'][0]['edges'][0]['search']='EXPLICIT-HOST'
            with self.assertRaisesRegex(ValueError,'edge search policy'): self.run_fixture(Path(td),mutate=mutate)
        with tempfile.TemporaryDirectory() as td:
            def mutate(rep,obs,vers): rep['provider_evidence']['liba.so.1']['kind']='HOST-NONISOLATED'
            with self.assertRaisesRegex(ValueError,'local evidence class'): self.run_fixture(Path(td),mutate=mutate)


if __name__=='__main__': unittest.main()
