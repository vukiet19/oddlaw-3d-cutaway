# Authoring an OddLaw 3D episode in YAML

The examples use the base format, with the duration and poses specified for each shot. **[The v1.1 fields](V1_1.md)** add perspective projection, outlines, ambient occlusion, easing, moving cut planes, automatic shot durations for text-to-speech (TTS), relative sound cues, and state inheritance. **[Version 1.2](V1_2.md)** adds preset inheritance (`extends`), `theme`/`safe_zone`/`watermark`, `visible`, `arrow`, `stream`, 3D `callouts`, and `captions: auto`.

Unified production in v1.3 uses Three.js for scene compilation and Blender for every 3D frame, with continuity checks, matched visibility reveals, and particle streams that carry across shots. [Unified production guide](UNIFIED_PRODUCTION.md)

The sample episode answers the question “Why is the disc still inside the pipe when the valve is open?” At nine seconds, it is short enough to try a different material, camera position, or voice and quickly see the effect. For your first episode, copy the **entire folder** containing the YAML, model, narration, and source notes. [Complete butterfly valve episode](../examples/butterfly_valve/episode.yaml)

## 1. Run an episode and make targeted changes

Open PowerShell in the playbook folder. On a new machine, follow the installation instructions in the [README](../README.md).

```powershell
.\oddlaw.cmd doctor
.\oddlaw.cmd validate .\examples\butterfly_valve\episode.yaml
.\oddlaw.cmd render .\examples\butterfly_valve\episode.yaml --out .\build
```

After a successful render, the last line prints the path to a new folder under `build/<episode.id>/`. Open **final.mp4** to watch the episode, **thumbnail.jpg** to check the cover image, and **manifest.json** to look up the frame counts, durations, renderer for each shot, and hashes of inputs and outputs. The accompanying `episode.yaml` is a snapshot of the recipe. Keep the original episode folder with all its referenced files so you can run it again.

To build a new episode, copy the sample folder to a separate folder, change `episode.id`, and replace the contents. A typical layout looks like this.

```text
my-episode/
  episode.yaml
  references/mechanism.md       # claim to demonstrate, sources, and simplifications
  assets/housing.glb            # depends on the episode
  assets/narration.wav          # depends on the narration mode
  assets/rotor-pass.mp4         # for a pre-rendered shot
```

Paths in the YAML are relative to **the folder containing the YAML file itself**. Use `/` consistently. Copy documents and assets into the episode folder. Link to web sources in the research notes. When `references.file` points to a PDF or Markdown file, the engine verifies that the file exists and records its hash. The author or AI that reads the source material must translate its conclusions into specific parts, narration, and movement in the YAML. The `brief` field provides editorial context. The visuals come from `scene` and `shots`.

## 2. Turn an idea into a sequence of shots

Write a question, an answer, and a visual test in the source notes. For the butterfly valve, the answer is “The shaft turns the disc 90° to open a flow path on either side.” The visual test is “Follow both water markers from left to right and see them pass on either side of the disc.” Then fill in the four rows below before writing the YAML.

| Decision | Butterfly valve example | Control fields |
|---|---|---|
| What stays still to help the viewer stay oriented? | The housing with the near side cut away, the valve seat, and both ends of the pipe | `assets`, `scene.objects` |
| Which part does the work? What does it rotate around? | The disc and valve handle rotate together around the vertical shaft through the center of the disc. | `group`, `parent`, `rotation`, `motion.end_rotation` |
| When will viewers see the cause, movement, and result? | Closed at frame 0, starts turning at frame 72, and open at frame 144. Total of 216 frames at 24 fps. | `shots` order, `frames`, `overrides` |
| Which details are illustrative? | Two blue dots show the flow paths. Their direction is meaningful, and their spacing is chosen for readability. | `references`, `reference_ids`, `caption` |

For US or UK audiences, write narration that sounds natural, read it aloud, then enter it in `spoken`. Give each shot one change that the viewer can point to. Captions can omit filler and use numbers that are easy to scan. For example, the spoken line “Turn the shaft ninety degrees” can appear on screen as “Turn the shaft 90°”.

## 3. A minimal runnable YAML recipe

