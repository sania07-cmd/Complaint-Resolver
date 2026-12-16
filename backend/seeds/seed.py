"""Load the simulated store (CSV) and the policy KB into Postgres.

Run after `alembic upgrade head`. Safe to run twice: it skips if users exist.
    python -m seeds.seed
"""
import re
import sys
from pathlib import Path

import bcrypt
import psycopg
import yaml

from app.config import DATA_DIR, settings
from app.services.audit import record_raw

STORE = DATA_DIR / "store"
TABLES = ["users", "products", "orders", "order_items", "payments", "shipments", "refunds", "prior_tickets"]


def pg_url() -> str:
    """Convert the SQLAlchemy PostgreSQL URL to the equivalent psycopg URL."""
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def load_csvs(cur, schemas: tuple[str, ...] = ("public", "golden")) -> None:
    """Copy each store CSV into the given schemas (public + frozen golden copy) and set demo password hashes."""
    for t in TABLES:
        path = STORE / f"{t}.csv"
        header = path.open(encoding="utf-8").readline().strip()
        for schema in schemas:
            with cur.copy(f"COPY {schema}.{t} ({header}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')") as cp:
                cp.write(path.read_bytes())
        print(f"  {t}: loaded")
    pw = bcrypt.hashpw(settings.demo_password.encode(), bcrypt.gensalt(rounds=10)).decode()
    cur.execute("UPDATE public.users SET password_hash=%s", (pw,))


def split_front_matter(text: str) -> tuple[dict, str]:
    """Separate YAML front matter from a policy document, returning empty metadata if absent."""
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return (yaml.safe_load(m.group(1)), m.group(2)) if m else ({}, text)


def load_policies(cur) -> int:
    """Insert customer-visible policy sections as retrieval chunks and return their count."""
    n = 0
    root = DATA_DIR / "policy_kb" / "policies"
    for path in sorted(root.rglob("*.md")):
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        if meta.get("visibility") == "internal":
            continue  # internal controls are never retrieved or cited to customers
        parts = re.split(r"^## ", body, flags=re.M)
        for part in parts[1:]:
            section, _, text = part.partition("\n")
            cur.execute(
                """INSERT INTO policy_chunks (slug, title, version, category, section, body, effective_from, effective_to)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (meta["slug"], meta["title"], meta.get("version", 1), meta.get("category"), section.strip(),
                 text.strip(), meta.get("effective_from"), meta.get("effective_to")))
            n += 1
    return n


def main() -> None:
    """Seed an empty database from CSV and policy files unless ``--force`` is supplied."""
    with psycopg.connect(pg_url()) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM users")
        if cur.fetchone()[0] > 0 and "--force" not in sys.argv:
            print("Seed skipped: data already present (use `docker compose down -v` to reset).")
            return
        print("Loading store CSVs…")
        load_csvs(cur)
        n = load_policies(cur)
        print(f"  policy_chunks: {n} sections")
        record_raw(cur, "SYSTEM", None, "SEED_LOADED", {"tables": TABLES, "policy_chunks": n})
        conn.commit()
    print("Seed complete.")


if __name__ == "__main__":
    main()
