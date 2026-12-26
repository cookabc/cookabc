import tempfile
from pathlib import Path

from render import OUT, THEMES, kachi


def verify():
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        for theme in THEMES:
            for mobile in (True, False):
                kachi(folder, theme, mobile)
        files = sorted(folder.iterdir())
        if len(files) != len(THEMES) * 2:
            raise ValueError("Missing artwork variants")
        for file in files:
            if file.read_bytes() != (OUT / file.name).read_bytes():
                raise ValueError(f"Published artwork differs from render input: {file.name}")


if __name__ == "__main__":
    verify()
