import React, {useLayoutEffect, useRef} from 'react';
import {Composition, cancelRender, continueRender, delayRender, registerRoot, staticFile, useCurrentFrame} from 'remotion';
import * as T from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {technicalLook} from './technical-look.jsx';

const fallback = {color:'#afbbc9'};
function makeMaterial(m = fallback) {
  const opacity = m.opacity ?? 1;
  return new T.MeshStandardMaterial({color:m.color, metalness:m.metalness ?? 0.05,
    roughness:m.roughness ?? 0.65, opacity, transparent:opacity < 1, depthWrite:opacity === 1,
    side:T.DoubleSide});
}
function makeGeometry(mesh) {
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(mesh.positions,3));
  geometry.setAttribute('normal', new T.Float32BufferAttribute(mesh.normals,3));
  geometry.setIndex(mesh.indices);
  for (const group of mesh.groups) geometry.addGroup(...group);
  return geometry;
}
async function makeStage(canvas, s) {
  const renderer = new T.WebGLRenderer({canvas, antialias:true, preserveDrawingBuffer:true});
  renderer.setSize(s.width,s.height,false);
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.NoToneMapping;
  const scene = new T.Scene();
  scene.background = new T.Color(s.background);
  const look = s.look;
  const perspective = (s.camera?.projection ?? s.cameras[0].projection) === 'perspective';
  const camera = perspective
    ? new T.PerspectiveCamera(45,s.width/s.height,0.001,10000)
    : new T.OrthographicCamera(-1,1,1,-1,0.001,10000);
  const effect = look && (look.ao || look.outline_px !== 0)
    ? technicalLook(renderer,scene,camera,s.width,s.height,look) : null;
  renderer.shadowMap.enabled = Boolean(look?.shadows);
  renderer.shadowMap.type = T.PCFShadowMap;
  const objects = new Map(), materials = new Map(), meshes = new Map();
  const standard = makeMaterial();
  for (const [name,v] of Object.entries(s.materials)) materials.set(name,makeMaterial(v));
  for (const [name,v] of Object.entries(s.meshes)) meshes.set(name,makeGeometry(v));
  const pick = id => materials.get(id) ?? standard;
  // Identical direct-light vectors are used in the EEVEE scene.
  let key;
  for (const [pos,energy] of [[[3,5,5],2.05],[[-4,2,2],1.0],[[1,3,-4],1.2],[[0,-4,2],0.40]]) {
    const light = new T.DirectionalLight(0xffffff,energy);
    light.position.set(...pos);
    scene.add(light);
    if (!key) {
      key=light; key.castShadow=renderer.shadowMap.enabled;
      key.shadow.mapSize.set(2048,2048);
      scene.add(key.target);
    }
  }
  const loader = new GLTFLoader();
  const entries = new Map();
  for (const o of s.objects) {
    const part = new T.Group();
    part.visible = o.visible !== false;
    let body = null;
    let edge = null;
    if (o.mesh) {
      const g = meshes.get(o.mesh);
      const baseMat = pick(o.material);
      body = new T.Mesh(g,g.groups.length ? [baseMat,pick(o.cap)] : baseMat);
      part.add(body);
      const needsEdge = !look || (look.outline_px !== 0 && baseMat.transparent && baseMat.opacity < 0.99);
      if (needsEdge) {
        edge = new T.LineSegments(new T.EdgesGeometry(g,35),new T.LineBasicMaterial({
          color: look ? new T.Color(look.outline_color ?? '#172131') : 0x172131,
          transparent:true,
          opacity:(look ? 0.45 : 0.65) * baseMat.opacity,
          depthWrite:false,
        }));
        part.add(edge);
      }
    } else if (o.asset) {
      const model = (await loader.loadAsync(staticFile(o.asset))).scene;
      if (o.material) model.traverse(child => {if (child.isMesh) child.material = pick(o.material);});
      part.add(model);
    }
    objects.set(o.id,part);
    entries.set(o.id, {part, body, edge});
  }
  for (const o of s.objects) (o.parent ? objects.get(o.parent) : scene).add(objects.get(o.id));
  if (key.castShadow) scene.traverse(part => {
    if (part.isMesh) {
      part.castShadow = [].concat(part.material).every(m => !m.transparent || m.opacity >= 1);
      part.receiveShadow = true;
    }
  });
  const center = new T.Vector3(), sphere = new T.Sphere(), bounds = new T.Box3();
  const viewBounds = new T.Box3(), meshBounds = new T.Box3();
  const keyDir = key.position.clone().normalize();
  const legacyEdges = new Map();
  function isHierarchyVisible(obj) {
    let cur = obj;
    while (cur) {
      if (!cur.visible) return false;
      cur = cur.parent;
    }
    return true;
  }
  function draw(frame) {
    const c = s.cameras[frame];
    camera.position.set(...c.p);
    camera.quaternion.set(...c.q);
    if (perspective) camera.fov = c.fov_y ?? s.camera?.fov_y ?? 45;
    else {
      camera.top = c.span / 2; camera.bottom = -camera.top;
      camera.right = camera.top * s.width / s.height; camera.left = -camera.right;
    }
    for (const o of s.objects) {
      const {part, body, edge} = entries.get(o.id);
      const pose = o.poses[frame] ?? o.poses[0];
      part.visible = o.visible !== false;
      part.position.set(...pose.p); part.quaternion.set(...pose.q); part.scale.set(...pose.s);
      if (o.mesh_frames) {
        const mesh = meshes.get(o.mesh_frames[frame]);
        if (body && body.geometry !== mesh) {
          body.geometry=mesh;
          if (edge) {
            if (!legacyEdges.has(mesh)) legacyEdges.set(mesh,new T.EdgesGeometry(mesh,35));
            edge.geometry=legacyEdges.get(mesh);
          }
        }
      }
    }
    if (key.castShadow || effect) {
      scene.updateMatrixWorld(true);
      bounds.makeEmpty();
      scene.traverse(node => {
        if (node.isMesh && node.geometry && isHierarchyVisible(node)) {
          if (!node.geometry.boundingBox) node.geometry.computeBoundingBox();
          meshBounds.copy(node.geometry.boundingBox).applyMatrix4(node.matrixWorld);
          bounds.union(meshBounds);
        }
      });
    }
    if (effect && !bounds.isEmpty()) {
      // A CAD-style 0.001..10000 frustum quantises view-depth derivatives on
      // smooth faces. Fit the near/far clip distances to the whole stage.
      camera.updateMatrixWorld(true);
      viewBounds.copy(bounds).applyMatrix4(camera.matrixWorldInverse);
      camera.near = Math.max(0.001, -viewBounds.max.z * 0.8);
      camera.far = Math.max(camera.near + 0.01, -viewBounds.min.z * 1.2);
    }
    camera.updateProjectionMatrix();
    if (key.castShadow && !bounds.isEmpty()) {
      bounds.getBoundingSphere(sphere);
      const r = Math.max(sphere.radius*1.04,0.01);
      center.copy(sphere.center);
      key.target.position.copy(center);
      key.position.copy(center).addScaledVector(keyDir,2*r);
      Object.assign(key.shadow.camera,{left:-r,right:r,top:r,bottom:-r,near:r*0.1,far:3.5*r});
      key.shadow.camera.updateProjectionMatrix();
      // Offset by two shadow texels to keep sloping cap faces from shadowing
      // themselves. The offset scales with the fitted studio, in world units.
      const shadowTexel = (2*r) / key.shadow.mapSize.x;
      key.shadow.normalBias = 2*shadowTexel;
      key.shadow.bias = -0.00045;
    }
    if (effect) effect.draw(); else renderer.render(scene,camera);
  }
  return {draw,dispose() {
    effect?.dispose();
    scene.traverse(o => {
      o.geometry?.dispose();
      for (const m of [].concat(o.material ?? [])) m.dispose();
    });
    for (const g of meshes.values()) g.dispose();
    for (const e of legacyEdges.values()) e.dispose();
    renderer.dispose();
  }};
}
function Shot({shotDir = ''}) {
  const frame = useCurrentFrame();
  const canvas = useRef(null), stage = useRef(null), current = useRef(frame);
  current.current = frame;
  useLayoutEffect(() => {
    let mounted = true;
    const handle = delayRender('Preparing shared scene', {timeoutInMilliseconds:120000});
    (async () => {
      const res = await fetch(staticFile(shotDir + 'compiled.json'));
      if (!res.ok) throw new Error('Could not read compiled shot: ' + res.status);
      const data = await res.json();
      for (const object of data.objects) {
        if (object.asset) object.asset = shotDir + object.asset;
      }
      if (!mounted) return;
      const scene = await makeStage(canvas.current,data);
      if (!mounted) {scene.dispose(); return;}
      stage.current = scene;
      scene.draw(current.current);
    })().then(() => continueRender(handle),e => cancelRender(e));
    return () => {mounted=false; stage.current?.dispose(); stage.current=null;};
  },[shotDir]);
  useLayoutEffect(() => {stage.current?.draw(frame);},[frame]);
  return <canvas ref={canvas} style={{width:'100%',height:'100%',display:'block'}} />;
}
function Root() {
  return <Composition id="OddLawShot" component={Shot} width={320} height={320} fps={30} durationInFrames={1}
    calculateMetadata={({props}) => ({width:props.width,height:props.height,fps:props.fps,durationInFrames:props.frames})}/>;
}
registerRoot(Root);
