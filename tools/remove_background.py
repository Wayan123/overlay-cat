from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import time

import cv2
import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Create transparent PNG frames for Overlay Cat.")
    parser.add_argument("--source", default="final_videomp_.mp4", help="Input video path")
    parser.add_argument("--output", default="assets/processed/final_videomp_alpha", help="Output frame directory")
    parser.add_argument("--max-width", type=int, default=420, help="Resize video before segmentation")
    parser.add_argument(
        "--target-width",
        type=int,
        default=0,
        help="Force output width. Use 2048 for 2K overlay assets; 0 keeps --max-width behavior.",
    )
    parser.add_argument("--fps", type=float, default=0.0, help="Override output FPS, 0 keeps source FPS")
    parser.add_argument(
        "--sharpen",
        type=float,
        default=0.0,
        help="Optional unsharp amount for RGB channels after background removal, e.g. 0.25.",
    )
    parser.add_argument(
        "--mode",
        choices=("cat", "white"),
        default="cat",
        help="Background removal strategy: cat for original scene, white for clean white/gray studio background",
    )
    parser.add_argument("--iterations", type=int, default=5, help="GrabCut iterations per frame")
    parser.add_argument(
        "--rect",
        default="0.234,0.229,0.516,0.632",
        help="Foreground rectangle as x,y,w,h ratios after resize",
    )
    parser.add_argument("--force", action="store_true", help="Replace existing output directory")
    args = parser.parse_args()

    source = resolve_path(args.source)
    output = resolve_path(args.output)
    if not source.exists():
        print(f"Source video not found: {source}", file=sys.stderr)
        return 2

    if output.exists():
        if not args.force:
            print(f"Output exists, pass --force to replace: {output}", file=sys.stderr)
            return 2
        if output == PROJECT_ROOT or output.parent == output:
            print(f"Refusing to remove unsafe output path: {output}", file=sys.stderr)
            return 2
        shutil.rmtree(output)

    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        print(f"Failed to open video: {source}", file=sys.stderr)
        return 2

    source_fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    fps = float(args.fps or source_fps)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    rect_rel = parse_rect(args.rect)
    written: list[str] = []
    started = time.perf_counter()

    try:
        index = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            frame = resize_bgr(frame, args.max_width, target_width=args.target_width)
            if args.mode == "white":
                rgba = remove_white_background(frame, iterations=max(1, args.iterations))
            else:
                rgba = remove_background(frame, rect_rel=rect_rel, iterations=max(1, args.iterations))
            rgba = sharpen_rgba(rgba, amount=args.sharpen)
            frame_name = f"frame_{index:05d}.png"
            Image.fromarray(rgba).save(frames_dir / frame_name, optimize=True)
            written.append(f"frames/{frame_name}")

            index += 1
            if index % 20 == 0:
                total = frame_count if frame_count > 0 else "?"
                print(f"processed {index}/{total}", flush=True)
    finally:
        cap.release()

    if not written:
        print("No frames were written", file=sys.stderr)
        return 2

    first = Image.open(frames_dir / Path(written[0]).name)
    manifest = {
        "version": 1,
        "source": str(source.relative_to(PROJECT_ROOT)) if source.is_relative_to(PROJECT_ROOT) else str(source),
        "created_by": "tools/remove_background.py",
        "mode": args.mode,
        "fps": fps,
        "frame_count": len(written),
        "width": first.width,
        "height": first.height,
        "alpha": True,
        "target_width": int(args.target_width or 0),
        "sharpen": float(args.sharpen),
        "frames": written,
    }
    with (output / "manifest.json").open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")

    elapsed = time.perf_counter() - started
    print(f"wrote {len(written)} frames to {output} in {elapsed:.1f}s")
    return 0


def resolve_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def parse_rect(value: str) -> tuple[float, float, float, float]:
    parts = [float(part.strip()) for part in value.split(",")]
    if len(parts) != 4:
        raise ValueError("--rect must be x,y,w,h")
    x, y, w, h = parts
    if min(parts) < 0 or x + w > 1.0 or y + h > 1.0:
        raise ValueError("--rect values must be ratios inside 0..1")
    return x, y, w, h


def resize_bgr(frame: np.ndarray, max_width: int, target_width: int = 0) -> np.ndarray:
    height, width = frame.shape[:2]
    if target_width > 0:
        output_width = max(1, int(target_width))
        ratio = output_width / width
        size = (output_width, max(1, int(round(height * ratio))))
        interpolation = cv2.INTER_LANCZOS4 if output_width > width else cv2.INTER_AREA
        return cv2.resize(frame, size, interpolation=interpolation)

    if width <= max_width:
        return frame
    ratio = max_width / width
    size = (max_width, max(1, int(height * ratio)))
    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA)


def sharpen_rgba(rgba: np.ndarray, amount: float) -> np.ndarray:
    amount = max(0.0, min(2.0, float(amount)))
    if amount <= 0:
        return rgba

    output = rgba.copy()
    rgb = output[:, :, :3]
    blurred = cv2.GaussianBlur(rgb, (0, 0), sigmaX=1.0)
    output[:, :, :3] = cv2.addWeighted(rgb, 1.0 + amount, blurred, -amount, 0)
    return output


