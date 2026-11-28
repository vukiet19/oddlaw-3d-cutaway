// Both backends consume these exact triangles, face assignments and sampled transforms.
const fs = require('node:fs');
const path = require('node:path');
const fromRuntime = require('node:module').createRequire(path.join(process.env.NODE_PATH,'..','package.json'));
const THREE = fromRuntime('three');
const {Brush, Evaluator, SUBTRACTION} = fromRuntime('three-bvh-csg');

const vec = (v) => new THREE.Vector3(...v);
function ease(t, mode) {
  if (mode === 'ease-in') return t*t;
  if (mode === 'ease-out') return t*(2-t);
  if (mode === 'ease-in-out') return t*t*(3-2*t);
  return t;
}
function centerline(points, curve) {
  if (curve === 'catmull-rom' && points.length > 2)
    return new THREE.CatmullRomCurve3(points.map(vec), false, 'centripetal');
  const path = new THREE.CurvePath();
  for (let i = 1; i < points.length; i++)
    path.add(new THREE.LineCurve3(vec(points[i-1]), vec(points[i])));
  return path;
}
function mergeGeometries(parts) {
  const positions = [];
  const normals = [];
  const indices = [];
  let vertexOffset = 0;
  for (const g of parts) {
    const pos = g.getAttribute('position');
    const norm = g.getAttribute('normal');
    const idx = g.getIndex();
    for (let i = 0; i < pos.count; i++) {
      positions.push(pos.getX(i), pos.getY(i), pos.getZ(i));
      normals.push(norm.getX(i), norm.getY(i), norm.getZ(i));
    }
    if (idx) {
      for (let i = 0; i < idx.count; i++) indices.push(vertexOffset + idx.getX(i));
    } else {
      for (let i = 0; i < pos.count; i++) indices.push(vertexOffset + i);
    }
    vertexOffset += pos.count;
    g.dispose();
  }
  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  merged.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  merged.setIndex(indices);
  return merged;
}
function makeArrowGeometry(o) {
  const full = centerline(o.points, o.curve);
  const totalLen = Math.max(1e-5, full.getLength());
  const radius = o.radius ?? 0.035;
  const headRadius = o.head_radius ?? 2.2 * radius;
  const headLen = Math.min(totalLen * 0.88, o.head_length ?? 3.2 * radius);
  const shaftFrac = Math.max(0.02, (totalLen - headLen) / totalLen);
  let shaftCurve;
  if (o.curve === 'catmull-rom' && o.points.length > 2) {
    const sampleN = Math.max(24, 10 * (o.points.length - 1));
    const pts = [];
    for (let i = 0; i <= sampleN; i++) pts.push(full.getPointAt((i / sampleN) * shaftFrac));
    shaftCurve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  } else {
    let remaining = totalLen - headLen;
    const pts = [vec(o.points[0])];
    for (let i = 1; i < o.points.length; i++) {
      const a = vec(o.points[i - 1]), b = vec(o.points[i]);
      const seg = a.distanceTo(b);
      if (remaining <= seg && seg > 0) {
        pts.push(a.clone().lerp(b, remaining / seg));
        break;
      }
      pts.push(b);
      remaining -= seg;
    }
    if (pts.length < 2) pts.push(full.getPointAt(shaftFrac));
    shaftCurve = centerline(pts.map(p => p.toArray()), 'linear');
  }
  const radialSegs = 20;
  const tubularSegs = Math.max(24, 12 * (o.points.length - 1));
  const shaft = new THREE.TubeGeometry(shaftCurve, tubularSegs, radius, radialSegs, false);

  // Watertight start cap facing opposite the start tangent
  const startCap = new THREE.CircleGeometry(radius, radialSegs);
  const startTan = shaftCurve.getTangentAt(0).normalize();
  startCap.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), startTan.clone().negate()));
  const startPt = shaftCurve.getPointAt(0);
  startCap.translate(startPt.x, startPt.y, startPt.z);

  // Cone head from shaft end to exact tip points.at(-1)
  const basePt = full.getPointAt(shaftFrac);
  const tipPt = full.getPointAt(1);
  const axis = tipPt.clone().sub(basePt);
  const actualHeadLen = Math.max(1e-4, axis.length());
  const headDir = axis.normalize();
  const cone = new THREE.ConeGeometry(headRadius, actualHeadLen, 28, 1, false);
  cone.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), headDir));
  const midHead = basePt.clone().add(tipPt).multiplyScalar(0.5);
  cone.translate(midHead.x, midHead.y, midHead.z);

  return mergeGeometries([shaft, startCap, cone]);
}
function geometry(o) {
  switch (o.kind) {
    case 'box': return new THREE.BoxGeometry(...(o.size ?? [1, 1, 1]));
    case 'cylinder': return new THREE.CylinderGeometry(o.radius ?? 0.5, o.radius ?? 0.5, o.height ?? 1, 64);
    case 'sphere': return new THREE.SphereGeometry(o.radius ?? 0.5, 48, 32);
    case 'torus': return new THREE.TorusGeometry(o.radius ?? 0.5, o.minor_radius ?? 0.12, 20, 96).rotateX(-Math.PI / 2);
    case 'tube': {
      const path = centerline(o.points, o.curve);
      return new THREE.TubeGeometry(path, Math.max(96, 12 * (o.points.length-1)), o.radius ?? 0.07, 16, false);
    }
    case 'arrow': return makeArrowGeometry(o);
    default: throw new Error('Unsupported geometry: ' + o.kind);
  }
}
function makeMesh(o) {
  let geom = geometry(o);
  let faceGroups = [];
  if (o.cut) {
    geom.computeBoundingBox();
    const bounds = geom.boundingBox;
    const axis = o.cut.axis;
    const at = o.cut.at;
    if (!(at > bounds.min[axis] && at < bounds.max[axis]))
      throw new Error(o.id + ': cut.at must lie strictly inside local mesh bounds');
    const min = bounds.min.clone().addScalar(-1), max = bounds.max.clone().addScalar(1);
    if (o.cut.side === 'positive') min[axis] = at;
    else max[axis] = at;
    const dims = max.clone().sub(min);
    const cutter = new Brush(new THREE.BoxGeometry(dims.x, dims.y, dims.z));
    cutter.position.copy(max).add(min).multiplyScalar(0.5);
    geom.clearGroups();
    const solid = new Brush(geom);
    solid.updateMatrixWorld();
    cutter.updateMatrixWorld();
    const evaluator = new Evaluator();
    evaluator.attributes = ['position', 'normal'];
    const result = evaluator.evaluate(solid, cutter, SUBTRACTION);
    geom = result.geometry;
    // The evaluator may compact material IDs; map by the actual material identity.
    faceGroups = geom.groups.map(g => [g.start, g.count, result.material[g.materialIndex] === cutter.material ? 1 : 0]);
  }
  const array = attr => Array.from(attr.array);
  return {
    positions: array(geom.getAttribute('position')),
    normals: array(geom.getAttribute('normal')),
    indices: geom.index ? array(geom.index) : Array.from({length: geom.getAttribute('position').count}, (_, i) => i),
    groups: faceGroups
  };
}
function pathPoint(points, t) {
  const segments = points.slice(1).map((p, i) => vec(p).distanceTo(vec(points[i])));
  let remaining = t * segments.reduce((a,b) => a+b, 0);
  for (let i=0; i<segments.length; i++) {
    if (remaining <= segments[i] && segments[i] > 0)
      return vec(points[i]).lerp(vec(points[i+1]), remaining / segments[i]).toArray();
    remaining -= segments[i];
  }
  return points.at(-1);
}
const lerp3 = (a, b, t) => vec(a).lerp(vec(b ?? a), t).toArray();
function pose(o, phase, trajectory) {
  const motion = o.motion ?? {};
  const t = ease(phase, motion.easing);
  const rotation = lerp3(o.rotation ?? [0,0,0], motion.end_rotation, t).map(THREE.MathUtils.degToRad);
  return {
    p: trajectory ? trajectory.getPointAt(t).toArray() :
      motion.path ? pathPoint(motion.path, t) : lerp3(o.position ?? [0,0,0], motion.end_position, t),
    q: new THREE.Quaternion().setFromEuler(new THREE.Euler(...rotation, 'XYZ')).toArray(),
    s: lerp3(o.scale ?? [1,1,1], motion.end_scale, t)
  };
}
function compile(s, options = {}) {
  const skipMeshes = Boolean(options.skipMeshes);
  const spanFrames = Math.max(1, s.frames - 1);
  const times = Array.from({length:s.frames}, (_, i) => i / spanFrames);
  const byId = new Map(s.objects.map(o => [o.id, o]));
  function trajectoriesFor(objects) {
    return new Map(objects.flatMap(o => o.motion?.curve === 'catmull-rom' && o.motion.path
      ? [[o.id, centerline(o.motion.path, o.motion.curve)]] : []));
  }
  const trajectories = trajectoriesFor(s.objects);
  const history = (s.emitter_history ?? []).map(entry => ({
    frames:entry.frames, nodes:new Map(entry.objects.map(o => [o.id,o])), paths:trajectoriesFor(entry.objects)
  }));
  function worldAt(o, phase, nodes, paths) {
    const {p, q, s} = pose(o, phase, paths.get(o.id));
    const local = new THREE.Matrix4().compose(vec(p), new THREE.Quaternion(...q), vec(s));
    return o.parent ? worldAt(nodes.get(o.parent), phase, nodes, paths).multiply(local) : local;
  }
  function launchTransform(o, frame) {
    if (frame >= 0 || !history.length)
      return worldAt(o, Math.max(0, frame)/spanFrames, byId, trajectories);
    for (const entry of history) {
      frame += entry.frames;
      if (frame >= 0 || entry === history.at(-1))
        return worldAt(entry.nodes.get(o.id), Math.max(0,frame)/Math.max(1,entry.frames-1), entry.nodes, entry.paths);
    }
  }
  const visibleOf = (o, prior = false) => {
    let cur = o;
    while (cur) {
      const visible = prior ? (s.previous_visibility?.[cur.id] ?? cur.visible) : cur.visible;
      if (visible === false) return false;
      cur = cur.parent ? byId.get(cur.parent) : null;
    }
    return true;
  };
  const meshes = {};
  const meshIds = new Map();
  function registerMesh(signature, builder) {
    if (skipMeshes) return null;
    if (!meshIds.has(signature)) {
      const id = 'mesh' + meshIds.size;
      meshes[id] = builder();
      meshIds.set(signature, id);
    }
    return meshIds.get(signature);
  }
  const objects = [];
  for (const o of s.objects) {
    const visible = visibleOf(o);
    const before = visibleOf(o, true);
    const prior_visible = before === visible ? undefined : before;
    if (o.kind === 'stream') {
      objects.push({id: o.id, parent: o.parent, visible, prior_visible, mesh: null, material: o.material, cap: o.material,
        poses: [pose(o, 0, null)]});
      if ((!visible && !before) || skipMeshes) continue;
      const count = o.count ?? 5;
      const radius = o.radius ?? 0.055;
      const detached = o.flight_frames !== undefined;
      const cycles = detached ? spanFrames / o.flight_frames : (o.cycles ?? 1.0);
      const fade = o.fade ?? 0.10;
      const trajectory = o.curve === 'catmull-rom' && o.points.length > 2 ? centerline(o.points, o.curve) : null;
      const sphereMesh = registerMesh(JSON.stringify(['sphere', radius]), () => makeMesh({kind: 'sphere', radius}));
      for (let k = 0; k < count; k++) {
        const poses = times.map(phase => {
          const u = ((k / count + (s.stream_phases?.[o.id] ?? 0) + cycles * phase) % 1 + 1) % 1;
          let p = trajectory ? trajectory.getPointAt(u).toArray() : pathPoint(o.points, u);
          let env = 1.0;
          if (fade > 0) {
            const ramp = Math.max(0, Math.min(1, u / fade, (1 - u) / fade));
            env = Math.max(0.001, ramp * ramp * (3 - 2 * ramp));
          }
          if (detached) {
            // Each drop leaves from the nozzle's pose at emission, before the parent rotates again.
            const transform = launchTransform(o, (phase - u / cycles) * spanFrames);
            p = vec(p).applyMatrix4(transform).toArray();
            env *= transform.getMaxScaleOnAxis();
          }
          return {p, q: [0, 0, 0, 1], s: [env, env, env]};
        });
        objects.push({id: `${o.id}__p${k}`, parent: detached ? undefined : o.id, visible, prior_visible, mesh: sphereMesh,
          material: o.material, cap: o.material, poses});
      }
      continue;
    }
    function meshAt(at) {
      if (o.kind === 'glb' || o.kind === 'group') return null;
      const signature = JSON.stringify([o.kind,o.size,o.radius,o.height,o.minor_radius,o.head_length,o.head_radius,o.points,o.curve,o.cut?.axis,at,o.cut?.side]);
      return registerMesh(signature, () => makeMesh(o.cut ? {...o, cut:{...o.cut,at}} : o));
    }
    const mesh = meshAt(o.cut?.at);
    const mesh_frames = o.cut?.end_at === undefined ? undefined : times.map(t =>
      meshAt(THREE.MathUtils.lerp(o.cut.at,o.cut.end_at,ease(t,o.cut.easing))));
    const trajectory = trajectories.get(o.id);
    objects.push({id:o.id, parent:o.parent, visible, prior_visible, mesh, mesh_frames, asset:o.asset, material:o.material, cap:o.cut?.material ?? o.material,
      poses:(o.motion ? times : [0]).map(t => pose(o,t,trajectory))});
  }
  const camera = s.camera;
  const unified = s.pipeline === 'unified';
  const startOffset = vec(camera.position).sub(vec(camera.target));
  const endOffset = vec(camera.end_position ?? camera.position).sub(vec(camera.end_target ?? camera.target));
  const sphericalStart = new THREE.Spherical().setFromVector3(startOffset);
  const sphericalEnd = new THREE.Spherical().setFromVector3(endOffset);
  const deltaYaw = sphericalEnd.theta - sphericalStart.theta;
  const yaw = Math.atan2(Math.sin(deltaYaw), Math.cos(deltaYaw));
  const smooth = x => x*x*x*(x*(x*6-15)+10);
  const cameras = times.map(phase => {
    const t = unified ? smooth(phase) : ease(phase,camera.easing);
    let p = lerp3(camera.position,camera.end_position,t);
    const target = lerp3(camera.target,camera.end_target,t);
    if (unified && phase > 0 && phase < 1) {
      const radius = sphericalStart.radius * Math.pow(sphericalEnd.radius / sphericalStart.radius, t);
      const pitch = THREE.MathUtils.lerp(sphericalStart.phi, sphericalEnd.phi, t);
      p = new THREE.Vector3().setFromSphericalCoords(radius, pitch, sphericalStart.theta + yaw*t)
        .add(vec(target)).toArray();
    }
    if (vec(p).distanceToSquared(vec(target)) < 1e-10) throw new Error('Camera coincides with target');
    const matrix = new THREE.Matrix4().lookAt(vec(p),vec(target),new THREE.Vector3(0,1,0));
    return {p, ...(unified ? {target} : {}), q:new THREE.Quaternion().setFromRotationMatrix(matrix).toArray(),
      projection:camera.projection ?? 'orthographic',
      fov_y:THREE.MathUtils.lerp(camera.fov_y ?? 45,camera.end_fov_y ?? camera.fov_y ?? 45,t),
      span:THREE.MathUtils.lerp(camera.span ?? 1,camera.end_span ?? camera.span ?? 1,t)};
  });
  const reveal_weights = s.reveal_window && objects.some(o => o.prior_visible !== undefined) ? times.map(phase => {
    const [start, end] = s.reveal_window;
    return smooth(THREE.MathUtils.clamp((phase-start)/(end-start), 0, 1));
  }) : undefined;
  return {...s, meshes, objects, cameras, reveal_weights};
}
function projectCallouts(payload) {
  const {scene, callouts} = payload;
  const compiled = compile(scene, {skipMeshes: true});
  const root = new THREE.Scene();
  const groups = new Map();
  for (const o of compiled.objects) groups.set(o.id, new THREE.Group());
  for (const o of compiled.objects) (o.parent ? groups.get(o.parent) : root).add(groups.get(o.id));
  const visibility = new Map(compiled.objects.map(o => [o.id, o]));
  const perspective = (scene.camera?.projection ?? compiled.cameras[0].projection) === 'perspective';
  const camera = perspective
    ? new THREE.PerspectiveCamera(45, scene.width / scene.height, 0.01, 10000)
    : new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 10000);
  const tracks = callouts.map(c => ({text: c.text, box_at: c.box_at ?? null, frames: []}));
  const pt = new THREE.Vector3();
  const viewPt = new THREE.Vector3();
  for (let frame = 0; frame < compiled.frames; frame++) {
    const c = compiled.cameras[frame];
    camera.position.set(...c.p);
    camera.quaternion.set(...c.q);
    if (perspective) camera.fov = c.fov_y ?? scene.camera?.fov_y ?? 45;
    else {
      camera.top = c.span / 2; camera.bottom = -camera.top;
      camera.right = camera.top * scene.width / scene.height; camera.left = -camera.right;
    }
    camera.updateMatrixWorld(true);
    camera.updateProjectionMatrix();
    for (const o of compiled.objects) {
      const g = groups.get(o.id), pose = o.poses[frame] ?? o.poses[0];
      g.position.set(...pose.p); g.quaternion.set(...pose.q); g.scale.set(...pose.s);
    }
    root.updateMatrixWorld(true);
    for (let i = 0; i < callouts.length; i++) {
      const spec = callouts[i];
      const off = spec.offset ?? [0, 0, 0];
      let visible = true;
      if (typeof spec.target === 'string') {
        const obj = visibility.get(spec.target);
        const weight = compiled.reveal_weights?.[frame] ?? 1;
        visible = (weight < 0.5 ? (obj.prior_visible ?? obj.visible) : obj.visible) !== false;
        pt.set(...off).applyMatrix4(groups.get(spec.target).matrixWorld);
      } else {
        pt.set(spec.target[0] + off[0], spec.target[1] + off[1], spec.target[2] + off[2]);
      }
      viewPt.copy(pt).applyMatrix4(camera.matrixWorldInverse);
      const inFront = visible && viewPt.z < -1e-4;
      pt.project(camera);
      tracks[i].frames.push({
        px: (pt.x * 0.5 + 0.5) * scene.width,
        py: (-pt.y * 0.5 + 0.5) * scene.height,
        in_front: inFront,
      });
    }
  }
  return {tracks};
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (args[0] === '--project') {
    const payload = JSON.parse(fs.readFileSync(args[1], 'utf8').replace(/^\uFEFF/, ''));
    fs.writeFileSync(args[2], JSON.stringify(projectCallouts(payload)));
  } else {
    const [input, output] = args;
    fs.writeFileSync(output, JSON.stringify(compile(JSON.parse(fs.readFileSync(input, 'utf8').replace(/^\uFEFF/, '')))));
  }
}
module.exports = {compile, projectCallouts};