Save the example below as `episode.yaml` in an empty folder. It uses the engine’s local library to create a rotating cutaway, a two-second video, and a thumbnail. For an episode with narration, source notes, and two rendering backends, see the [butterfly valve episode](../examples/butterfly_valve/episode.yaml).

```yaml
version: 1
episode: {id: section-test, title: Inside a solid}
video: {width: 540, height: 960, fps: 24}
scene:
  background: "#102631"
  camera: {position: [3, 2, 5], target: [0, 0, 0], span: 4.8}
  materials:
    body: {color: "#658591", roughness: 0.58}
    face: {color: "#E7C178", roughness: 0.73}
  objects:
    - id: sample
      kind: cylinder
      material: body
      radius: 0.80
      height: 1.70
      cut: {axis: z, side: positive, at: 0.16, material: face}
shots:
  - id: turn
    backend: three
    frames: 48
    overrides:
      sample: {motion: {end_rotation: [0, 32, 0]}}
audio: {mode: silent}
thumbnail: {shot: turn, frame: 12, title: The cut face}
```

Indent with two spaces. Quote hex colors such as `"#102631"` because `#` starts a YAML comment. Quote labels that YAML could interpret as booleans or numbers, or that contain `: `. One example is `label: "On"`. IDs are case-sensitive and must contain 1–80 ASCII characters. Start with a letter or digit. After the first character, hyphens and underscores are also allowed. Keep IDs unique within each category and field names unique within each mapping. This format uses the integer `version: 1`. The engine reports an error for unknown keys.

## 4. YAML v1 field reference

### Format, sources, and assets

| Field | Value and purpose |
|---|---|
| `episode.id`, `episode.title` | Required. The ID forms part of the output folder path. The title is recorded in the manifest. Set `thumbnail.title` separately for the cover text. |
| `episode.brief`, `audience`, `language` | Optional fields within `episode`. Record the question, audience, and language. For synthesized narration, set the pronunciation language with `audio.lang`. |
| `video.width`, `height`, `fps` | Required. Width and height must be even integers from 128 to 8192. The frame rate must be an integer from 1 to 120 fps. These are the syntax limits. Practical settings depend on the GPU, disk, and scene complexity. Use 1080×1920 for vertical video or 1920×1080 for horizontal video. |
| `references` | Optional list of `{id, file, note?}` entries. Within a shot, `reference_ids` lists the relevant IDs. For PDFs, include the page, figure, or chapter in `note` or the claims table. |
| `assets` | Optional mapping from IDs to files. Use GLB files for `kind: glb`, video files for `backend: clip`, and audio files for `audio.mix`. Give `audio.file` the direct path to prerecorded narration. |

### Scene and camera

`scene` contains `background`, `camera`, `materials`, and `objects`. Use a **Y-up** coordinate system. Place the main object near `[0,0,0]`, record the unit convention in the episode notes, and use it for distances, dimensions, and particle paths. Blender converts the axes automatically from the shared scene description.

An orthographic camera needs `position`, `target`, and `span`. **Span is the height of the frame in world units.** The visible width is `span × width / height`. At 9:16, for example, a span of 7.1 gives a visible width of about 3.99 world units. Reduce the span to zoom in. Move the camera position around the target to change the angle. Move the target to change where the viewer is looking. `end_position`, `end_target`, and `end_span` interpolate over the shot. Moving the camera farther away along the line of sight preserves the apparent scale of objects in orthographic projection. Leave room around the parts for labels and captions.

Each material requires an sRGB hex `color`. `roughness`, `metalness`, and `opacity` take values from 0 to 1. Use a small palette with a purpose for each color. In the sample episode, copper identifies the operating parts, light blue marks water, and ivory shows the thickness of the cut housing. Give painted parts, rubber seals, and cut surfaces different roughness or brightness. With translucent plastics, test both backends from the same angle and at the same pose to check whether far layers blend together.

### Parts list

