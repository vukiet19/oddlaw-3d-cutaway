# Preparing Cutaway Assets for Both Renderers

For primitives, declare `cut` directly in YAML. For a mechanical assembly with an existing mesh, use Blender to create **one sectioned GLB with a dedicated material on the new cut faces**. Declare the file once in `assets`. Both Three.js and Blender shots use that same file. [Horizontal pipe elbow example](../library/geometry/elbow.yaml)

## Cut your own model

Set the path to your Blender executable, then run the following PowerShell commands from the playbook directory. Replace the first GLB path with your episode’s asset and the second with a new output filename.

```powershell
$b = $env:ODDLAW_BLENDER
& $b -b --factory-startup --python-exit-code 1 -P asset_lab/section_glb.py -- library/geometry/elbow.glb my-elbow.glb --axis z --at 0 --keep negative --cap "#E9A455"
```

- The axis uses **glTF world coordinates with Y up**. The `--at` position is in meters in model coordinates and includes the transforms recorded in the GLB export. This example keeps the half with `z ≤ 0`. In YAML, `cut.side` selects the half to remove in **object-local coordinates**.
- Use closed solids with actual wall thickness. A single layer of triangles can produce an incorrect section. Open the GLB and remove duplicate geometry, correct flipped normals, or stitch open edges before exporting again. For rigged or animated assets, export a static pose. To cut the **housing** and keep the shaft intact, export the housing as a separate GLB and add the shaft as its own object in YAML.
- The tool uses Blender’s Exact Boolean solver, applies an sRGB material to the new faces, and preserves exterior materials and the world transforms of the retained geometry. The tool stops if the cut creates no new faces. After cutting, inspect both pipe openings and the hollow interior from an oblique view.

## Included examples

`library/geometry/elbow.glb` contains the pipe wall, bore, and two joint collars. `elbow_section.glb` shows a section through the middle of the bend. Both were created for OddLaw. The parametric source, `build_elbow.py`, uses Blender to sweep two concentric rings along a 90° arc. `elbow.yaml` joins two scenes at the same point on the pipe centerline. A yellow dot indicates the direction of travel. If speed or pressure is the subject of the scene, use separate data or a solver.

## Build the everyday example assets

The [everyday asset builder](build_everyday_assets.py) creates original static, Y-up GLBs for `toilet-siphon`, `zipper-slider`, and `dishwasher-spray-arm`. It builds each setting and its mechanism, including the parts shown in section. The YAML recipes supply the cameras and motion.

From the playbook directory, run Blender with the script and pass one or more example slugs after `--`. Omit the slugs to build all three. The default destination is `examples/<slug>/assets/`. Use `--out` to place the same folder structure under a separate directory. The builder stops if a selected GLB already exists.

```powershell
& $env:ODDLAW_BLENDER -b --factory-startup --python-exit-code 1 -P asset_lab/build_everyday_assets.py -- --out build/everyday-assets dishwasher-spray-arm
```

## Compare both renderers on the same shot

```powershell
.\.venv\Scripts\python.exe quality/compare_backends.py library/geometry/elbow.yaml outlet --out build/elbow-compare
```

Use `comparison.jpg` to review the start, midpoint, and end of the normalized motion. The JSON reports silhouette intersection over union (IoU, where 1 is a perfect match), center displacement in pixels, and RGB differences within the shared region. The mask samples the background from the four corners. Inspect the original frames before relying on the metrics when the object touches a corner, shares the background color, or includes a lot of transparent glass. Use `--require-iou` for scenes with a known range of normal variation. Choose a new comparison directory for each run.
