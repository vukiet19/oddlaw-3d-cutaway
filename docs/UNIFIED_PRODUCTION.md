# Unified 3D production in v1.3

Unified production uses Three.js to compile geometry, motion, and cameras and Blender EEVEE + Freestyle to render every 3D frame. A wide view, a moving close-up, and a cutaway can share one set, light rig, and color transform. Use this workflow when the relationship between the outer shape and the moving parts needs to stay clear through a reveal.

## Build one scene for the whole sequence

| Stage | Responsibility |
|---|---|
| Model preparation | Model the set and mechanism in a common coordinate system and export static GLBs. Generate intact and sectioned housings from the same dimensions, surface profiles, and material definitions. Export both with the same origin. |
| Three.js scene compiler | Resolve parent–child transforms, sample the camera and lens, triangulate procedural geometry and capped sections, and advance tracers at the delivery frame rate. Project 3D callouts with the same camera. |
| Blender EEVEE and Freestyle | Import the compiled scene and GLBs, shade the set and mechanism with the same lighting and Standard color transform, and draw contours. Render both visibility states when a reveal blends between them. |
| Compositor | Blend the rendered views and add captions, labels, callouts, and any watermark configured in `theme.watermark`. Assemble audio on the master timeline and create the cover from the selected frame. |

Keep nearby walls, work surfaces, or props visible where they help orient the viewer. Match wall thickness, mounting points, and other landmarks across both housing states. Use the same material colors and finishes on surfaces retained in the cutaway. A moving lid can expose a mechanism with ordinary rotation or translation, and a moving cut plane can reveal layers of a supported primitive.

## Set up the recipe and adjacent shots

Extend `unified-short.yaml` for 1080 × 1920 video at 30 fps, with the styling from `vertical-short.yaml`. The preset selects `pipeline: unified` and enables state inheritance. A standalone recipe can set `pipeline: unified` directly. If the top-level `pipeline` field is absent and a 3D shot omits `backend`, the engine infers unified mode. [Unified portrait preset](../library/presets/unified-short.yaml)

Omit `backend` or set `backend: blender` on unified 3D shots. Use `backend: clip` for an imported video and match its lighting and framing during authoring. Existing recipes with explicit backends on every shot and no `pipeline` field continue to select a renderer per shot. Set `pipeline: per-shot` to make that choice explicit. Recipes continue to use `version: 1`.

This excerpt assumes the recipe sits at the same directory depth as the example episodes, a perspective camera is defined in `scene.camera`, and the scene starts with `housing` visible and `section` hidden.

```yaml
extends: ../../library/presets/unified-short.yaml
shots:
  - id: establish
    frames: 90
  - id: reveal
    frames: 150
    camera:
      end_position: [3, 2, 5]
      end_target: [0, 0.4, 0]
      end_fov_y: 39
    reveal_window: [0.20, 0.34]
    overrides:
      housing: {visible: false}
      section: {visible: true}
```

- **Camera motion.** Set the opening pose and lens in `scene.camera`. Use `end_position` and `end_target` to reframe. Use `end_fov_y` for perspective or `end_span` for orthographic zoom. Unified motion orbits around the tracked target along the shortest yaw arc, interpolates distance logarithmically, and eases velocity and acceleration to zero at both ends.
- **Continuity.** The incoming 3D shot opens at the preceding 3D shot’s closing camera pose. Previously visible parts must keep their position, scale, and orientation at the join. A motion path starts at the preceding position. Put new positions and angles in end fields to animate them. Declare `camera_cut: true` on the incoming shot for an intentional jump or projection change. The cut resets particle history and applies incoming visibility immediately. An imported clip separates 3D sequences and resets particle history.
- **Visibility reveal.** Set `reveal_window: [start, end]` to two increasing fractions between 0 and 1. The example blends from the intact housing into the section from 20% to 34% of the shot. By default, a visibility change across a continuous 3D boundary blends over the first 0.48 seconds, capped at the last frame of the shot. Both renders use the current frame’s camera, lights, and animated transforms. A one-frame shot applies the new visibility immediately.
- **Mechanism motion.** Use `motion.path` with `curve: catmull-rom` to guide a part along a smooth path. Use linear rotation for a shaft that turns at a constant speed. Streams can carry their phase across continuous, state-inheriting shots. For a `kind: stream` emitter, set `flight_frames` to an integer from 1 to 2400 in place of `cycles`. Each particle follows a path based on the emitter’s pose at release, even as the emitter moves. These trajectories illustrate motion. Quantitative flow and pressure claims need simulation or measured data.

[Toilet siphon](../examples/toilet-siphon/episode.yaml) · [Zipper slider](../examples/zipper-slider/episode.yaml) · [Dishwasher spray arm](../examples/dishwasher-spray-arm/episode.yaml)

## Review motion and render the master

Run these commands from the repository root after installing the engine and local speech models. [Installation](INSTALL.md)

```powershell
.\oddlaw.cmd validate examples/toilet-siphon/episode.yaml
.\.venv\Scripts\python.exe quality/check_unified.py examples/toilet-siphon/episode.yaml --out build/unified-qa/toilet-siphon --long-reveal
.\oddlaw.cmd render examples/toilet-siphon/episode.yaml --out build --cache build/cache
```

Use the sampler for portrait unified recipes with only 3D shots. It resolves narration timing, checks the camera at shot boundaries, and renders 360 × 640 scene-only samples at the recipe’s frame rate. `--long-reveal` includes the end of the establishing shot and all of the second shot. Use `--motion-shot SHOT_ID` to sample movement in another shot. The report records the largest angle and magnification changes between consecutive frames. [Motion review tool](../quality/check_unified.py) · [Continuity and stream checks](../quality/check_unified_contract.py)

Watch a stationary landmark as the camera approaches the mechanism. During the reveal, check that the retained surfaces line up with the intact silhouette, openings stay readable, and particles follow the intended path. Review captions, audio, cover artwork, and full-resolution contours in the master. The `pipeline` entry in `manifest.json` identifies Three.js for compilation, Blender EEVEE for rendering, and the Standard color transform.

Render time and temporary storage grow with scene complexity, frame count, and resolution. Each blended reveal frame adds a second EEVEE pass. Use `--cache` to reuse lossless renders for compatible caption, label, or cover edits. Changes that affect the compiled shot or its duration can require a new render.

[YAML authoring](YAML_AUTHORING.md) · [Engine architecture](ARCHITECTURE.md)
