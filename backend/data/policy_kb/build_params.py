"""Validate policy front-matter and merge all `params` into policy_params.json.

Usage:  python build_params.py            (run from the policy_kb folder)

Checks:
  * every policy has the required front-matter fields
  * a param defined in more than one ACTIVE document has the same value everywhere
    (this is what stops policy text and rule code drifting apart)
  * a param from an archived version is kept separately, keyed by version
"""
import json
import sys
from pathlib import Path

import yaml  # pip install pyyaml

REQUIRED = {"slug", "title", "category", "version", "effective_from",
            "effective_to", "visibility", "params", "sources"}
ROOT = Path(__file__).parent / "policies"


def read_front_matter(path: Path) -> dict:
    """Parse and return the YAML metadata block from one policy markdown file."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path}: missing front-matter")
    _, fm, _body = text.split("---", 2)
    return yaml.safe_load(fm)


def main() -> int:
    """Validate all policy metadata and write active, archived, and ownership parameter data."""
    merged, owners, archived, docs, errors = {}, {}, {}, [], []
    for path in sorted(ROOT.rglob("*.md")):
        fm = read_front_matter(path)
        missing = REQUIRED - fm.keys()
        if missing:
            errors.append(f"{path.name}: missing fields {sorted(missing)}")
            continue
        active = fm["effective_to"] is None
        docs.append({"file": str(path.relative_to(ROOT)), "slug": fm["slug"],
                     "version": fm["version"], "visibility": fm["visibility"],
                     "active": active, "ingest_into_rag": fm.get("ingest_into_rag", True)})
        if not active:
            archived[f'{fm["slug"]}@v{fm["version"]}'] = {
                "effective_from": str(fm["effective_from"]),
                "effective_to": str(fm["effective_to"]),
                "params": fm["params"]}
            continue
        for key, value in fm["params"].items():
            if key in merged and merged[key] != value:
                errors.append(f"param '{key}' conflicts: {owners[key]}={merged[key]!r} "
                              f"vs {fm['slug']}={value!r}")
            merged.setdefault(key, value)
            owners.setdefault(key, fm["slug"])

    if errors:
        print("FAILED:\n  " + "\n  ".join(errors))
        return 1
    out = {"active_params": merged, "param_owner": owners,
           "archived_versions": archived, "documents": docs}
    (ROOT.parent / "policy_params.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"OK: {len(docs)} documents, {len(merged)} active params -> policy_params.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
