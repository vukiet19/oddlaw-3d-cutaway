# EXP01 · Original Dishwasher Experiment Archive

The two MP4s reproduce OddLaw’s pre-v1 dishwasher experiment with English on-screen labels. The file beginning with `final_short_threejs` uses Three.js in Remotion. The file beginning with `final_short_blender` uses Blender EEVEE and Freestyle, with compositing in Remotion. The `source/` directory preserves both approaches, including the graphics code, narration, speech timings, and shot pacing. The A/B sheet uses the English rerenders. The benchmark JSON retains the measurements of the original run.

Quality control found water particles detaching from the rotating spray arm, an unclear return path through the filter, and a shared QA image set pointing to a different render from the two packaged MP4s. These findings led V1 to introduce parent–child relationships, centralize scene data, and tie QA images to each export. The experiment code is preserved for historical reference.

V1 saves each export in a uniquely identified directory. Add clips made in Remotion, Manim, or Blender to the timeline with `backend: clip`. Preview reused MP4s with burned-in captions or labels to avoid displaying text twice. FFmpeg can extract the audio for use in `audio.file`. The previously used sound effects and studio background audio are available in `library/sound/`.
