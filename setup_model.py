"""Optional, explicit download for local background removal."""
import shutil
import tempfile
import urllib.request
from pathlib import Path
from studio import BASE, sha

MODEL = BASE / "models/u2netp.onnx"
DIGEST = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"


def install():
    MODEL.parent.mkdir(exist_ok=True)
    if MODEL.exists():
        if sha(MODEL) != DIGEST:
            raise ValueError(f"SHA-256 mismatch. Move {MODEL} aside before retrying.")
        return
    with tempfile.TemporaryDirectory(dir=MODEL.parent) as folder:
        tmp = Path(folder) / MODEL.name
        with urllib.request.urlopen(URL, timeout=90) as response, tmp.open("xb") as out:
            shutil.copyfileobj(response, out)
        if sha(tmp) != DIGEST:
            raise ValueError("Download failed SHA-256 verification")
        MODEL.hardlink_to(tmp)


if __name__ == "__main__":
    install()
    print("Verified", MODEL)
