import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_execution_preflight as c


class ExecutionPreflightTest(unittest.TestCase):
    def test_real_transfer_denial_pinned_contract(self):
        v9,_=c.a.old.pinned_record(c.pre.HERE/"local_information_gpu_e1_progress_v9.json",c.V9)
        old=v9["admission"]
        self.assertEqual(c.r.digest(c.r.encoded(old)),c.ADMISSION)
        result=c.placement_admission(old["placement"],old["resources"],old["gguf_metadata_gap"])
        self.assertEqual(result["required_payload_bytes"],3278668160)
        self.assertEqual(result["existing_backend_remaining_authorized_bytes"],0)
        self.assertEqual(result["gguf_metadata_bytes_beyond_confirmed_prefix"],688310)
        self.assertFalse(result["live_transfer_authorized"])
        self.assertFalse(result["live_executor_implemented"])
        self.assertFalse(result["current_resource_point_verified"])
        self.assertEqual(result["historical_resource_deficits_mib"],{"vram":1056,"wsl":0,"host":641})
        old["placement"]["transfer_authorized"]=True
        with self.assertRaises(ValueError):
            c.placement_admission(old["placement"],old["resources"],old["gguf_metadata_gap"])

    def test_bad_pin_redacted_and_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"input.json"
            p.write_bytes(b"{}")
            stream=io.StringIO()
            with patch("sys.argv",["preflight","inspect","--config",str(p),"--config-sha256","0"*64]),redirect_stdout(stream):
                self.assertEqual(c.main(),2)
            result=c.r.strict_json(stream.getvalue())
            self.assertNotIn(str(p),stream.getvalue())
            self.assertFalse(result["live_transfer_authorized"])
            self.assertEqual(p.read_bytes(),b"{}")
