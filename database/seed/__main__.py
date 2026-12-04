"""CLI entrypoint: python -m database.seed."""

from __future__ import annotations

import json

from database.seed.indian_workshop import reset_demo_database
from database.session import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        result = reset_demo_database(db, actor_id="cli_seed")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
