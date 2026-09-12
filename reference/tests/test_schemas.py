import json
import unittest
from pathlib import Path


class SchemaTests(unittest.TestCase):
    def test_all_schemas_are_valid_json_documents(self):
        root = Path(__file__).resolve().parents[1] / "schemas"
        files = sorted(root.glob("*.schema.json"))
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            data = json.loads(path.read_text())
            self.assertEqual("https://json-schema.org/draft/2020-12/schema", data["$schema"])


if __name__ == "__main__":
    unittest.main()
