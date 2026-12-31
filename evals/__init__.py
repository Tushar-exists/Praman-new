"""Scripts that measure the real models. They print every language, also into a file on Windows."""

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore
