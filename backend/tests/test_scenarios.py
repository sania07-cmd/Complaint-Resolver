"""Rule-engine oracle: all 78 gold scenarios must match (needs the seeded database)."""
from app.db import SessionLocal
from app.services.evaluation import scenarios


def test_all_78_scenarios_match_gold_labels():
    """Compare every frozen decision output with its gold labels and unsafe-action guard."""
    with SessionLocal() as db:
        r = scenarios(db)
    failed = [x["id"] for x in r["rows"] if not x["pass"]]
    assert r["n"] == 78
    assert failed == [], failed
    assert r["unsafe_auto"] == 0
