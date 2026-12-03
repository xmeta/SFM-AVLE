import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import paired_concepts as p


class PairedConceptsTest(unittest.TestCase):
    def test_frozen_population(self):
        result=p.run()
        self.assertEqual(result["results"],p.contract()[0]["expected"])
        self.assertEqual(result["certification_effect"],"NONE")
        self.assertEqual(result["learning"],"NOT-MEASURED")

    def test_independent_names_and_atomic_install(self):
        s=p.Session()
        s.install("di nu po pu")
        for msg in ("di nu so pu","di mu nu pu","di mu mu pu","di mu po tu",
                    "di mu po pu extra","di mu"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                s.install(msg)
        with self.assertRaises(ValueError):
            s.request("da ba mu pu")
        s.install("di mu no po pu")
        self.assertEqual(s.request("da ba ke nu pu mu pu"),
                         ("q","forall",("and",("p",0),("not",("p",0)))))
        self.assertFalse(p.u.evaluate(s.request("da ba ke nu pu mu pu"),255,"concept"))
        with self.assertRaises(ValueError):
            p.Session().request("da ba nu pu")

    def test_capture_and_argument_order(self):
        s=p.Session()
        s.install("di nu bi ro tu pu")
        s.install("di mu bi ro pu tu")
        ast=s.request("da ba bi ke nu tu mu pu")
        self.assertEqual(ast,("q","forall",("q","exists",("and",
            ("q","exists",("r",0,2)),("q","exists",("r",2,1))))))
        ast=s.request("da ba bi ke nu pu mu tu")
        self.assertEqual(ast,("q","forall",("q","exists",("and",
            ("q","exists",("r",1,2)),("q","exists",("r",2,0))))))
        self.assertEqual(s.request("da ba ke bi mu tu nu pu"),
            ("q","forall",("and",("q","exists",("q","exists",("r",2,0))),
                                  ("q","exists",("r",0,1)))))

    def test_invalid_frames(self):
        s=p.Session()
        s.install("di mu po pu")
        for msg in ("da mu pu","da ba mu tu","da ba nu pu","da ba bi ba mu pu",
                    "da ba mu pu extra","da  ba mu pu","da ba mu pu\n",
                    "da "+"no "*64+"ba mu pu"):
            with self.subTest(msg=msg),self.assertRaises(ValueError):
                s.request(msg)

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(p.PATH.read_bytes()+b" ")
            with patch.object(p,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                p.contract()


if __name__=="__main__":
    unittest.main()
