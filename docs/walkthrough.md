# Short recorded walkthrough

[Watch the synthetic showcase recording](videos/showcase-walkthrough.webm)
([desktop screenshot](screenshots/showcase-desktop.png),
[mobile screenshot](screenshots/showcase-mobile.png)). The recording is a
roughly 15-second browser capture of a prerecorded, synthetic static page.
It has no narration or live model call. The page labels each example as
recorded; the static showcase is deployed on GitHub Pages, while the footage
does not demonstrate the localhost-only interactive API.

The capture moves through the harmful update, a harmless correction, an
inconclusive answer key, the memory lifecycle, measured limits, and the
localhost-only boundary. To reproduce from `frontend/`:

```powershell
npm ci
npm run build:showcase
npm run record:walkthrough
```

The Playwright test writes `docs/videos/showcase-walkthrough.webm`. It uses
synthetic fixture text only. For a fuller live localhost workflow, use the
[review UI guide](review-ui.md) and the [setup guide](setup-demo.md), then
inspect a saved proposal, an applicable check, approval or blocking, and
rollback. Do not describe the video as live inference.
