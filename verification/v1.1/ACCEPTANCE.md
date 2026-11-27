# OddLaw 3D Cutaway Playbook v1.1.0 Acceptance Report

November 27, 2026, on the OddLaw Windows workstation. After moving the library off the D: drive, the standard production command built the sample from YAML and exported an MP4 and a thumbnail. This run rendered all three shots from scratch and reused the JavaScript bundle. [Video](../../showcase/v1.1/butterfly-valve/final.mp4) · [Thumbnail](../../showcase/v1.1/butterfly-valve/thumbnail.jpg) · [Nine frames from the video](../../showcase/v1.1/butterfly-valve/qa_contact.jpg) · [Manifest](../../showcase/v1.1/butterfly-valve/manifest.json)

| Check | Result |
|---|---|
| Butterfly valve export | Three.js rendered 52 frames, Blender rendered 53, and Three.js rendered 54. All 159 frames decoded at 1080 × 1920 and 24 fps. The H.264 and AAC tracks each run for 6.625 seconds. The JPEG thumbnail has the same dimensions. The run took 98.179 seconds from reading the YAML through verification and recording the results, including 4.513 seconds for narration preparation and input validation. |
| Shot continuity | The transition between frames 51 and 52 occurs with the valve closed. At the transition between frames 104 and 105, the disc has rotated 90°. The final shot carries that pose forward. The check used scene data and frames extracted from the MP4. |
| Cutaway animation | The same cutaway moves through a sphere, a curved pipe, and indicator particles. At 448 × 336, the object regions had intersection-over-union (IoU) scores of 96.23%, 97.98%, and 96.96% at the start, middle, and end, respectively. The largest centroid offset was 2.809 px. Outlines and shading still differ between the two renderers. [Comparison image](visual/section-release/comparison.jpg) · [Measurements](visual/section-release/comparison.json) |
| Shadows, ambient occlusion, and GLB outlines | Each effect was enabled individually in the same scene with a GLB housing, a transparent panel, and a base that receives shadows. All six comparisons with the effect disabled showed pixel differences. Adjusting shadow bias removed the pattern on the flat cut face at the tested camera angle. [Visual reference](visual/look-board.jpg) · [Measurements](visual/look-metrics.json) |
| Narration and word highlighting | All 15 words in the sample matched, including “ninety.” Lengthening the first line moved the cue in the valve-opening shot from frame 105 to 178 automatically. In the kerning test, the glyph mask stayed identical across all five highlighted-word changes. [Master captions](../../showcase/v1.1/butterfly-valve/captions.json) |
| Multi-shot timeline | The test planned a timeline with 24 spoken lines and 24 relative cues. All timings matched across 1,366 frames, and the shaft assembly held at 90° through the final shot. This test verified scheduling and poses. The exported video linked above was reviewed and contains three shots. [Results](timeline-check.txt) · [Timeline test script](../../quality/check_timeline.py) |
| Compatibility with older YAML | The valve episode with v1.0 YAML, prerecorded WAV, fixed durations, and no `look` setting rendered all 216 frames. Video and audio each run for 9.000 seconds. [Nine-second export manifest](../../archive/render-runs/verification/v1.1/legacy/butterfly-valve/20261127T024450Z-14e35f1342/manifest.json) |

Changing only the thumbnail title reused all three rendered shots. The new thumbnail had a different SHA-256 hash. The MP4 file, all decoded frames, the decoded audio, and the caption JSON matched the main export. Kokoro initialized with the same seed for each run. [Thumbnail edit results](thumbnail-edit.json) · [Comparison script](../../quality/check_cover_edit.py)

### Performance benchmark

The benchmark used two Three.js shots of 72 frames each at 1080 × 1920. Each run wrote all 144 PNG frames from scratch. The warm run reused a compiled bundle. TTS, Blender, and MP4 assembly were timed separately in the complete episode. The four v1.0 reference files matched the SHA-256 hashes in the previous release records.

| Benchmark run | v1.0 | v1.1 with a fresh bundle | v1.1 with a reused bundle |
|---|---:|---:|---:|
| Before moving the library | 60.943 s | 23.839 s | 12.429 s |
| Release run with the active library | 47.685 s | 20.899 s | 10.598 s |

Both runs found a maximum per-channel color difference of 1/255 when comparing all 144 frames between versions. With the active library, v1.1 was 2.28× as fast as v1.0 with a fresh bundle and 4.50× as fast when reusing the bundle in the same benchmark. Timings on this workstation depend on CPU/GPU load and the library location. [Release benchmark](performance/benchmark-release.json) · [Results before moving the library](performance/benchmark.json) · [Benchmark script](performance/benchmark.py)
