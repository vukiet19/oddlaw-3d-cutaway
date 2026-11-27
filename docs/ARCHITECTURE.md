# Engine architecture

1. **Resolve the recipe.** The Python CLI reads YAML, merges inherited presets, validates asset paths and references, checks required tools and lays out overlays. If a shot uses `frames: auto`, the engine synthesizes narration first and resolves the timeline from its duration.
2. **Compile each 3D shot.** A Node.js compiler builds primitive meshes and capped sections, resolves parent–child transforms and per-frame poses, and evaluates the camera. GLB assets are staged alongside the shared scene data.
3. **Render the selected backend.** Three.js renders through Remotion in Chromium. Blender renders out of process with EEVEE and Freestyle. Timeline entries marked `clip` read a supplied video. Consecutive 3D shots can carry camera and object state across renderer changes. Edge rendering, lighting and transparency still depend on the backend.
4. **Composite and encode.** A shared Python layer draws labels, word highlights, projected callouts and watermarks. FFmpeg encodes the result with the mixed audio. The thumbnail comes from the frame specified in the recipe and has its own title.
5. **Verify and finish.** The engine decodes the finished MP4, confirms timing, makes a contact sheet from that MP4, and records source and output hashes. Only a verified run is moved into its final folder.

A bundle cache avoids repeated compilation of the JavaScript renderer. The optional shot cache stores lossless 3D frames and keys them by scene, assets, renderer and runtime. A callout text or title edit can reuse those frames. Changing narration can change the shot length, which invalidates affected frame caches.

[YAML authoring](YAML_AUTHORING_VI.md) · [Verification and benchmarks](../verification/README.md)
