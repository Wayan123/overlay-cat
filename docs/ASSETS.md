# Assets

Raw videos and large generated frame sequences are intentionally not committed. This keeps the public Git history small and avoids publishing personal or licensed media by accident.

## What Goes in Git

- Small sample processed assets required for a fresh clone to run.
- Asset manifests and frames only when they are intentionally lightweight and redistribution-safe.
- Documentation and preprocessing tools.

## What Stays Local

- `assets/videos/*`
- `assets/local/*`
- Full-quality generated directories under `assets/processed/*`
- Root-level video/image scratch files

## Generate Transparent Frames

Place a local video in `assets/videos/cat.mp4`, then run:

```bash
python tools/remove_background.py \
  --source assets/videos/cat.mp4 \
  --output assets/processed/cat_alpha \
  --max-width 420 \
  --mode white \
  --force
```

Generate a higher-quality sequence:

```bash
python tools/remove_background.py \
  --source assets/videos/cat.mp4 \
  --output assets/processed/cat_2k_alpha \
  --target-width 2048 \
  --mode white \
  --sharpen 0.25 \
  --force
```

Resize an existing sequence:

```bash
python tools/resize_alpha_sequence.py \
  --source assets/processed/cat_2k_alpha/manifest.json \
  --output assets/processed/cat_1080_alpha \
  --target-width 1080 \
  --force
```

Then update `config/config.json`:

```json
"media": {
  "quality": "1080",
  "sources_by_quality": {
    "720": ["assets/processed/cat_alpha/manifest.json"],
    "1080": ["assets/processed/cat_1080_alpha/manifest.json"],
    "2k": ["assets/processed/cat_2k_alpha/manifest.json"]
  }
}
```

## Publishing Large Assets

For public asset packs, prefer one of these:

- GitHub Release assets: best for occasional downloadable packs.
- Git LFS: acceptable when contributors need versioned large binary files.

Avoid committing hundreds of megabytes of PNG frames directly to normal Git history.
