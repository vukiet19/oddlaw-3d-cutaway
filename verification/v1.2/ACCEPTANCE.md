# OddLaw 3D Cutaway Playbook v1.2.0 Acceptance Report

November 27, 2026, on the OddLaw Windows workstation. These checks focused on outlines, glass, captions, and illustration features in v1.2.0. The v1.0 and v1.1 examples were used to check compatibility.

## v1.2.0 reference exports

- **Flagship `butterfly-valve-12`.** This example uses `extends`, `theme.safe_zone`, `theme.watermark`, `visible`, `kind: arrow`, `kind: stream`, and 3D-anchored `callouts`. [Video](../../showcase/v1.2/butterfly-valve/final.mp4) · [Thumbnail](../../showcase/v1.2/butterfly-valve/thumbnail.jpg) · [Contact sheet](../../showcase/v1.2/butterfly-valve/qa_contact.jpg) · [Manifest](../../showcase/v1.2/butterfly-valve/manifest.json)
  - 159 frames (52 + 53 + 54) at 1080 × 1920 and 24 fps, with a duration of 6.625 s. 15/15 caption words matched (0 unmatched). Rendering from scratch took 70.956 s in total.
- **Updated `butterfly-valve-11`.** Water particles are hidden in shots 1 and 2 and visible from shot 3 onward. [Video](../../showcase/v1.2/butterfly-valve-compatibility/final.mp4) · [Thumbnail](../../showcase/v1.2/butterfly-valve-compatibility/thumbnail.jpg) · [Contact sheet](../../showcase/v1.2/butterfly-valve-compatibility/qa_contact.jpg) · [Manifest](../../showcase/v1.2/butterfly-valve-compatibility/manifest.json)
  - 159 frames (52 + 53 + 54) with a duration of 6.625 s. The full run took 68.232 s.

## Verification results

| Check | Evidence and measurements | Status |
|---|---|---|
| Version and environment (`doctor`, `validate`) | `.\oddlaw.cmd --version` returned `1.2.0`. The `doctor` command exited with code `0`. Both `episode-v1.1.yaml` and `episode-v1.2.yaml` passed validation. | **Pass** |
| Transparent glass in Three.js (`technical-look.jsx`) | In `check_v1_2.py`, excluding semitransparent meshes from the depth/normal prepass preserved outlines and ambient occlusion behind the `guard` glass (`opacity: 0.24`). The area showed **2,480 changed pixels** compared with the render with `look` disabled. [Visual reference](visual/look-board.jpg) | **Pass** |
| Blender and GLB cutaway outlines (`blender_scene.py`, `make_housing.py`) | Blender 5.2 marks actual CSG cut edges with the `freestyle_edge` attribute. GLB vertices are welded (`merge_vertices=True`), and `sectioned_housing.glb` uses a clean quad cap. IoU for the animated cutaway in `section-motion.yaml` rose to **96.79%–98.60%**. The `blender / ao` comparison increased from 719 to 926 changed pixels. [Cutaway comparison](visual/section-parity/comparison.jpg) · [Visual measurements](visual/look-metrics.json) | **Pass** |
| `visible`, `kind: arrow`, `kind: stream` | An object with `visible: false` produced 0 changed pixels (`getbbox() is None`). The arrow and stream together reached a Three.js–Blender IoU of **0.9425–0.9430** across three phases of motion. | **Pass** |
| Presets and overlays (`extends`, `theme`, `safe_zone`, `watermark`, `callouts`) | `check_v1_2.py` verified preset merging, rejection of cyclic `extends` references, recording the `preset.0` hash in `manifest.json["inputs"]`, enforcement of text boundaries in `safe_zone`, and rendering text and PNG watermarks. Editing callout text reused **100% of cached 3D renders** (`shot_cache_hit: true`). | **Pass** |
| Caption alignment for numbers 0–9999, symbols, and Unicode (`word_alignment.py`) | `count_matched_tokens` matched 11/11 words in a test containing `"90°"`, `"180"`, `"360"`, `"100%"`, and `"25"`, and 5/5 words in a Vietnamese Unicode fixture meaning “The valve disc turns 90 degrees”. | **Pass** |
| v1.0 compatibility and Three.js performance | With `look` omitted, all 144 frames maintained `max_channel_delta: 1` against `baseline-v1.0`. Three.js render time fell from 25.402 s in v1.0 to 16.995 s cold and **9.602 s warm**. [v1.2 benchmark](benchmark-v1.2.json) | **Pass** |
| Cache reuse after a thumbnail edit (`check_cover_edit.py`) | The run reused the cache for 3/3 shots and produced a different thumbnail. The MP4 was byte-identical (`video_bytes_identical: true`), and the decoded video, audio, and captions matched exactly. The check took 24.771 s. [Thumbnail edit results](thumbnail-edit.json) | **Pass** |
