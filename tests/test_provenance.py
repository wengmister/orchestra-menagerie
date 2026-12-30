"""Every parameter in the catalog needs a source, including negative examples."""
import copy
import unittest

from orchestra_menagerie.generator.provenance import RECORD, check, fields, missing_documents
from helpers import MODELS


class Provenance(unittest.TestCase):
    def rejected(self, models=MODELS, record=RECORD):
        with self.assertRaises(ValueError):
            check(models, record)

    def test_coverage(self):
        check()
        self.assertEqual(missing_documents(), [])

    def test_undocumented_model_or_field(self):
        for name in MODELS:
            models, record = copy.deepcopy(MODELS), copy.deepcopy(RECORD)
            models[name]["new_dimension"] = 12
            self.rejected(models)
            del record["models"][name]
            self.rejected(record=record)

    def test_unknown_source(self):
        record = copy.deepcopy(RECORD)
        record["families"]["piston"][0][1] = "a guess"
        self.rejected(record=record)

    def test_uncertainty(self):
        for name in MODELS:
            # An assumption with neither a range nor a note that it is unquantified.
            record = copy.deepcopy(RECORD)
            entry = record["models"][name]
            key = next(key for key, (kind, _) in fields(name).items() if kind == "assumed")
            entry["ranges"].pop(key, None)
            entry["unquantified"] = [k for k in entry["unquantified"] if k != key]
            self.rejected(record=record)
        for change in ({"bounds": [1, 2]}, {"bounds": [11, float("inf")]},
                       {"kind": "published"}, {"basis": ""}):
            record = copy.deepcopy(RECORD)
            record["models"]["trumpet"]["ranges"]["preload_mm"].update(change)
            self.rejected(record=record)
