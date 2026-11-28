"""Deploy the working tree to the HF Space via huggingface_hub.upload_folder.

Why this and not ``git push``: HF Spaces rejects any blob >10 MB across the
entire git history unless tracked via LFS. The repo's git history carries
several historical large files (a regenerated ``eval/results/comparison.png``
from Sessions 24/27, the early-Session ``data/raw_me/*.pdf`` before it was
gitignored) that would force us to either migrate the GitHub repo to LFS
or rewrite history. Both are heavier than the Space deserves.

``upload_folder`` uploads a snapshot of the working tree directly via the
Hub API — LFS is negotiated transparently for files crossing the size
threshold, and each upload adds one commit to the Space's history (past
revisions stay downloadable). The GitHub repo stays untouched.

Run from repo root:

    uv run python scripts/deploy_to_space.py ["commit message"]

Reads ``HF_TOKEN`` from ``.env`` (write scope on the Space).
"""

from __future__ import annotations

import os
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub import HfApi

REPO_ROOT = Path(__file__).resolve().parent.parent
SPACE_ID = "Alejandrofupi/digital-twin"
DB_DIR = "data/preprocessed_db"

# Tracked files the Space does not need. Everything .gitignore ignores is
# already left out by ``upload_paths``, so this list holds only deploy-only
# exclusions and never repeats .gitignore (#66: a hand-kept copy drifted and
# shipped the private visitor logs under ``data/audits/``).
DEPLOY_EXCLUDE = [
    "uv.lock",
    ".env.example",
    "scripts/deploy_to_space.py",
    "scripts/verify_slice_b*.py",
]


def upload_paths(root: Path) -> list[str]:
    """Files git does not ignore (tracked or new) minus DEPLOY_EXCLUDE, plus the
    runtime ChromaDB at ``data/preprocessed_db/`` (gitignored for size, needed
    by the Space)."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout.split("\0")
    paths = [
        p for p in listed
        if p and (root / p).is_file() and not any(fnmatch(p, pat) for pat in DEPLOY_EXCLUDE)
    ]
    db = root / DB_DIR
    paths += sorted(f.relative_to(root).as_posix() for f in db.rglob("*") if f.is_file())
    return paths


def main() -> int:
    load_dotenv(REPO_ROOT / ".env", override=True)
    token = os.environ.get("HF_TOKEN")
    if not token:
        print("ERROR: HF_TOKEN not set in .env", file=sys.stderr)
        return 1

    if not (REPO_ROOT / DB_DIR / "chroma.sqlite3").exists():
        # delete_patterns below would wipe the Space's store if the local one
        # is missing; refuse rather than deploy an app with no vector store.
        print(f"ERROR: {DB_DIR}/chroma.sqlite3 missing; run `uv run python src/ingest.py`", file=sys.stderr)
        return 1

    api = HfApi(token=token)
    print(f"Uploading working tree at {REPO_ROOT} -> {SPACE_ID} (Space)...")
    api.upload_folder(
        folder_path=str(REPO_ROOT),
        repo_id=SPACE_ID,
        repo_type="space",
        allow_patterns=upload_paths(REPO_ROOT),
        # Make the Space match the upload set: drop every Space file not in it
        # (a stale HNSW segment after a re-ingest, #58; a file deleted or newly
        # gitignored here, #66). Uploaded files are not deleted, and
        # huggingface_hub always keeps .gitattributes.
        delete_patterns=["*"],
        commit_message=" ".join(sys.argv[1:]) or "Deploy: sync working tree",
    )
    print(f"Done. Watch the build at https://huggingface.co/spaces/{SPACE_ID}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
