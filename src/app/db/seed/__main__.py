"""Allow ``python -m app.db.seed``."""

from app.db.seed.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
