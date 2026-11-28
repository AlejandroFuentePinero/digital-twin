import importlib.util
import subprocess
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "deploy_to_space", Path(__file__).parent.parent / "scripts" / "deploy_to_space.py"
)
deploy_to_space = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(deploy_to_space)


def _write(root: Path, rel: str, text: str = "x") -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_upload_set_skips_gitignored_files_but_keeps_runtime_db(tmp_path):
    """The deploy uploads only what git does not ignore, plus the runtime vector store."""
    _git(tmp_path, "init", "-q")
    _write(tmp_path, ".gitignore", "data/audits/\ndata/preprocessed_db/\n")
    _write(tmp_path, "src/app.py")
    _write(tmp_path, "data/audits/2026-11/snapshot/logs/2026-11-01.jsonl")
    _write(tmp_path, "data/preprocessed_db/chroma.sqlite3")
    _write(tmp_path, "data/preprocessed_db/seg/data_level0.bin")
    _write(tmp_path, "src/new_module.py")  # untracked, not ignored
    _git(tmp_path, "add", ".gitignore", "src/app.py")

    assert set(deploy_to_space.upload_paths(tmp_path)) == {
        ".gitignore",
        "src/app.py",
        "src/new_module.py",
        "data/preprocessed_db/chroma.sqlite3",
        "data/preprocessed_db/seg/data_level0.bin",
    }


def test_upload_set_skips_deploy_only_exclusions_and_deleted_files(tmp_path):
    """Tracked files the Space does not need, and files deleted from the working tree, are not uploaded."""
    _git(tmp_path, "init", "-q")
    _write(tmp_path, "src/app.py")
    _write(tmp_path, "uv.lock")
    _write(tmp_path, "scripts/deploy_to_space.py")
    _write(tmp_path, "src/removed.py")
    _git(tmp_path, "add", ".")
    (tmp_path / "src/removed.py").unlink()

    assert deploy_to_space.upload_paths(tmp_path) == ["src/app.py"]
