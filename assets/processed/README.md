# Processed Assets

This directory stores transparent frame sequences generated from local videos.

The repository only includes `sample_cat_alpha`, a small processed sample used by the default config. Full-quality generated assets can be hundreds of megabytes, so keep them local or publish them separately through GitHub Releases or Git LFS.

Expected generated layout:

```text
assets/processed/<asset_name>_alpha/
├── manifest.json
└── frames/
    ├── frame_00000.png
    └── ...
```