| `kind` | Shape and parameters |
|---|---|
| `group` | Parent node and pivot. Place the group on the actual axis of rotation. Child parts use coordinates local to the group. |
| `box` | `size: [width, height, depth]`. The box is centered at its local origin. |
| `cylinder` | `radius`, `height`. The axis runs along local Y. To position a disc across a pipe that runs along X, rotate it by `[0,0,90]`. |
| `sphere` | `radius`. Use for a ball, marker, or spherical object. |
| `torus` | `radius` measures from the center of the ring to the center of its cross section. `minor_radius` is the radius of that cross section. The ring lies in the XZ plane with its normal along Y. |
| `tube` | `points` contains at least two points, with consecutive points distinct. `radius` is the cross-section radius. The centerline connects points in order with straight segments. Add points around curves. To show the wall thickness of a hollow pipe, use a GLB with inner and outer surfaces. |
| `glb` | `asset` is an ID in the asset registry. Use a static glTF 2.0 model in GLB format with triangle meshes, embedded PNG or JPEG textures, and standard PBR materials. Omit `material` to retain the original material assignments. Set `material` to apply that material to all meshes in the asset. |

Each node has an `id` and a `kind`. In addition to shape-specific dimensions, a node can have `parent`, `position`, `rotation`, `scale`, `material`, and `motion`. Triples are in XYZ order. `rotation` uses **degrees**. Scale and dimensions must be positive. Position and rotation default to zero, and scale defaults to one. To rotate around an off-center hinge, place a group at the hinge and offset the child geometry by the distance from the hinge to the object center. Organize mechanical groups into a parent-child hierarchy so nozzles, newly emitted droplets, and needles stay aligned with their axes.

Use one GLB node when the whole assembly moves together. To control two parts independently, export two GLBs with a shared assembly origin, then give them separate IDs. For skeletal rigs, morph targets, embedded animation, Draco, meshopt, KTX, or externally linked textures, export a basic static mesh or bake the result to a video for `clip`. You can keep STEP files and Blender projects with the episode as source files. Export a GLB or a clip before using them on the timeline.

### Cutaways and motion

- **Cutaways.** `cut: {axis: z, side: positive, at: 0.16, material: face}` removes the portion with local Z greater than 0.16, caps the cut face, and applies the `face` material to the cap. Cutaways support boxes, cylinders, spheres, and tori. `at` must lie strictly inside the mesh bounds. The plane is attached to the object and the cut is calculated before rotation, translation, or scaling. Use the included Blender tools to prepare multilayer housings or custom cutaways. [GLB preparation toolkit](../asset_lab/README.md)
- **Motion.** Use `end_position`, `end_rotation`, `end_scale`, or a `path` list. End values are absolute in the parent coordinate system. All interpolation runs from the start to the end of the shot. Each Euler angle interpolates linearly in degrees. For a full revolution starting at 0°, set the end angle to 360°. For a one-frame shot, put the desired pose in the initial transform.
- **Paths.** `path` requires at least two points. If `position` is set, the first point must match it. Use either `path` or `end_position`. A particle advances by distance along the polyline, so you can reuse the pipe’s exact point sequence as the tracer path. To show several stages with pauses, split the action into shots and specify where each resumes.
- **Continuity between shots.** Each new shot starts from `scene`. To maintain continuity, set the previous shot’s final pose in the next shot’s `overrides`. In the valve episode, `rotating-assembly` ends the second shot at `[0,90,0]`, so shot three starts with `rotation: [0,90,0]`. Overrides can change position, rotation, scale, motion, and material. A motion block in an override replaces the object’s entire original motion block.

### Shots, narration, and labels

In the per-shot workflow shown here, every shot requires `id`, `backend`, and `frames`. In unified mode, `backend` may be omitted for 3D shots. Use `backend: clip` for an imported video in either mode. [Unified shot fields and examples](UNIFIED_PRODUCTION.md)

List shots in playback order. Divide the total frame count by the frame rate to get the duration. To keep the same duration when moving from 24 to 30 fps, change a three-second shot from 72 to 90 frames and adjust the timing in `thumbnail`, `audio.mix`, and any referenced clips.

