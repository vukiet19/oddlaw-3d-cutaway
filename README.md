# OddLaw 3D Cutaway Playbook

A local, YAML-driven engine for animated 3D cutaways and mechanism explainers. Define the scene once, choose **Three.js + Remotion** or **Blender EEVEE + Freestyle** per shot, and export a narrated MP4, thumbnail, and review package from a single recipe.

**Current version · [v1.2.0](CHANGELOG.md)** · [Windows setup](docs/INSTALL.md) · [YAML authoring in Vietnamese](docs/YAML_AUTHORING_VI.md) · [Render gallery](showcase/README.md)

[![Nine frames from the butterfly valve demo, showing the disc close, turn, and let water pass on either side](showcase/v1.2/butterfly-valve/qa_contact.jpg)](showcase/README.md)

The butterfly valve demo switches from Three.js to Blender during the quarter turn and back to Three.js for the flow. The camera and moving parts share the same scene data across the three shots. [Download the demo MP4](showcase/v1.2/butterfly-valve/final.mp4) · [Episode YAML](examples/butterfly_valve/episode-v1.2.yaml)

## What the engine does

- **Build a reusable scene.** Define a hierarchy of parts, static GLB meshes, cut planes, materials, and camera moves. A shared compiler resolves geometry and poses for both renderers.
- **Explain the mechanism.** Move a capped section through a primitive, route tracers along a curved path, anchor callouts to 3D parts, and reveal components when they matter.
- **Style episodes in YAML.** Inherit presets and set typography, colors, safe zones, and watermarks through a theme.
- **Synchronize narration and graphics.** Use a supplied WAV or local Kokoro speech. Auto-timed shots follow the length of the narration and relative sound cues follow the edit. Local Faster-Whisper can time word highlights.
- **Review and revise exports.** Review sampled frames from the encoded video. Reuse cached 3D shots when changing compatible overlays or the cover. Each render goes into a separate run folder.

## Render your first cutaway

Install Windows dependencies and run the commands below in PowerShell from the checkout. The included recipe comes with narration and word timings. [Installation and dependencies](docs/INSTALL.md)

```powershell
.\setup.ps1
.\oddlaw.cmd doctor
.\oddlaw.cmd validate examples/butterfly_valve/episode-recorded.yaml
.\oddlaw.cmd render examples/butterfly_valve/episode-recorded.yaml --out build --cache build/cache
```

For the v1.2 demo with generated narration, a moving callout, and particle streams, install the speech models once and change recipes.

```powershell
py -3.12 scripts/fetch_models.py
.\oddlaw.cmd render examples/butterfly_valve/episode-v1.2.yaml --out build --cache build/cache
```

The final line prints the output folder. Each run includes `final.mp4`, `thumbnail.jpg`, `qa_contact.jpg`, the episode YAML, and `manifest.json`. The manifest records timing, backend choices, tool versions, fingerprints of inputs, and output hashes. Automatic captions also produce `captions.json`.

## Repository layout

| Path | Contents |
|---|---|
| [`core/`](core) and [`renderer/`](renderer) | Recipe validation, timeline, compositing, shared scene compiler, and both backends |
| [`asset_lab/`](asset_lab/README.md) and [`library/`](library) | GLB preparation, geometry, presets, sound effects, and typography |
| [`examples/`](examples/README.md) | Episode recipes, sample assets, and technical sources |
| [`docs/`](docs/README.md) | Installation, authoring, architecture, and version guides |
| [`showcase/`](showcase/README.md) | Selected videos, thumbnails, manifests, and review images |
| [`quality/`](quality) and [`verification/`](verification/README.md) | Regression checks, visual comparisons, benchmarks, and acceptance reports |
| [`archive/`](archive/README.md) | Pre-v1 dishwasher experiment and earlier render runs |

The models and tracers illustrate mechanisms. For measured fluid dynamics or other physics, import a simulated or baked `clip` at the target resolution and frame rate. [Architecture](docs/ARCHITECTURE.md) · [Version history](CHANGELOG.md)
