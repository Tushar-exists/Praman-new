"""Builds the package for `uvx`: with the site in it, and the exact versions of uv.lock, so that
everybody gets what the tests ran on.

    npm --prefix web run build && python3 .github/wheel.py   # writes dist/praman-….whl"""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).parents[1]
EXPORT = "uv export --frozen --no-dev --no-emit-project --no-hashes --no-annotate --no-header"


def main() -> None:
    lines = subprocess.run(  # noqa: S603
        EXPORT.split(), cwd=HERE, check=True, capture_output=True, text=True
    ).stdout.splitlines()
    # "+cpu" is a build of PyTorch that only its own index has. `--torch-backend cpu` picks it.
    pins = [line.replace("+cpu", "") for line in lines if line.strip()]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        copy = Path(folder) / "praman"
        shutil.copytree(
            HERE / "praman", copy / "praman", ignore=shutil.ignore_patterns("__pycache__", "site")
        )
        shutil.copytree(HERE / "web/dist", copy / "praman/site")
        for name in ("README.md", "LICENSE"):
            shutil.copy(HERE / name, copy)
        project = (HERE / "pyproject.toml").read_text("utf-8")
        exact = f"dependencies = {json.dumps(pins, indent=2)}\n"
        project, found = re.subn(
            r"^dependencies = \[.*?^\]\n", lambda _: exact, project, flags=re.M | re.S
        )
        assert found == 1, "pyproject.toml has changed"
        (copy / "pyproject.toml").write_text(project, "utf-8")
        subprocess.run(  # noqa: S603
            ["uv", "build", "--wheel", "--out-dir", str(HERE / "dist"), str(copy)],
            check=True,  # noqa: S607
        )


if __name__ == "__main__":
    main()
