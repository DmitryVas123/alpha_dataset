"""Architecture boundary tests for alpha_dataset.

Enforces the two hard isolation rules from gpx_model ADR-045 and ADR-041:
1. Only ``alpha.library`` is imported from ``alpha``, and only inside
   ``alpha_dataset.alpha_api``.
2. ``garmin_fit_sdk`` is isolated to ``fit_check`` (never imported elsewhere).
3. No GPX/FIT files live outside ``tests/fixtures/``.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "alpha_dataset"
TESTS = ROOT / "tests"
ALPHA_API_FILE = SRC / "alpha_api.py"


def _imported_roots(path: Path) -> list[tuple[str, str | None]]:
    """Return ``(module, imported_name)`` pairs for all imports in ``path``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[str, str | None]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((alias.name, None))
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            for alias in node.names:
                found.append((node.module, alias.name))
    return found


def test_only_alpha_api_imports_alpha_and_only_alpha_library() -> None:
    for py_file in sorted(list(SRC.rglob("*.py")) + list(TESTS.rglob("*.py"))):
        for module, name in _imported_roots(py_file):
            is_alpha = module == "alpha" or module.startswith("alpha.")
            if not is_alpha:
                continue
            assert py_file == ALPHA_API_FILE, (
                f"{py_file.relative_to(ROOT)} imports {module!r}; "
                "import `alpha` from `alpha_dataset.alpha_api` instead (ADR-045)."
            )
            allowed = (module == "alpha" and name == "library") or (
                module == "alpha.library"
            )
            assert allowed, (
                f"{py_file.relative_to(ROOT)} imports internal module "
                f"{module!r} ({name!r}); only `alpha.library` is allowed (ADR-045)."
            )


def test_garmin_fit_sdk_is_isolated() -> None:
    allowed_files = {SRC / "fit_check.py", TESTS / "test_fit_check.py"}
    for py_file in sorted(list(SRC.rglob("*.py")) + list(TESTS.rglob("*.py"))):
        if py_file in allowed_files:
            continue
        for module, _ in _imported_roots(py_file):
            assert not (
                module == "garmin_fit_sdk" or module.startswith("garmin_fit_sdk.")
            ), f"{py_file.relative_to(ROOT)} must not import garmin_fit_sdk (ADR-041)."


def test_no_raw_track_files_in_tracked_tree() -> None:
    fixtures_dir = TESTS / "fixtures"
    raw_dir = ROOT / "data" / "raw"
    for suffix in ("*.gpx", "*.fit", "*.fit.gz"):
        for path in ROOT.rglob(suffix):
            if ".venv" in path.parts:
                continue
            if raw_dir in path.parents:
                continue
            assert fixtures_dir in path.parents, (
                f"Track file {path.relative_to(ROOT)} found outside "
                "tests/fixtures/ or data/raw/."
            )
