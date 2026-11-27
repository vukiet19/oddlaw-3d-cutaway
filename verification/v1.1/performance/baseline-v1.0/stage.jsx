import React, {useLayoutEffect, useRef} from 'react';
import {Composition, cancelRender, continueRender, delayRender, registerRoot, staticFile, useCurrentFrame} from 'remotion';
import * as T from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';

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
  const camera = new T.OrthographicCamera(-1,1,1,-1,0.001,10000);
  const objects = new Map(), materials = new Map(), meshes = new Map();
  const standard = makeMaterial();
  for (const [name,v] of Object.entries(s.materials)) materials.set(name,makeMaterial(v));
  for (const [name,v] of Object.entries(s.meshes)) meshes.set(name,makeGeometry(v));
  const pick = id => materials.get(id) ?? standard;
  // Identical direct-light vectors are used in the EEVEE scene.
  for (const [pos,energy] of [[[3,5,5],2.05],[[-4,2,2],1.0],[[1,3,-4],1.2],[[0,-4,2],0.40]]) {
    const light = new T.DirectionalLight(0xffffff,energy);
    light.position.set(...pos);
    scene.add(light);
  }
  const loader = new GLTFLoader();
  for (const o of s.objects) {
    const part = new T.Group();
    if (o.mesh) {
      const g = meshes.get(o.mesh);
      const body = new T.Mesh(g,g.groups.length ? [pick(o.material),pick(o.cap)] : pick(o.material));
      part.add(body);
      const edge = new T.LineSegments(new T.EdgesGeometry(g,35),new T.LineBasicMaterial({
        color:0x172131, transparent:true, opacity:0.65 * (pick(o.material).opacity), depthWrite:false}));
      part.add(edge);
    } else if (o.asset) {
      const model = (await loader.loadAsync(staticFile(o.asset))).scene;
      if (o.material) model.traverse(child => {if (child.isMesh) child.material = pick(o.material);});
      part.add(model);
    }
    objects.set(o.id,part);
  }
  for (const o of s.objects) (o.parent ? objects.get(o.parent) : scene).add(objects.get(o.id));
  function draw(frame) {
    const c = s.cameras[frame];
    camera.position.set(...c.p);
    camera.quaternion.set(...c.q);
    camera.top = c.span / 2; camera.bottom = -camera.top;
    camera.right = camera.top * s.width / s.height; camera.left = -camera.right;
    camera.updateProjectionMatrix();
    for (const o of s.objects) {
      const part = objects.get(o.id), pose = o.poses[frame] ?? o.poses[0];
      part.position.set(...pose.p); part.quaternion.set(...pose.q); part.scale.set(...pose.s);
    }
    renderer.render(scene,camera);
  }
  return {draw,dispose() {
    scene.traverse(o => {
      o.geometry?.dispose();
      for (const m of [].concat(o.material ?? [])) m.dispose();
    });
    renderer.dispose();
  }};
}
function Shot() {
  const frame = useCurrentFrame();
  const canvas = useRef(null), stage = useRef(null), current = useRef(frame);
  current.current = frame;
  useLayoutEffect(() => {
    let mounted = true;
    const handle = delayRender('Preparing shared scene', {timeoutInMilliseconds:120000});
    (async () => {
      const res = await fetch(staticFile('compiled.json'));
      if (!res.ok) throw new Error('Could not read compiled shot: ' + res.status);
      const data = await res.json();
      if (!mounted) return;
      const scene = await makeStage(canvas.current,data);
      if (!mounted) {scene.dispose(); return;}
      stage.current = scene;
      scene.draw(current.current);
    })().then(() => continueRender(handle),e => cancelRender(e));
    return () => {mounted=false; stage.current?.dispose(); stage.current=null;};
  },[]);
  useLayoutEffect(() => {stage.current?.draw(frame);},[frame]);
  return <canvas ref={canvas} style={{width:'100%',height:'100%',display:'block'}} />;
}
function Root() {
  return <Composition id="OddLawShot" component={Shot} width={320} height={320} fps={30} durationInFrames={1}
    calculateMetadata={({props}) => ({width:props.width,height:props.height,fps:props.fps,durationInFrames:props.frames})}/>;
}
registerRoot(Root);
