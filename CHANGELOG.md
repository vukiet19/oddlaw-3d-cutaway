# Changelog

## v1.3.0 · 2026-11-28

- Added unified production. Three.js compiles scene geometry, object motion, and cameras, and Blender EEVEE + Freestyle renders every 3D frame with the same color transform. Recipes with explicit backends on every shot continue to use the per-shot workflow unless they select unified mode.
- Added target-tracked camera moves with eased endpoints and continuity checks for cameras and previously visible objects. Use `camera_cut: true` for an intentional edit.
- Added configurable visibility reveals that blend the intact and cutaway views at matching camera poses, lighting, and transforms.
- Preserved stream phase across continuous shots and added `flight_frames` for particles that keep their emitter’s launch pose.
- Improved caption timing for synthesized narration and kept projected callouts clear of active caption cards where space permits.
- Added the `unified-short` preset, three example episodes, and a rendered motion review tool.

[Unified production guide](docs/UNIFIED_PRODUCTION.md) · [Examples](examples/README.md) · [Public verification](verification/v1.3/ACCEPTANCE.md)

## v1.2.0 · 2026-11-27

- Added recipe inheritance with `extends` and a `theme` for typography, colors, safe zones, and text or image watermarks. The manifest fingerprints inherited presets.
- Added per-shot visibility, curved arrows, animated particle streams, and 3D-anchored callouts. Compatible callout edits can reuse cached renders.
- Preserved interior contours behind transparent parts in Three.js. Improved GLB vertex merging, section contours, and ambient occlusion in Blender.
- Added multilingual subtitle alignment and matching for written and spoken forms of integers, degrees, and percentages.
- First public release. Added standalone setup and model fetching, with demo media and version notes organized alongside the engine.

[Authoring guide](docs/V1_2.md) · [Acceptance report](verification/v1.2/ACCEPTANCE.md) · [Butterfly valve video](showcase/v1.2/butterfly-valve/final.mp4)

## v1.1.0 · 2026-11-27

- Added perspective cameras, adjustable technical outlines, cast shadows, and ambient occlusion.
- Added easing, Catmull–Rom paths, animated capped sections on primitives, and camera and object state carry-over.
- Added speech-driven shot lengths and sound cues anchored to shots. Improved word alignment and rendering of highlighted glyphs.
- Reused Chromium sessions and static bundles across Three.js shots. Verified timing, renderer parity, and stability when changing only a cover.

[Authoring guide](docs/V1_1.md) · [Acceptance report](verification/v1.1/ACCEPTANCE.md) · [Butterfly valve video](showcase/v1.1/butterfly-valve/final.mp4)

## v1.0.0 · 2026-11-26

- Established the YAML format and shared scene compiler for Three.js + Remotion and Blender EEVEE + Freestyle.
- Added primitive cutaways, static GLB preparation, prerecorded clips, and a shared layer for overlays, narration, and cover artwork.
- Validated assets before rendering and decoded finished exports before completing each run. Added a manifest with hashes, tool versions, and shot timings.
- Shipped a portrait butterfly valve and a landscape pipe elbow with their models and recipes.

[YAML authoring guide](docs/YAML_AUTHORING.md) · [Acceptance report](verification/ACCEPTANCE.md) · [Pipe elbow video](showcase/v1.0/elbow-section/final.mp4)

## Pre-v1 · EXP01

A dishwasher recirculation study compared a pure Three.js + Remotion build with a Blender EEVEE + Freestyle build finished in Remotion. The results informed the shared scene, choice of backend per shot, and repeatable export checks.

[Prototype source, A/B videos, and benchmark](archive/exp01-dishwasher/README.md)
