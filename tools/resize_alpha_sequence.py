from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import time

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Resize an existing transparent frame sequence.")
    parser.add_argument("--source", required=True, help="Input manifest path")
    parser.add_argument("--output", required=True, help="Output frame sequence directory")
    parser.add_argument("--target-width", type=int, required=True, help="Output width in pixels")
    parser.add_argument("--force", action="store_true", help="Replace existing output directory")
    args = parser.parse_args()

    source = resolve_path(args.source)
    output = resolve_path(args.output)
    if not source.exists():
        print(f"Source manifest not found: {source}", file=sys.stderr)
        return 2

    if output.exists():
        if not args.force:
            print(f"Output exists, pass --force to replace: {output}", file=sys.stderr)
            return 2
        if output == PROJECT_ROOT or output.parent == output:
            print(f"Refusing to remove unsafe output path: {output}", file=sys.stderr)
            return 2
        shutil.rmtree(output)

    with source.open("r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    frames = [source.parent / item for item in manifest.get("frames", [])]
    frames = [path for path in frames if path.exists()]
    if not frames:
        print(f"No frames found in manifest: {source}", file=sys.stderr)
        return 2

    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    started = time.perf_counter()
    target_width = max(1, int(args.target_width))

    for index, frame_path in enumerate(frames):
        with Image.open(frame_path) as image:
            rgba = image.convert("RGBA")
            ratio = target_width / max(1, rgba.width)
            target_height = max(1, int(round(rgba.height * ratio)))
            resized = rgba.resize((target_width, target_height), Image.Resampling.LANCZOS)

        frame_name = f"frame_{index:05d}.png"
        resized.save(frames_dir / frame_name, optimize=True)
        written.append(f"frames/{frame_name}")
        if (index + 1) % 20 == 0:
            print(f"resized {index + 1}/{len(frames)}", flush=True)

    with Image.open(frames_dir / Path(written[0]).name) as first:
        width, height = first.size

    resized_manifest = dict(manifest)
    resized_manifest.update(
        {
            "version": 1,
            "source_manifest": str(source.relative_to(PROJECT_ROOT)) if source.is_relative_to(PROJECT_ROOT) else str(source),
            "created_by": "tools/resize_alpha_sequence.py",
            "frame_count": len(written),
            "width": width,
            "height": height,
            "alpha": True,
            "target_width": target_width,
            "frames": written,
        }
    )
    with (output / "manifest.json").open("w", encoding="utf-8") as fh:
        json.dump(resized_manifest, fh, indent=2)
        fh.write("\n")

    elapsed = time.perf_counter() - started
    print(f"wrote {len(written)} frames to {output} in {elapsed:.1f}s")
    return 0


def resolve_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


if __name__ == "__main__":
    raise SystemExit(main())