def remove_background(
    frame_bgr: np.ndarray,
    rect_rel: tuple[float, float, float, float],
    iterations: int,
) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    x_rel, y_rel, w_rel, h_rel = rect_rel
    rect = _ratio_rect(width, height, x_rel, y_rel, w_rel, h_rel, padding=0.04)
    rect_mask = np.zeros((height, width), np.uint8)
    rx, ry, rw, rh = rect
    rect_mask[ry : ry + rh, rx : rx + rw] = 255

    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    orange_seed = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([28, 255, 255]))
    orange_seed = cv2.bitwise_and(orange_seed, rect_mask)
    orange_seed = _keep_seed_components(orange_seed, min_area=16)
    orange_seed = cv2.morphologyEx(
        orange_seed,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
        iterations=2,
    )
    orange_seed = cv2.dilate(
        orange_seed,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
        iterations=1,
    )

    near_orange = cv2.dilate(
        orange_seed,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)),
        iterations=1,
    )
    white_seed = cv2.inRange(hsv, np.array([0, 0, 135]), np.array([179, 90, 255]))
    white_seed = cv2.bitwise_and(white_seed, near_orange)
    probable_foreground = cv2.dilate(
        cv2.bitwise_or(orange_seed, white_seed),
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)),
        iterations=2,
    )

    mask = np.full((height, width), cv2.GC_BGD, dtype=np.uint8)
    mask[rect_mask > 0] = cv2.GC_PR_BGD
    mask[probable_foreground > 0] = cv2.GC_PR_FGD
    mask[orange_seed > 0] = cv2.GC_FGD
    mask[white_seed > 0] = cv2.GC_PR_FGD

    near_tight = cv2.dilate(
        orange_seed,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)),
        iterations=1,
    )
    beige_wall = (hsv[:, :, 1] < 70) & (hsv[:, :, 2] > 150) & (near_tight == 0) & (white_seed == 0)
    mask[beige_wall] = cv2.GC_BGD

    background_model = np.zeros((1, 65), np.float64)
    foreground_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(
        frame_bgr,
        mask,
        None,
        background_model,
        foreground_model,
        iterations,
        cv2.GC_INIT_WITH_MASK,
    )

    alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype("uint8")
    yy = np.indices((height, width))[0]

    orange_keep = cv2.inRange(hsv, np.array([0, 45, 50]), np.array([30, 255, 255]))
    white_keep = cv2.inRange(hsv, np.array([0, 0, 145]), np.array([179, 90, 255]))
    fur_or_paw = cv2.bitwise_or(orange_keep, white_keep)

    table_shadow = (
        (hsv[:, :, 2] < 155)
        & (hsv[:, :, 1] < 100)
        & (yy > int(height * 0.66))
        & (fur_or_paw == 0)
    )
    alpha[table_shadow] = 0

    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    alpha = cv2.morphologyEx(
        alpha,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
        iterations=2,
    )
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)

    rgba = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGBA)
    rgba[:, :, 3] = alpha
    return rgba


def remove_white_background(frame_bgr: np.ndarray, iterations: int) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    del iterations

    work = frame_bgr.copy()
    flood_mask = np.zeros((height + 2, width + 2), np.uint8)
    flags = 8 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE
    step = max(1, min(height, width) // 12)
    seeds: list[tuple[int, int]] = []

    for x in range(0, width, step):
        seeds.append((x, 0))
        seeds.append((x, height - 1))
    for y in range(0, height, step):
        seeds.append((0, y))
        seeds.append((width - 1, y))

    for seed in seeds:
        x, y = seed
        if flood_mask[y + 1, x + 1]:
            continue
        cv2.floodFill(
            work,
            flood_mask,
            seed,
            (0, 0, 0),
            loDiff=(28, 28, 28),
            upDiff=(28, 28, 28),
            flags=flags,
        )

    background = flood_mask[1:-1, 1:-1]
    alpha = (background == 0).astype("uint8") * 255
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    alpha = _keep_largest_non_border_subject(alpha)
    alpha = cv2.morphologyEx(
        alpha,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)),
        iterations=1,
    )
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)

    rgba = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGBA)
    rgba[:, :, 3] = alpha
    return rgba


def _ratio_rect(
    width: int,
    height: int,
    x_rel: float,
    y_rel: float,
    w_rel: float,
    h_rel: float,
    padding: float,
) -> tuple[int, int, int, int]:
    x = int(width * max(0.0, x_rel - padding))
    y = int(height * max(0.0, y_rel - padding))
    x2 = int(width * min(1.0, x_rel + w_rel + padding))
    y2 = int(height * min(1.0, y_rel + h_rel + padding))
    return x, y, max(2, x2 - x), max(2, y2 - y)


def _keep_seed_components(mask: np.ndarray, min_area: int) -> np.ndarray:
    count, labels, stats, _centroids = cv2.connectedComponentsWithStats(mask, 8)
    output = np.zeros_like(mask)
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] >= min_area:
            output[labels == index] = 255
    return output


def _keep_largest_non_border_subject(mask: np.ndarray) -> np.ndarray:
    height, width = mask.shape[:2]
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    candidates: list[tuple[int, int, int, int, int, int]] = []

    for index in range(1, count):
        x, y, component_width, component_height, area = stats[index]
        if area < 80:
            continue
        touches_border = x <= 2 or y <= 2 or x + component_width >= width - 2 or y + component_height >= height - 2
        if touches_border:
            continue
        center_x, center_y = centroids[index]
        if center_x > width * 0.86 and center_y > height * 0.70:
            continue
        candidates.append((area, index, x, y, component_width, component_height))

    output = np.zeros_like(mask)
    if not candidates:
        return mask

    candidates.sort(reverse=True)
    _area, main_index, main_x, main_y, main_width, main_height = candidates[0]
    for _area, index, x, y, component_width, component_height in candidates[:8]:
        close_to_main = not (
            x > main_x + main_width + 40
            or x + component_width < main_x - 40
            or y > main_y + main_height + 40
            or y + component_height < main_y - 40
        )
        if index == main_index or close_to_main:
            output[labels == index] = 255
    return output


if __name__ == "__main__":
    raise SystemExit(main())
