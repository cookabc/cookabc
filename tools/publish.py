"""Validate a complete build before replacing the published artwork."""

import shutil
import tempfile
from pathlib import Path

from check_assets import check


def build_artwork(root, output, render):
    # Keep the backup outside the disposable staging directory so a failed
    # rollback or interrupted directory rename leaves the old proof recoverable.
    backup = output.with_name("." + output.name + ".previous")
    if backup.exists():
        raise FileExistsError(f"Inspect the previous build before continuing: {backup}")
    with tempfile.TemporaryDirectory(dir=root, prefix=".proof-") as temp:
        stage = Path(temp)
        for name in ("README.md", "README.zh-CN.md"):
            shutil.copyfile(root / name, stage / name)
        candidate = stage / output.relative_to(root)
        candidate.mkdir(parents=True)
        render(candidate)
        errors, count = check(stage)
        if not count or errors:
            raise ValueError("Invalid proof build\n" + "\n".join(errors))
        had_previous = output.exists()
        if had_previous:
            output.rename(backup)
        try:
            candidate.rename(output)
        except BaseException:
            if had_previous:
                backup.rename(output)
            raise
        if had_previous:
            shutil.rmtree(backup)
