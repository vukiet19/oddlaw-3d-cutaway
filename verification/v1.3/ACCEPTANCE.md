# Public v1.3.0 verification

Verified on Windows on November 28, 2026 using Blender 5.2.3. All three recipes started from the public checkout and passed validation with local narration. Rendered checks used sampled portions of those scenes and a short master export.

| Example | Validated timeline | Final 3D renderer | Bundled GLBs |
|---|---:|---|---:|
| [Toilet siphon](../../examples/toilet-siphon/episode.yaml) | 1,491 frames at 30 fps | Blender EEVEE across all 7 shots | 9 |
| [Zipper slider](../../examples/zipper-slider/episode.yaml) | 1,551 frames at 30 fps | Blender EEVEE across all 7 shots | 9 |
| [Dishwasher spray arm](../../examples/dishwasher-spray-arm/episode.yaml) | 1,599 frames at 30 fps | Blender EEVEE across all 7 shots | 11 |

Frame totals depend on the local speech model and its timing. The [unified contract check](../../quality/check_unified_contract.py) covers camera and subject continuity, intentional cuts, nested visibility, callout projection during a reveal, stream phase, and previous launch poses. The [v1.2 regression suite](../../quality/check_v1_2.py) also passed. The recorded butterfly valve recipe still selects Three.js, Blender, and Three.js in order. Local narration for the v1.2 valve matched all 15 words with non-overlapping intervals.

## End-to-end public export

A shortened two-shot toilet sequence at 540 × 960 rendered through the normal CLI. FFmpeg decoded all 30 frames at 30 fps. The H.264 video and AAC track each ran for one second. The exporter verified the JPEG thumbnail and recorded Three.js as the scene compiler and Blender EEVEE as the renderer. The public recipe used no watermark, and the outputs had no forced wordmark.

![Two decoded frames from the public test. The intact fixture is on the left and the cutaway is on the right.](toilet-reveal.jpg)

The pictured frames are 9 and 29 of the short public test. The camera moved between these two frames. Within each blended frame, the two visibility states used the same compiled camera and transforms. [Unified production guide](../../docs/UNIFIED_PRODUCTION.md)

The motion sampler also completed on the full 1,491-frame toilet timeline. It checked all six 3D joins, rendered consecutive samples of the reveal and return, and measured a largest per-frame camera turn of 0.4088° and a largest magnification step of 0.1762%. [Sampled motion report](toilet-motion.json)
