# This file is part of mcav, a media playback library for Java
# Copyright (C) Brandon Li <https://brandonli.me/>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Offline baselines: JSON array manifest of RGB24 sources; --plan runs no subprocesses.

Usage: python mcv3_baselines.py manifest.json --ffmpeg /path/to/ffmpeg --output cache [--plan]
Paths in the manifest are relative to its directory. Rates include container overhead and
are OFFLINE proxies only, never Minecraft client wire rates.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

FORMAT = {"width": 1920, "height": 1080, "fps": 30, "frames": 120}
KINDS = {"camera", "film", "animation", "game", "screen"}
FIELDS = {"id", "kind", "path", "sha256", "source", "license", *FORMAT}
THREADS = 12
RGB_CHANNELS = 3
HASH_BLOCK_BYTES = 1024 * 1024
BASELINES = (
    ("libx264", ("-preset", "veryslow"), (18, 24, 30, 36)),
    ("libvpx-vp9", ("-deadline", "good", "-cpu-used", "2", "-b:v", "0"), (20, 32, 44, 56)),
    ("libsvtav1", ("-preset", "6", "-svtav1-params", "lp=12"), (20, 32, 44, 56)),
)
ARTIFACT = "encoded.mkv"
VMAF_LOG = "vmaf.json"
VMAF_PENDING = "vmaf.pending.json"
RECORD = "result.json"
RATE_LABEL = "OFFLINE proxy container bits/second; not client wire rate"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(HASH_BLOCK_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def unique_object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key}!")
        result[key] = value
    return result


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def load_manifest(path: Path) -> list[dict]:
    entries = read_json(path)
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest must be a nonempty JSON array!")
    identifiers = set()
    for entry in entries:
        validate_entry(entry, path.parent)
        if entry["id"] in identifiers:
            raise ValueError("Manifest IDs must be unique!")
        identifiers.add(entry["id"])
    return entries


def validate_entry(entry, directory: Path) -> None:
    if not isinstance(entry, dict) or set(entry) != FIELDS:
        raise ValueError("Manifest entry must contain exactly the required fields!")
    for field in FIELDS - FORMAT.keys():
        if not isinstance(entry[field], str) or not entry[field].strip():
            raise ValueError(f"Manifest field {field} must be a nonempty string!")
    for field, expected in FORMAT.items():
        if type(entry[field]) is not int or entry[field] != expected:
            raise ValueError(f"Manifest field {field} must equal integer {expected}!")
    if entry["kind"] not in KINDS or re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is None:
        raise ValueError("Invalid kind or lowercase SHA256 digest!")
    source = (directory / entry["path"]).resolve(strict=True)
    expected_bytes = entry["width"] * entry["height"] * RGB_CHANNELS * entry["frames"]
    if not source.is_file() or source.stat().st_size != expected_bytes:
        raise ValueError("RGB24 source length does not match the manifest!")
    if sha256_file(source) != entry["sha256"]:
        raise ValueError("RGB24 source SHA256 does not match the manifest!")
    entry["path"] = str(source)


def commands(ffmpeg: str, entry: dict, codec: str, options: tuple, quality: int) -> dict:
    prefix = [ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y", "-filter_threads", str(THREADS)]
    raw = ["-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f'{entry["width"]}x{entry["height"]}',
           "-framerate", str(entry["fps"]), "-threads", str(THREADS), "-i", entry["path"]]
    encode = prefix + raw + ["-map", "0:v:0", "-an", "-frames:v", str(entry["frames"]),
                            "-fps_mode", "passthrough", "-c:v", codec, *options, "-crf", str(quality),
                            "-pix_fmt", "yuv420p", "-threads", str(THREADS), "-f", "matroska", ARTIFACT]
    decode = prefix + ["-threads", str(THREADS), "-i", ARTIFACT, "-map", "0:v:0", "-an",
                       "-fps_mode", "passthrough", "-c:v", "rawvideo", "-threads", str(THREADS),
                       "-f", "framehash", "-"]
    normalize = f'format=yuv420p,settb=1/{entry["fps"]},setpts=N'
    graph = (f"[0:v:0]{normalize}[distorted];[1:v:0]{normalize}[reference];"
             f"[distorted][reference]libvmaf=n_threads={THREADS}:log_fmt=json:log_path={VMAF_PENDING}:"
             "shortest=1:repeatlast=0:eof_action=endall[score]")
    score = prefix + ["-threads", str(THREADS), "-i", ARTIFACT] + raw + [
        "-filter_complex_threads", str(THREADS), "-filter_complex", graph, "-map", "[score]",
        "-an", "-fps_mode", "passthrough", "-threads", str(THREADS), "-f", "null", "-",
    ]
    return {"encode": encode, "decode": decode, "vmaf": score}


def run(command: list[str], directory: Path | None = None) -> str:
    return subprocess.run(command, cwd=directory, check=True, capture_output=True, text=True).stdout


def validate_decoded(text: str, entry: dict) -> None:
    headers = {}
    rows = []
    for line in text.splitlines():
        if line.startswith("#") and ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip()] = value.strip()
        elif line.strip() and not line.startswith("#"):
            rows.append([value.strip() for value in line.split(",")])
    dimensions = f'{entry["width"]}x{entry["height"]}'
    if headers.get("#dimensions 0") != dimensions or Fraction(headers.get("#tb 0", "0")) != Fraction(1, entry["fps"]):
        raise ValueError("Decoded dimensions or frame rate mismatch!")
    if len(rows) != entry["frames"]:
        raise ValueError("Decoded frame count mismatch!")
    for number, row in enumerate(rows):
        if len(row) != 6 or [int(value) for value in row[:4]] != [0, number, number, 1]:
            raise ValueError("Decoded frame timestamps mismatch!")


