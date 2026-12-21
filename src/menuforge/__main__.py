"""Allow ``python -m menuforge``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
