import io
import hashlib
import struct
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_symbol_scope as s
from research.lojban_tavi import local_information_gpu_missing_dependencies as m


class ScopeTest(unittest.TestCase):
    def test_versym_local_not_external_export(self):
        strings=b'\0foo\0'
        sym=bytes(24)+struct.pack('<IBBHQQ',1,0x10,0,1,0,0)
        data=bytearray(256); data[16:16+len(strings)]=strings
        data[32:32+len(sym)]=sym
        data[96:100]=struct.pack('<HH',0,0)
        sections={'.dynstr':(0,3,0,0,16,len(strings),0,0,1,0),
                  '.dynsym':(0,11,0,0,32,len(sym),0,0,8,24),
                  '.gnu.version':(0,0x6fffffff,0,0,96,4,1,0,2,2)}
        with patch.object(s.p.loader.elf,'section_table',return_value=sections):
            im,ex,indices=s.symbols(s.p.loader.elf.Reader(io.BytesIO(data),len(data)))
            self.assertEqual((im,ex,indices),([],[],[]))
            data[98:100]=struct.pack('<H',1)
            _,ex,_=s.symbols(s.p.loader.elf.Reader(io.BytesIO(data),len(data)))
            self.assertTrue(s.eligible(('foo',None,None,1,0,False),ex[0]))

    def test_rela_index_pin(self):
        rela=struct.pack('<QQq',0x400800,(1<<32)|7,0)
        tags=b''.join(struct.pack('<qQ',t,v) for t,v in [(7,0x400100),(8,24),(9,24),(0,0)])
        data=bytearray(512); data[64:64+len(tags)]=tags; data[256:280]=rela
        loads=[(1,4,0,0x400000,0,len(data),len(data),4096)]
        dyn=(2,4,64,0x400040,0,len(tags),len(tags),8)
        prior={'dynamic_symbol_section_count':2,'table_sha256':{'RELA':hashlib.sha256(rela).hexdigest()},'rela_count':1}
        with patch.object(s.surface,'headers',return_value=(None,None,loads,dyn)):
            self.assertEqual(s.referenced_indices(s.p.loader.elf.Reader(io.BytesIO(data),len(data)),prior),{1})
            with self.assertRaisesRegex(ValueError,'RELA pin'):
                s.referenced_indices(s.p.loader.elf.Reader(io.BytesIO(data),len(data)),{**prior,'table_sha256':{}})
            with self.assertRaisesRegex(ValueError,'symbol index'):
                s.referenced_indices(s.p.loader.elf.Reader(io.BytesIO(data),len(data)),{**prior,'dynamic_symbol_section_count':1})

    def test_eligibility(self):
        imp=('foo',None,None,1,0,False)
        self.assertTrue(s.eligible(imp,('foo','V1',1,0,False)))
        self.assertFalse(s.eligible(imp,('foo','V1',1,0,True)))
        self.assertFalse(s.eligible(imp,('foo',None,1,2,False)))
        self.assertTrue(s.eligible(imp,('foo',None,2,3,False)))
        self.assertFalse(s.eligible(imp,('bar',None,1,0,False)))
        versioned=('foo','V1','lib.so',1,0,False)
        self.assertTrue(s.eligible(versioned,('foo','V1',1,0,True)))
        self.assertFalse(s.eligible(versioned,('foo','V2',1,0,False)))

    def test_scope(self):
        imp=('foo',None,None,2,0,False)
        exp=[('foo',None,1,0,False)]
        self.assertEqual(s.classify(imp,{'host-lib':exp},{'host-lib'})[0],'STATIC-HOST-NONISOLATED')
        self.assertEqual(s.classify(imp,{'libcuda.so.1':exp},{'libcuda.so.1'})[0],'STATIC-HOST-NONISOLATED')
        self.assertEqual(s.classify(imp,{'host-lib':exp,'local':exp},{'host-lib'})[0],'AMBIGUOUS-SEARCH-UNVERIFIED')
        self.assertEqual(s.classify(imp,{'local':exp},set())[0],'STATIC-LOCAL-CANDIDATE')
        self.assertEqual(s.classify(imp,{'host-looking-local':exp},set())[0],'STATIC-LOCAL-CANDIDATE')
        self.assertEqual(s.classify(imp,{},set())[0],'NO-EXPORT-IN-OBSERVED-SUBSET')
        with self.assertRaises(ValueError): s.classify(imp,{},{'unknown'})

    def test_local_budget(self):
        spent=0
        def charge(n):
            nonlocal spent
            if spent+n>8: raise ValueError('cap')
            spent+=n
        rd=m.CappedReader(io.BytesIO(b'x'*16),16,charge)
        self.assertEqual(rd.read(0,4),b'xxxx')
        rd.count=0
        self.assertEqual(rd.read(4,4),b'xxxx')
        with self.assertRaises(ValueError): rd.read(8,1)


if __name__=='__main__': unittest.main()
