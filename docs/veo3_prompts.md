# Veo 3 Prompts For Overlay Cat Assets

Use these prompts to generate replacement videos that are easy to convert into a clean transparent overlay. Prefer true transparent/alpha output when the video tool supports it. If it only exports normal MP4, use the pure white studio background prompt and process it with `tools/remove_background.py --mode white`.

## Main Prompt: Clean Overlay Asset

```text
An orange tabby cat animation for a desktop overlay, full body visible, centered in frame, playful but calm movement, smooth natural motion, extra HD quality, 4K-ready detail, sharp high-resolution fur texture, crisp anti-aliased edges, high bitrate look, no compression artifacts, 8 seconds, 24 fps, no camera movement, no zoom, no cuts, no text, no logo, no watermark, no furniture, no props, no floor, no shadows, no reflections, isolated subject, transparent background with alpha channel.
```

## MP4 Fallback Prompt: Pure White Key Background

```text
An orange tabby cat animation for a desktop overlay, full body visible, centered in frame, playful but calm movement, smooth natural motion, extra HD quality, 4K-ready detail, sharp high-resolution fur texture, crisp anti-aliased edges, high bitrate look, no compression artifacts, 8 seconds, 24 fps, fixed camera, no zoom, no cuts, no text, no logo, no watermark, no furniture, no props, no floor line, no contact shadow, no reflection, isolated subject on a perfectly uniform pure white background (#ffffff), high contrast edge separation, no background texture, no vignette.
```

## Walking Cat Variant

```text
Full body orange tabby cat walking slowly from left to right, natural gait, tail visible, centered vertically, entire cat remains inside frame, smooth loopable motion, extra HD quality, 4K-ready detail, sharp high-resolution fur texture, crisp anti-aliased edges, high bitrate look, no compression artifacts, 8 seconds, 24 fps, fixed camera, no text, no logo, no watermark, no props, no ground shadow, isolated subject on a perfectly uniform pure white background (#ffffff), clean sharp fur edges.
```

## Sitting And Stretching Variant

```text
Full body orange tabby cat sitting, blinking, then gently stretching one paw, cute desktop companion animation, smooth loopable motion, extra HD quality, 4K-ready detail, sharp high-resolution fur texture, crisp anti-aliased edges, high bitrate look, no compression artifacts, 8 seconds, 24 fps, fixed camera, no text, no logo, no watermark, no props, no floor, no shadow, isolated subject on a perfectly uniform pure white background (#ffffff), clean edge separation for background removal.
```

## Sleeping Cat Variant

```text
Full body orange tabby cat curled up and sleeping, subtle breathing animation, calm desktop overlay companion, smooth loopable motion, extra HD quality, 4K-ready detail, sharp high-resolution fur texture, crisp anti-aliased edges, high bitrate look, no compression artifacts, 8 seconds, 24 fps, fixed camera, no text, no logo, no watermark, no blanket, no furniture, no floor, no shadow, isolated subject on a perfectly uniform pure white background (#ffffff), clean edge separation.
```

## Negative Prompt

```text
Do not include text, subtitles, logos, watermark, Veo watermark, borders, black bars, furniture, floor, wall, gradient background, gray background, patterned background, shadows, reflections, props, humans, other animals, cropped body parts, camera movement, zoom, motion blur, scene cuts, low resolution, pixelated fur, soft edges, noisy edges, compression artifacts, transparent-looking checkerboard background.
```

## Recommended Settings

```text
Duration: 8 seconds
Frame rate: 24 fps
Aspect ratio: 16:9
Quality target: extra HD, 4K-ready, high bitrate, crisp fur detail, clean anti-aliased silhouette
Subject scale: full body visible with 20-30% empty margin around the cat
Background: transparent alpha if available, otherwise perfectly uniform pure white (#ffffff)
Camera: locked off, no pan, no zoom
Output: MP4 is acceptable for this app when using the white-background preprocessing mode
```
