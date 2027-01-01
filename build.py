"""Vercel runs this once each time it puts a new version online.

It builds the web page, and downloads the two AI models so that they are part of the
app. Otherwise each new server would download them before its first search.
"""
import shutil
import subprocess
from pathlib import Path

from huggingface_hub import snapshot_download

from model import MODEL, MODELS, RERANKER, folder_for

HERE = Path(__file__).parent
# Where fastembed gets each model, and the file with the model itself.
SOURCES = {
    MODEL: ("Qdrant/bge-small-en-v1.5-onnx-Q", "model_optimized.onnx"),
    RERANKER: ("Xenova/ms-marco-MiniLM-L-6-v2", "onnx/model.onnx"),
}


def download_models():
    for name, (repo, file) in SOURCES.items():
        snapshot_download(repo, local_dir=folder_for(name), allow_patterns=[file, "*.json", "*.txt"])
        shutil.rmtree(folder_for(name) / ".cache", ignore_errors=True)
    size = sum(file.stat().st_size for file in MODELS.rglob("*") if file.is_file())
    print(f"AI models: {size / 1e6:.0f} MB")


def build_page():
    npm = shutil.which("npm")
    for command in (["ci"], ["run", "build"]):
        subprocess.run([npm, *command], cwd=HERE / "web", check=True)


if __name__ == "__main__":
    download_models()
    build_page()
