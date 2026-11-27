// Both backends consume these exact triangles, face assignments and sampled transforms.
const fs = require('node:fs');
const path = require('node:path');
const fromRuntime = require('node:module').createRequire(path.join(process.env.NODE_PATH,'..','package.json'));
const THREE = fromRuntime('three');
const {Brush, Evaluator, SUBTRACTION} = fromRuntime('three-bvh-csg');

const vec = (v) => new THREE.Vector3(...v);
function geometry(o) {
  switch (o.kind) {
    case 'box': return new THREE.BoxGeometry(...(o.size ?? [1, 1, 1]));
    case 'cylinder': return new THREE.CylinderGeometry(o.radius ?? 0.5, o.radius ?? 0.5, o.height ?? 1, 64);
    case 'sphere': return new THREE.SphereGeometry(o.radius ?? 0.5, 48, 32);
    case 'torus': return new THREE.TorusGeometry(o.radius ?? 0.5, o.minor_radius ?? 0.12, 20, 96).rotateX(-Math.PI / 2);
    case 'tube': {
      // Piecewise straight centerline: the on-screen path and a tracer share all waypoints.
      const path = new THREE.CurvePath();
      for (let i = 1; i < o.points.length; i++) path.add(new THREE.LineCurve3(vec(o.points[i-1]), vec(o.points[i])));
      return new THREE.TubeGeometry(path, Math.max(96, 12 * path.curves.length), o.radius ?? 0.07, 16, false);
    }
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
function pose(o, t) {
  const motion = o.motion ?? {};
  const rotation = lerp3(o.rotation ?? [0,0,0], motion.end_rotation, t).map(THREE.MathUtils.degToRad);
  return {
    p: motion.path ? pathPoint(motion.path, t) : lerp3(o.position ?? [0,0,0], motion.end_position, t),
    q: new THREE.Quaternion().setFromEuler(new THREE.Euler(...rotation, 'XYZ')).toArray(),
    s: lerp3(o.scale ?? [1,1,1], motion.end_scale, t)
  };
}
function compile(s) {
  const times = Array.from({length:s.frames}, (_, i) => i / Math.max(1, s.frames-1));
  const meshes = {};
  const meshIds = new Map();
  const objects = s.objects.map(o => {
    let mesh = null;
    if (o.kind !== 'glb' && o.kind !== 'group') {
      const signature = JSON.stringify([o.kind,o.size,o.radius,o.height,o.minor_radius,o.points,o.cut?.axis,o.cut?.at,o.cut?.side]);
      if (!meshIds.has(signature)) {
        const id = 'mesh' + meshIds.size;
        meshes[id] = makeMesh(o);
        meshIds.set(signature, id);
      }
      mesh = meshIds.get(signature);
    }
    return {id:o.id, parent:o.parent, mesh, asset:o.asset, material:o.material, cap:o.cut?.material ?? o.material,
      poses:(o.motion ? times : [0]).map(t => pose(o,t))};
  });
  const camera = s.camera;
  const cameras = times.map(t => {
    const p = lerp3(camera.position,camera.end_position,t);
    const target = lerp3(camera.target,camera.end_target,t);
    if (vec(p).distanceToSquared(vec(target)) < 1e-10) throw new Error('Camera coincides with target');
    const matrix = new THREE.Matrix4().lookAt(vec(p),vec(target),new THREE.Vector3(0,1,0));
    return {p, q:new THREE.Quaternion().setFromRotationMatrix(matrix).toArray(),
      span:THREE.MathUtils.lerp(camera.span,camera.end_span ?? camera.span,t)};
  });
  return {...s, meshes, objects, cameras};
}
const [input, output] = process.argv.slice(2);
fs.writeFileSync(output, JSON.stringify(compile(JSON.parse(fs.readFileSync(input,'utf8').replace(/^\uFEFF/,'')))));