| Option | How to use it |
|---|---|
| `backend: three` | Renders with Three.js in Remotion. Use for rapid iteration, illustrative geometry, and tracers. |
| `backend: blender` | Renders the same 3D scene in Blender EEVEE. Useful for evaluating materials and models and for comparing the output with Three.js. Authors can also build custom geometry in Blender outside the engine. |
| `backend: clip` | Set `clip: assetId` and optionally `start_frame`, which is zero-based. The file must match the dimensions, use a constant frame rate, and have enough frames after the chosen start. Use for specialized visuals, rigs, or baked simulations. The `audio` block controls the episode soundtrack. |
| `camera`, `overrides` | Use these in Three.js or Blender shots. The shot inherits its camera from the scene and replaces only the keys it defines. Overrides are keyed by object ID. |
| `label`, `caption` | Both are displayed throughout the shot. Use a short label such as “Open” or “Return path”. Labels appear above and captions below. Keep the middle of the frame clear for the object. If a caption runs too long, split the sentence or divide the shot. |
| `spoken`, `reference_ids` | In `tts` mode, the voice reads `spoken` for each shot. In `file` mode, `spoken` is the transcript supplied by the author. Omit it in shots without speech. `reference_ids: [valve-principle]` links the shot to its source notes. |

To use a separately baked clip, copy `rotor-pass.mp4` into `assets/` and add `rotor-pass: assets/rotor-pass.mp4` to the asset registry. At 30 fps, the following shot uses 60 frames, from frame 30 through frame 89 of the clip.

```yaml
  - id: flexing-seal
    backend: clip
    clip: rotor-pass
    start_frame: 30
    frames: 60
    caption: The seal bends under pressure.
```

### Narration, sound, and thumbnails

| Task | Configuration |
|---|---|
| Preview without narration | Use `audio: {mode: silent}` or omit the `audio` block. Remove `spoken` from each shot. You can still add individual sounds through `mix`. |
| Use recorded or generated narration | Set `audio: {mode: file, file: assets/narration.wav}`. The file starts at the beginning of the timeline. If it is shorter than the video, the engine pads the end with silence. If it exceeds the timeline by more than half a frame, trim the file or increase the frame count. Include any pauses between shots in the audio file. |
| Generate narration locally for each shot | Set `audio: {mode: tts, voice: am_michael, lang: en-us, speed: 1.06}`. At least one shot requires `spoken`. Your machine needs Kokoro, the model, and the voicebank. If a line runs longer than its shot, the engine reports an error. Shorten the line or increase `frames` and listen again. `speed` ranges from 0.5 to 2. [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) |
| Add music and sound effects | Copy the file from `library/sound` into the episode assets. Register it, choose a start frame **counted from the start of the full video**, and set `gain_db` relative to the original. Listen on a phone speaker to balance it against the narration. |
| Set the cover image | Use `thumbnail: {shot: quarter-turn, frame: 38, title: Why a quarter turn works}`. The frame number is **zero-based within that shot**. The engine takes a clean frame from the 3D render or clip and adds the separate cover title. The JPEG matches the master’s dimensions. |

In a 24 fps episode, the example below adds a click three seconds into the video. Merge the entries shown into the existing asset registry and audio block.

```yaml
assets:
  latch: assets/tick.wav
audio:
  mode: file
  file: assets/narration.wav
  mix:
    - {asset: latch, start_frame: 72, gain_db: -10}
```

In the audio mix, `start_frame` and `gain_db` both default to 0. Choose a frame from 0 through the total frame count minus one and a gain from −90 through +12 dB. Any portion of a sound effect that runs past the end of the video is trimmed to match the master. In file mode, editing `spoken` only changes the transcript. To change what you hear, update the WAV or switch to `tts`.

**Choose a caption display mode.** For a single caption throughout a shot, fill in `shots[].caption`. To highlight words as they are spoken, add **`captions: auto-en` at the root** and enter the exact English narration in `spoken` for each shot with speech. This works with both `audio.mode: file` and `tts`. The engine aligns captions to the clean narration before mixing in music, splits the text into short phrases, and keeps part labels visible as phrases change. Each export generates a new `captions.json` alongside the master. In `alignment`, check `unmatched_tokens_review` to listen again to words whose timing needed interpolation. Automatic alignment uses an English model. For other languages, you can supply reviewed word timings as shown below.

To edit captions manually or reuse OddLaw Studio’s `chunks` JSON, copy the file into the episode folder, remove `captions: auto-en`, and register the asset as shown below. This track controls the on-screen captions, and `label` remains visible throughout the shot. [Aligned JSON example for the butterfly valve](../examples/butterfly_valve/assets/aligned_words.json)

