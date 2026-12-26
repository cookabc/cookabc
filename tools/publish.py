import shutil
import tempfile
from pathlib import Path

from check_assets import check


def previous_path(root, output):
    relative = output.relative_to(root)
    if len(relative.parts) < 2 or relative.parts[0] != "assets" or ".." in relative.parts:
        raise ValueError("Expected a release directory inside assets")
    if output.resolve() != root.resolve() / relative or output.is_symlink():
        raise ValueError("Linked output directory")
    backup = output.with_name("." + output.name + ".previous")
    if backup.is_symlink():
        raise ValueError("Linked previous directory")
    return backup


def files(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Invalid release directory: {folder.name}")
    names = set()
    for file in folder.iterdir():
        if file.is_symlink() or not file.is_file():
            raise ValueError(f"Unexpected release entry: {file.name}")
        names.add(file.name)
    return names


def validate(root, stage, candidate):
    names = files(candidate)
    for name in ("README.md", "README.zh-CN.md"):
        shutil.copyfile(root / name, stage / name)
    errors, count = check(stage)
    if errors or not count or len(names) != count:
        raise ValueError("Invalid proof build or unreferenced artwork\n" + "\n".join(errors))
    return names


def restore_artwork(root, output):
    backup = previous_path(root, output)
    if output.exists() and backup.exists():
        raise FileExistsError("Both the published and previous releases exist")
    source = backup if backup.exists() else output
    if not source.exists():
        raise FileNotFoundError("No release to recover")
    names = files(source)
    with tempfile.TemporaryDirectory(dir=root, prefix=".proof-") as temp:
        stage = Path(temp)
        candidate = stage / output.relative_to(root)
        candidate.mkdir(parents=True)
        for name in names:
            shutil.copyfile(source / name, candidate / name)
        validate(root, stage, candidate)
        if source == output:
            return False
        if output.exists() or output.is_symlink():
            raise FileExistsError("A published release appeared during recovery")
        backup.rename(output)
        return True


def build_artwork(root, output, render):
    backup = previous_path(root, output)
    if backup.exists():
        raise FileExistsError(f"Inspect the previous build before continuing: {backup}")
    with tempfile.TemporaryDirectory(dir=root, prefix=".proof-") as temp:
        stage = Path(temp)
        candidate = stage / output.relative_to(root)
        candidate.mkdir(parents=True)
        render(candidate)
        names = validate(root, stage, candidate)
        had_previous = output.exists()
        if had_previous:
            if files(output) == names and all(
                (candidate / name).read_bytes() == (output / name).read_bytes() for name in names
            ):
                return False
            output.rename(backup)
        try:
            candidate.rename(output)
        except BaseException:
            if had_previous and not output.exists():
                backup.rename(output)
            raise
        if had_previous:
            shutil.rmtree(backup)
        return True
