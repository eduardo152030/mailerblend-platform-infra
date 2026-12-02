"""Append a deterministic application layer to a verified public linux/amd64 OCI base."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import tarfile


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def blob(root, descriptor):
    expected = descriptor["digest"]
    assert re.fullmatch(r"sha256:[a-f0-9]{64}", expected)
    data = (root / "blobs/sha256" / expected.split(":")[1]).read_bytes()
    assert digest(data) == expected and len(data) == descriptor["size"]
    return data


def write_blob(root, data, media_type):
    checksum = digest(data)
    path = root / "blobs/sha256" / checksum.split(":")[1]
    if not path.exists():
        path.write_bytes(data)
    return {"mediaType": media_type, "digest": checksum, "size": len(data)}


def layer(files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for path in sorted(files.rglob("*")):
            if path.is_symlink() or "__pycache__" in path.parts:
                continue
            mode = path.stat().st_mode
            assert stat.S_ISDIR(mode) or stat.S_ISREG(mode)
            entry = archive.gettarinfo(str(path), str(path.relative_to(files)))
            entry.uid = entry.gid = entry.mtime = 0
            entry.uname = entry.gname = "root"
            if stat.S_ISDIR(mode):
                archive.addfile(entry)
            else:
                with path.open("rb") as source:
                    archive.addfile(entry, source)
    return stream.getvalue()


def assemble(base, files, output, revision, kind):
    manifest_descriptor, = json.loads((base / "index.json").read_text())["manifests"]
    manifest = json.loads(blob(base, manifest_descriptor))
    config = json.loads(blob(base, manifest["config"]))
    assert config["architecture"] == "amd64" and config["os"] == "linux"
    (output / "blobs/sha256").mkdir(parents=True, exist_ok=False)
    for desc in manifest["layers"]:
        data = blob(base, desc)
        assert write_blob(output, data, desc["mediaType"])["digest"] == desc["digest"]
    raw = layer(files)
    media = "application/vnd.oci.image"
    manifest["layers"].append(write_blob(output, gzip.compress(raw, mtime=0), media + ".layer.v1.tar+gzip"))
    config["rootfs"]["diff_ids"].append(digest(raw))
    config.setdefault("history", []).append({"created_by": "Sistenovo CT637 versioned app layer"})
    runtime = config.setdefault("config", {})
    labels = runtime.setdefault("Labels", {}) or {}
    runtime["Labels"] = labels
    labels["org.opencontainers.image.revision"] = revision
    labels["org.opencontainers.image.base.digest"] = manifest_descriptor["digest"]
    if kind == "api":
        runtime["WorkingDir"] = "/app"
        runtime.setdefault("Env", []).extend(["PYTHONDONTWRITEBYTECODE=1", "PYTHONUNBUFFERED=1", "PYTHONPATH=/app/deps"])
        runtime["ExposedPorts"] = {"8080/tcp": {}}
        runtime["Cmd"] = ["python", "-m", "uvicorn", "app.main:app", "--host=0.0.0.0", "--port=8080"]
    manifest["config"] = write_blob(output, encode(config), media + ".config.v1+json")
    current = write_blob(output, encode(manifest), media + ".manifest.v1+json")
    current["annotations"] = {"org.opencontainers.image.ref.name": "candidate"}
    (output / "index.json").write_bytes(encode({"schemaVersion": 2, "manifests": [current]}))
    (output / "oci-layout").write_bytes(encode({"imageLayoutVersion": "1.0.0"}))
    print(f"{kind}: {current['digest']} {manifest['config']['digest']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("api", "ui"))
    parser.add_argument("base", type=Path)
    parser.add_argument("files", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()
    assert re.fullmatch(r"[a-f0-9]{40}", args.revision)
    assemble(args.base, args.files, args.output, args.revision, args.kind)