def vmaf_score(path: Path, frames: int) -> float:
    result = read_json(path)
    measurements = result["frames"]
    if not isinstance(measurements, list) or len(measurements) != frames:
        raise ValueError("VMAF frame count mismatch!")
    for number, frame in enumerate(measurements):
        if type(frame["frameNum"]) is not int or frame["frameNum"] != number:
            raise ValueError("VMAF frame sequence mismatch!")
        validate_score(frame["metrics"]["vmaf"])
    mean = result["pooled_metrics"]["vmaf"]["mean"]
    validate_score(mean)
    calculated = sum(frame["metrics"]["vmaf"] for frame in measurements) / frames
    if not math.isclose(mean, calculated, abs_tol=0.0001):
        raise ValueError("VMAF mean does not match frame scores!")
    return mean


def validate_score(value) -> None:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("VMAF score must be finite and between zero and one hundred!")


def atomic_json(path: Path, value) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def completed_record(identity: dict, directory: Path) -> dict:
    artifact = directory / ARTIFACT
    if not artifact.is_file() or artifact.stat().st_size <= 0:
        raise ValueError("Encoded artifact must be a nonempty file!")
    entry = identity["source"]
    duration = entry["frames"] / entry["fps"]
    return {"complete": True, "identity": identity, "artifact_sha256": sha256_file(artifact),
            "container_bytes": artifact.stat().st_size, "duration_seconds": duration,
            "offline_proxy_bits_per_second": artifact.stat().st_size * 8 / duration, "rate_label": RATE_LABEL,
            "vmaf": vmaf_score(directory / VMAF_LOG, entry["frames"]), "vmaf_sha256": sha256_file(directory / VMAF_LOG)}


def measure(identity: dict, output: Path) -> dict:
    serialized = json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    key = hashlib.sha256(serialized).hexdigest()
    directory = output / key
    record_path = directory / RECORD
    try:
        cached = read_json(record_path)
        if cached == completed_record(identity, directory):
            return {"cache_key": key, "cache_hit": True, **cached}
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        pass
    directory.mkdir(parents=True, exist_ok=True)
    record_path.unlink(missing_ok=True)
    (directory / VMAF_LOG).unlink(missing_ok=True)
    (directory / VMAF_PENDING).unlink(missing_ok=True)
    pipeline = identity["commands"]
    run(pipeline["encode"], directory)
    validate_decoded(run(pipeline["decode"], directory), identity["source"])
    run(pipeline["vmaf"], directory)
    vmaf_score(directory / VMAF_PENDING, identity["source"]["frames"])
    atomic_json(directory / VMAF_LOG, read_json(directory / VMAF_PENDING))
    (directory / VMAF_PENDING).unlink()
    record = completed_record(identity, directory)
    atomic_json(record_path, record)
    return {"cache_key": key, "cache_hit": False, **record}


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--ffmpeg", required=True, help="Explicit FFmpeg executable with libvmaf and all three encoders")
    parser.add_argument("--output", type=Path, required=True, help="Cache directory")
    parser.add_argument("--plan", action="store_true", help="Validate sources and print commands without running FFmpeg")
    options = parser.parse_args(arguments)
    try:
        entries = load_manifest(options.manifest.resolve(strict=True))
        ffmpeg = str(Path(shutil.which(options.ffmpeg) or options.ffmpeg).expanduser().resolve())
        jobs = [{"source": entry, "codec": codec, "crf": quality,
                 "commands": commands(ffmpeg, entry, codec, settings, quality)}
                for entry in entries for codec, settings, qualities in BASELINES for quality in qualities]
        if options.plan:
            print(json.dumps({"rate_label": RATE_LABEL, "output": str(options.output.resolve()), "jobs": jobs}, indent=2))
            return 0
        version = run([ffmpeg, "-version"])
        if not version.startswith("ffmpeg version "):
            raise ValueError("FFmpeg did not return a valid version string!")
        results = []
        for job in jobs:
            results.append(measure({"schema": 1, "ffmpeg_version": version, **job}, options.output.resolve()))
        print(json.dumps({"rate_label": RATE_LABEL, "results": results}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError, subprocess.SubprocessError) as exception:
        print(f"Baseline measurement failed: {exception}!", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
