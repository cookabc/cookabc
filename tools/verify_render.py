import tempfile
from pathlib import Path

from render import OUT, render_vectors


def verify():
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        render_vectors(folder)
        generated = {file.name for file in folder.iterdir()}
        published = {file.name for file in OUT.glob("*.svg")}
        missing = generated ^ published
        if not generated or missing:
            raise ValueError("Unexpected artwork set: " + ", ".join(sorted(missing)))
        for name in sorted(generated):
            if (folder / name).read_bytes() != (OUT / name).read_bytes():
                raise ValueError(f"Published artwork differs from render input: {name}")
        return len(generated)


if __name__ == "__main__":
    print(f"Verified {verify()} vector files")
