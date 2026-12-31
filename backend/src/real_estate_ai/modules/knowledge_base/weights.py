"""Download verified, non-executable model data only during explicit demo setup."""

import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_ID = f"Xenova/multilingual-e5-small@{REVISION}/quantized"
BASE = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{REVISION}"
MODEL_DIR = Path(__file__).resolve().parents[4] / "model-weights" / REVISION
FILES = {
    "onnx/model_quantized.onnx": (
        118308185,
        "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    ),
    "tokenizer.json": (
        17082730,
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}


def verified(path: Path, size: int, digest: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


def prepare(*, download: bool = False) -> None:
    for name, (size, digest) in FILES.items():
        path = MODEL_DIR / Path(name).name
        if verified(path, size, digest):
            continue
        if not download:
            raise RuntimeError("Run real_estate_ai.demo to prepare the local embedding model")
        MODEL_DIR.mkdir(exist_ok=True, parents=True)
        print(f"Downloading {name} ({size} bytes) for local search", flush=True)
        with NamedTemporaryFile(dir=MODEL_DIR, delete=False) as tmp:
            partial = Path(tmp.name)
        try:
            with urlopen(f"{BASE}/{name}", timeout=90) as response, partial.open("wb") as file:
                while data := response.read(1024 * 1024):
                    if file.tell() + len(data) > size:
                        raise ValueError("Unexpected model file size")
                    file.write(data)
            if not verified(partial, size, digest):
                raise ValueError("Embedding model checksum mismatch")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)


if __name__ == "__main__":
    prepare(download=True)
