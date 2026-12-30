"""Every catalog parameter needs a source, a classification and stated limits."""
import math

from .._data import MODELS, ROOT, read

RECORD = read("provenance.json")
KINDS = ("published", "derived", "reported", "assumed")


def fields(name, record=RECORD):
    """Map each parameter of one model to its (kind, source document)."""
    entry = record["models"][name]
    result = {}
    for kind, source, keys in record["families"][entry["family"]] + entry["extra"]:
        if kind not in KINDS or source not in record["sources"]:
            raise ValueError(f"Invalid parameter source or label for {name} / {keys}")
        for key in keys.split():
            if key in result:
                raise ValueError(f"{name} has multiple claims for {key}")
            result[key] = kind, record["sources"][source]
    return result


def _check_range(name, key, value, info, kind):
    bounds = info["bounds"]
    if not (len(bounds) == 2 and all(map(math.isfinite, bounds)) and bounds[0] <= value <= bounds[1]
            and bounds[0] < bounds[1] and info["basis"].strip()
            and info["kind"] in ("published", "sensitivity")
            and (info["kind"] == "sensitivity" or kind == "published")):
        raise ValueError(f"{name} has an invalid range for {key}")


def check(models=MODELS, record=RECORD):
    """Raise unless the record covers exactly the parameters in the catalog."""
    if models.keys() != record["models"].keys():
        raise ValueError("Catalog and provenance must cover the same models")
    for name, parameters in models.items():
        entry = record["models"][name]
        if entry["family"] != parameters["family"]:
            raise ValueError(f"{name} is recorded under another family")
        if not entry["scope"].strip() or not entry["limits"].strip():
            raise ValueError(f"{name} must state its scope and limits")
        known = fields(name, record)
        mismatch = (parameters.keys() - {"family"}) ^ known.keys()
        if mismatch:
            raise ValueError(f"Missing or stale provenance for {name} / {sorted(mismatch)}")
        # Each assumption carries a range or is listed as unquantified.
        assumed = {key for key, (kind, _) in known.items() if kind == "assumed"}
        if set(entry["unquantified"]) != assumed - entry["ranges"].keys():
            raise ValueError(f"{name} must cover every assumption exactly once")
        for key, info in entry["ranges"].items():
            _check_range(name, key, parameters[key], info, known[key][0])


def missing_documents(record=RECORD):
    """Source documents live in the repository and are not installed."""
    return [path for path in record["sources"].values() if not (ROOT.parent / path).is_file()]
