# OddLaw 3D Cutaway Playbook

A local, YAML-driven engine for animated 3D cutaways and mechanism explainers. In unified mode, **Three.js** compiles geometry, motion, and cameras, and **Blender EEVEE + Freestyle** renders every 3D frame. You can also choose a renderer per shot or insert a prerecorded clip. A single recipe exports a narrated MP4, thumbnail, and review package.

**Current version · [v1.3.0](CHANGELOG.md)** · [Windows setup](docs/INSTALL.md) · [Unified production](docs/UNIFIED_PRODUCTION.md) · [YAML authoring](docs/YAML_AUTHORING.md) · [Render gallery](showcase/README.md)

[![Intact and sectioned views of the same toilet and bathroom in two frames rendered with Blender EEVEE](verification/v1.3/toilet-reveal.jpg)](verification/v1.3/ACCEPTANCE.md)

The unified toilet example keeps one bathroom and lighting setup through the reveal. These frames come from a two-shot export using its public GLB assets. The v1.2 butterfly valve demo shows the original workflow with the renderer selected per shot. [Toilet recipe](examples/toilet-siphon/episode.yaml) · [Butterfly valve demo MP4](showcase/v1.2/butterfly-valve/final.mp4)

## What the engine does

- **Build a reusable scene.** Define a hierarchy of parts, static GLB meshes, cut planes, materials, and camera moves. A shared compiler resolves geometry and poses for both renderers.
- **Reveal the mechanism in context.** Keep the set, lighting, and camera consistent as you move from a wide view into a cutaway. Blend the visibility of aligned models, move a capped section through a primitive, or animate a lid opening.
- **Show how parts move.** Guide parts along curves, keep particle streams continuous across shots, and anchor callouts to 3D parts.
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

## Render a unified episode

The v1.3 examples use the same renderer from the establishing view through the cutaway. Install the local speech models for generated narration and automatic caption timing, then validate and render the toilet siphon recipe.

```powershell
py -3.12 scripts/fetch_models.py
.\oddlaw.cmd validate examples/toilet-siphon/episode.yaml
.\oddlaw.cmd render examples/toilet-siphon/episode.yaml --out build --cache build/cache
```

[Toilet siphon](examples/toilet-siphon/episode.yaml) · [Zipper slider](examples/zipper-slider/episode.yaml) · [Dishwasher spray arm](examples/dishwasher-spray-arm/episode.yaml) · [v1.2 butterfly valve recipe with generated narration](examples/butterfly_valve/episode-v1.2.yaml)

The final line prints the output folder. Each run includes `final.mp4`, `thumbnail.jpg`, `qa_contact.jpg`, the episode YAML, and `manifest.json`. The manifest records timing, backend choices, tool versions, fingerprints of inputs, and output hashes. Unified runs also identify the compiler, renderer, and color transform. Automatic captions also produce `captions.json`.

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
