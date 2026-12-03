import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import unified_scope as u


class UnifiedScopeTest(unittest.TestCase):
    def test_frozen_populations(self):
        result=u.run()
        self.assertEqual(result["results"],u.contract()[0]["expected"])
        self.assertEqual(result["learning"],"NOT-MEASURED")
        self.assertEqual(result["certification_effect"],"NONE")

    def test_capture_and_sibling_scopes(self):
        s=u.Session()
        s.install("di nu bi ro tu pu")
        ast=s.request("da ba ke bi nu tu nu pu")
        self.assertEqual(ast,("q","forall",("and",
            ("q","exists",("q","exists",("r",0,2))),
            ("q","exists",("r",0,1)))))
        # Same caller depth, distinct outer/inner parameter binding.
        a=s.request("da ba bi ke nu tu nu pu")
        self.assertEqual(a,("q","forall",("q","exists",("and",
            ("q","exists",("r",0,2)),("q","exists",("r",1,2))))))
        # A relation true only for outer parameter 0 makes the difference
        # observable when the parameter is fixed by another predicate.
        b=s.request("da bi bi ke po tu ke no po pu nu tu")
        c=s.request("da bi bi ke po tu ke no po pu nu pu")
        mask=(1<<0)|(1<<4)
        self.assertTrue(u.evaluate(b,mask,"concept"))
        self.assertFalse(u.evaluate(c,mask,"concept"))

    def test_definition_atomic_and_nonrecursive(self):
        s=u.Session()
        for msg in ("di nu nu pu","di nu po tu","di nu ba ba po pu",
                    "di nu po pu trailing","di nu"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                s.install(msg)
        with self.assertRaises(ValueError):
            s.request("da ba nu pu")
        self.assertEqual(s.install("di nu po pu"),("p",0))
        with self.assertRaises(ValueError):
            s.install("di nu so pu")
        self.assertEqual(s.request("da ba nu pu"),("q","forall",("p",0)))
        with self.assertRaises(ValueError):
            u.Session().request("da ba nu pu")

    def test_reject_invalid_frames(self):
        s=u.Session()
        s.install("di nu po pu")
        for msg in ("da po pu","da ba po tu","da ba ke bi po pu po tu",
                    "da ba bi ba po pu","da ba nu tu","da ba po pu trailing",
                    "da  ba po pu","da ba po pu\n","da "+"no "*64+"ba po pu"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                s.request(msg)
        self.assertEqual(s.request("da ba ke bi po pu po pu"),
                         ("q","forall",("and",("q","exists",("p",1)),("p",0))))

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"contract.json"
            p.write_bytes(u.PATH.read_bytes()+b" ")
            with patch.object(u,"PATH",p),self.assertRaisesRegex(ValueError,"contract changed"):
                u.contract()


if __name__=="__main__":
    unittest.main()