```yaml
assets:
  housing: assets/sectioned_housing.glb
  words: assets/aligned_words.json
captions_asset: words
```

The JSON contains `chunks[]`. Each chunk has `start`, `end`, `text`, and a `words[]` list with `word`, `start`, and `end` for each entry. Timings use **seconds from the start of the episode**. Keep the chunks in chronological order and within the video duration. Make sure the transcript matches the recording. To run audio alignment separately before rendering the video, use `.\.venv\Scripts\python.exe asset_lab/align_narration.py examples/butterfly_valve/episode.yaml my-words.json`.

## 5. Review the visuals and make a targeted revision

1. **Confirm the sources and geometry.** The sample episode includes the Blender script that builds the housing, the exported GLB, and source notes explaining the simplifications. When replacing a model, open a reference image alongside its outline and compare the silhouette, shaft center, relative dimensions, and joint locations. [Housing generation script](../examples/butterfly_valve/assets/make_housing.py) · [Mechanism source notes](../examples/butterfly_valve/references/mechanism.md)
2. **Render a draft.** For an all-3D episode, you can lower the resolution to 540×960 while keeping the aspect ratio, frame rate, and frame count to check the pacing. An episode with `clip` needs a proxy clip that matches this resolution. Restore the delivery resolution before exporting the master.
3. **Compare both renderers at the same pose.** Select the same shot in `quality/compare_backends.py`. The example below uses Python from the v1 environment. The tool samples up to three states at the start, middle, and end of the shot, renders each with both backends, and exports side-by-side images with a silhouette overlap score. Inspect the images as well, since the silhouette score may miss interior parts. Choose a new output folder name.

   ```powershell
   .\.venv\Scripts\python.exe .\quality\compare_backends.py .\examples\butterfly_valve\episode.yaml quarter-turn --out .\checks\valve-v1
   ```

4. **Review once at about 360 px wide.** Mute the video, point to the moving part, and trace the water’s path through the valve. Turn the sound back on and check whether the motion lines up with the word “turn”. Listen for misplaced pauses. Scrub across the edit and check for jumps in the handle, wall thickness, or camera angle. View the cover image on its own to see whether it shows both the question and the mechanism.
5. **Keep each result traceable.** Use the video and images from the same run folder. When giving feedback to an AI, specify the shot, frame, visible problem, values to preserve, and how to check the fix. For example, “In the `open` shot at frame 36, the leading tracer passes through the shaft. Keep the camera direction and disc size. Shift the tracer and its entire path along Z so it always stays outside the shaft radius.” Check the start, middle, and end of the revised shot.

### Troubleshooting

| Symptom | What to change |
|---|---|
| The inside stays hidden even though the narration says “cutaway” | Use `cut` on a primitive or use a GLB with sectioned walls and interior geometry. Check that the camera looks toward the removed side. |
| A disc or needle snaps back after an edit | Copy the previous shot’s final transform into the next shot’s `overrides`. Check the parent and camera as well. |
| An object tilts when switching renderers | Compare the same shot and check the model pivot. Export the GLB as Y-up and avoid converting the axes a second time in YAML. |
| The file is on your machine, but validation reports it missing | Copy the episode’s version of the file into the episode folder and update its path in YAML. |
| The source clip has audio, but the assembled video is silent | Extract the narration or sound you want to keep into a separate file. Align it to the timeline and declare it in `audio.file` or `audio.mix`. |
| Text overflows or a label covers the mechanism | Shorten the line, use one label per state, or adjust the camera’s target or span to make room. Check the cover image too. |
| A glass housing hides the parts inside | Use a capped cutaway or remove some transparent layers. Compare the materials from the final viewing angle. |
| The result meets the specs but explains the mechanism incorrectly | Revise the source notes, axes, paths, narration, or inlet and outlet. Render the complete video again and review it at phone size. |

For episodes outside mechanics, choose evidence suited to the subject. Geometry should preserve invariants such as length, area, or angle. Astronomy should state the distance and time scales. Fluid illustrations should distinguish path markers from quantitative simulations. Record these decisions in each episode’s source notes and confirm them with the content reviewer. [Research standards and art direction](RESEARCH_AND_ART_DIRECTION.md)
