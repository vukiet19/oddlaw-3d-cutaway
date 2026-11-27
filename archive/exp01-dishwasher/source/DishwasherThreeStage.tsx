import React, { useLayoutEffect, useRef } from "react";
import * as THREE from "three";
import { LineSegments2 } from "three/examples/jsm/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/examples/jsm/lines/LineSegmentsGeometry.js";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";

const WIDTH = 1080;
const HEIGHT = 1920;

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp01((x - edge0) / Math.max(0.0001, edge1 - edge0));
  return t * t * (3 - 2 * t);
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function getCameraPoseForTime(timeSec: number): {
  pos: [number, number, number];
  target: [number, number, number];
  fov: number;
} {
  // Beat 1 (0 -> 3.38s): 3/4 cutaway overview showing upper/lower racks + translucent resin & pump bay
  // Beat 2 (3.38 -> 6.94s): push in toward under-tub pump, supply pipe, and spinning lower spray arm (like dish_074.png)
  // Beat 3 (6.94 -> 11.03s): pull back to frame the full sump filter -> pump -> spray arm recirculation loop
  const t12 = smoothstep(3.1, 4.2, timeSec);
  const t23 = smoothstep(6.7, 7.8, timeSec);

  // Slow subtle orbit for 3D parallax
  const swayX = Math.sin(timeSec * 0.55) * 0.18;

  const p1: [number, number, number] = [2.35, 0.72, 6.85];
  const p2: [number, number, number] = [1.55, -0.15, 5.15];
  const p3: [number, number, number] = [1.95, -0.35, 6.15];

  const l1: [number, number, number] = [0.0, -0.15, 0.0];
  const l2: [number, number, number] = [-0.05, -0.42, 0.05];
  const l3: [number, number, number] = [0.0, -0.78, 0.0];

  const pos12: [number, number, number] = [
    lerp(p1[0], p2[0], t12),
    lerp(p1[1], p2[1], t12),
    lerp(p1[2], p2[2], t12),
  ];
  const pos: [number, number, number] = [
    lerp(pos12[0], p3[0], t23) + swayX,
    lerp(pos12[1], p3[1], t23),
    lerp(pos12[2], p3[2], t23),
  ];

  const tar12: [number, number, number] = [
    lerp(l1[0], l2[0], t12),
    lerp(l1[1], l2[1], t12),
    lerp(l1[2], l2[2], t12),
  ];
  const target: [number, number, number] = [
    lerp(tar12[0], l3[0], t23),
    lerp(tar12[1], l3[1], t23),
    lerp(tar12[2], l3[2], t23),
  ];

  return { pos, target, fov: 36 };
}

export function project3DToScreen(
  worldPt: [number, number, number],
  timeSec: number
): { x: number; y: number } {
  const pose = getCameraPoseForTime(timeSec);
  const cam = new THREE.PerspectiveCamera(pose.fov, WIDTH / HEIGHT, 0.1, 100);
  cam.position.set(pose.pos[0], pose.pos[1], pose.pos[2]);
  cam.lookAt(pose.target[0], pose.target[1], pose.target[2]);
  cam.updateMatrixWorld(true);
  cam.updateProjectionMatrix();

  const v = new THREE.Vector3(worldPt[0], worldPt[1], worldPt[2]);
  v.project(cam);
  return {
    x: (v.x * 0.5 + 0.5) * WIDTH,
    y: (-v.y * 0.5 + 0.5) * HEIGHT,
  };
}

function addOutlinedMesh(
  parent: THREE.Object3D,
  geometry: THREE.BufferGeometry,
  options: {
    color: number | string;
    opacity?: number;
    roughness?: number;
    metalness?: number;
    edgeThreshold?: number;
    lineWidth?: number;
    outlineScale?: number;
    position?: [number, number, number];
    rotation?: [number, number, number];
    castShadow?: boolean;
    receiveShadow?: boolean;
  }
): THREE.Group {
  const group = new THREE.Group();
  if (options.position) group.position.set(...options.position);
  if (options.rotation) group.rotation.set(...options.rotation);

  const opacity = options.opacity ?? 1.0;
  const mat = new THREE.MeshStandardMaterial({
    color: options.color,
    roughness: options.roughness ?? 0.82,
    metalness: options.metalness ?? 0.08,
    transparent: opacity < 1.0,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: opacity >= 0.65,
  });

  const mesh = new THREE.Mesh(geometry, mat);
  mesh.castShadow = options.castShadow ?? (opacity >= 0.8);
  mesh.receiveShadow = options.receiveShadow ?? true;
  group.add(mesh);

  // Backface silhouette outline for curved surfaces (Hat Dau Tri Thuc toon contour)
  const outlineScale = options.outlineScale ?? (opacity >= 0.85 ? 1.022 : 0);
  if (outlineScale > 1.0) {
    const hullMat = new THREE.MeshBasicMaterial({
      color: 0x181a1f,
      side: THREE.BackSide,
    });
    const hull = new THREE.Mesh(geometry, hullMat);
    hull.scale.set(outlineScale, outlineScale, outlineScale);
    group.add(hull);
  }

  // Sharp crease & cutaway section borders using fat screen-space LineSegments2
  const lineWidth = options.lineWidth ?? 2.3;
  if (lineWidth > 0) {
    const edges = new THREE.EdgesGeometry(geometry, options.edgeThreshold ?? 20);
    const lineGeom = new LineSegmentsGeometry().fromEdgesGeometry(edges);
    const lineMat = new LineMaterial({
      color: 0x181a1f,
      linewidth: lineWidth,
      resolution: new THREE.Vector2(WIDTH, HEIGHT),
      transparent: opacity < 1.0,
      opacity: Math.min(1.0, opacity + 0.35),
    });
    const lines = new LineSegments2(lineGeom, lineMat);
    group.add(lines);
  }

  parent.add(group);
  return group;
}

interface SceneBundle {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  frontCoverGroup: THREE.Group;
  lowerSprayArm: THREE.Group;
  upperSprayArm: THREE.Group;
  pumpImpeller: THREE.Group;
  supplyCurve: THREE.CatmullRomCurve3;
  returnCurve: THREE.CatmullRomCurve3;
  supplyDots: THREE.Mesh[];
  returnDots: THREE.Mesh[];
  sprayDroplets: {
    mesh: THREE.Mesh;
    armIndex: number;
    nozzleX: number;
    nozzleZ: number;
    phase: number;
    speed: number;
    spreadX: number;
    spreadZ: number;
  }[];
  stainBlobs: THREE.Mesh[];
  waterPoolMesh: THREE.Mesh;
}

function buildDishwasherScene(canvas: HTMLCanvasElement): SceneBundle {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
  });
  renderer.setSize(WIDTH, HEIGHT, false);
  renderer.setPixelRatio(1);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.NoToneMapping;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#DCD3C0");

  const camera = new THREE.PerspectiveCamera(36, WIDTH / HEIGHT, 0.1, 100);

  // Soft warm illustration lighting (flat-to-soft cel look like Hat Dau Tri Thuc)
  const hemi = new THREE.HemisphereLight("#FFFDF7", "#9E8C76", 1.55);
  hemi.position.set(0, 8, 4);
  scene.add(hemi);

  const dirLight = new THREE.DirectionalLight("#FFF8EB", 1.15);
  dirLight.position.set(4.5, 7.5, 6.5);
  dirLight.castShadow = true;
  dirLight.shadow.mapSize.width = 1024;
  dirLight.shadow.mapSize.height = 1024;
  dirLight.shadow.camera.near = 1;
  dirLight.shadow.camera.far = 22;
  const d = 4.5;
  dirLight.shadow.camera.left = -d;
  dirLight.shadow.camera.right = d;
  dirLight.shadow.camera.top = d;
  dirLight.shadow.camera.bottom = -d;
  dirLight.shadow.bias = -0.001;
  scene.add(dirLight);

  const fillLight = new THREE.DirectionalLight("#CBE8FF", 0.45);
  fillLight.position.set(-4, 2, 5);
  scene.add(fillLight);

  // ---------------------------------------------------------------------------
  // LAYER 1: ROOM STAGE BOX (Cream tiled kitchen wall + wood floor)
  // ---------------------------------------------------------------------------
  const roomGroup = new THREE.Group();
  scene.add(roomGroup);

  const backWallMat = new THREE.MeshStandardMaterial({
    color: "#E6DEC8",
    roughness: 0.92,
  });
  const backWall = new THREE.Mesh(new THREE.PlaneGeometry(14, 18), backWallMat);
  backWall.position.set(0, 1.0, -2.15);
  backWall.receiveShadow = true;
  roomGroup.add(backWall);

  // Procedural tile grid lines on back wall
  const gridMat = new THREE.LineBasicMaterial({
    color: "#C5BBA4",
    transparent: true,
    opacity: 0.65,
  });
  const tilePts: THREE.Vector3[] = [];
  for (let x = -6; x <= 6; x += 0.85) {
    tilePts.push(new THREE.Vector3(x, -6, -2.13), new THREE.Vector3(x, 8, -2.13));
  }
  for (let y = -5; y <= 7; y += 0.85) {
    tilePts.push(new THREE.Vector3(-6, y, -2.13), new THREE.Vector3(6, y, -2.13));
  }
  const tileGrid = new THREE.LineSegments(
    new THREE.BufferGeometry().setFromPoints(tilePts),
    gridMat
  );
  roomGroup.add(tileGrid);

  // Wooden floor & lower kitchen plinth
  addOutlinedMesh(roomGroup, new THREE.BoxGeometry(12, 2.2, 6.5), {
    color: "#8E6D52",
    position: [0, -3.45, -0.2],
    lineWidth: 2.0,
    outlineScale: 0,
  });

  // Kitchen countertop slab above dishwasher
  addOutlinedMesh(roomGroup, new THREE.BoxGeometry(4.3, 0.22, 2.65), {
    color: "#C8C1B4",
    position: [0, 1.98, -0.15],
    lineWidth: 2.6,
    outlineScale: 1.01,
  });

  // ---------------------------------------------------------------------------
  // LAYER 2: DISHWASHER CUTAWAY SHELL (Thick walls + front cross-section rim)
  // ---------------------------------------------------------------------------
  const shellGroup = new THREE.Group();
  scene.add(shellGroup);

  // Back, Left, Right, Top cabinet walls & Tub floor divider
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(2.74, 4.15, 0.14), {
    color: "#7C8591",
    position: [0, -0.22, -1.25],
    lineWidth: 2.4,
    outlineScale: 0,
  });
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(0.16, 4.15, 2.35), {
    color: "#8A93A0",
    position: [-1.36, -0.22, -0.15],
    lineWidth: 2.5,
    outlineScale: 0,
  });
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(0.16, 4.15, 2.35), {
    color: "#737C88",
    position: [1.36, -0.22, -0.15],
    lineWidth: 2.5,
    outlineScale: 0,
  });
  // Sloped tub floor separating wash chamber (above) from pump/resin bay (below)
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(2.6, 0.14, 2.28), {
    color: "#9AA3AE",
    position: [0, -0.82, -0.15],
    lineWidth: 2.6,
    outlineScale: 0,
  });
  // Base plate at very bottom of machine
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(2.8, 0.14, 2.38), {
    color: "#57606A",
    position: [0, -2.28, -0.15],
    lineWidth: 2.5,
    outlineScale: 0,
  });

  // Semi-transparent grey enclosure covering the under-tub bay (verify_dish_045.png)
  addOutlinedMesh(shellGroup, new THREE.BoxGeometry(2.58, 1.32, 0.08), {
    color: "#94A3B8",
    opacity: 0.24,
    position: [0, -1.55, 0.96],
    lineWidth: 2.0,
    outlineScale: 0,
  });

  // Front Door / Shell that peels open during Beat 1 (0.0s -> 1.3s)
  const frontCoverGroup = new THREE.Group();
  scene.add(frontCoverGroup);
  addOutlinedMesh(frontCoverGroup, new THREE.BoxGeometry(2.84, 2.68, 0.14), {
    color: "#B4BCC6",
    opacity: 0.88,
    position: [0, 0.52, 1.05],
    lineWidth: 2.8,
    outlineScale: 0,
  });
  // Door handle bar
  addOutlinedMesh(frontCoverGroup, new THREE.BoxGeometry(1.7, 0.12, 0.12), {
    color: "#525B66",
    position: [0, 1.52, 1.16],
    lineWidth: 2.2,
    outlineScale: 0,
  });

  // Cyan water pool resting on the wash tub floor (verify_dish_074.png & dish_100.png)
  const waterPoolGeom = new THREE.BoxGeometry(2.52, 0.18, 2.18);
  const waterPoolMat = new THREE.MeshStandardMaterial({
    color: "#4EB8E5",
    roughness: 0.25,
    metalness: 0.05,
    transparent: true,
    opacity: 0.66,
  });
  const waterPoolMesh = new THREE.Mesh(waterPoolGeom, waterPoolMat);
  waterPoolMesh.position.set(0, -0.68, -0.15);
  scene.add(waterPoolMesh);

  // ---------------------------------------------------------------------------
  // LAYER 3: UNDER-TUB MECHANISM (Pump, Sump Filter, Resin Bead Box, Pipes)
  // ---------------------------------------------------------------------------
  const underTubGroup = new THREE.Group();
  scene.add(underTubGroup);

  // 3A. Sump Filter Cylinder & Mesh Basin (center-left under tub floor)
  addOutlinedMesh(
    underTubGroup,
    new THREE.CylinderGeometry(0.28, 0.24, 0.42, 24),
    {
      color: "#6C7682",
      position: [-0.15, -0.98, 0.05],
      lineWidth: 2.2,
      outlineScale: 1.03,
    }
  );
  // Filter top strainer ring visible in tub floor
  addOutlinedMesh(
    underTubGroup,
    new THREE.CylinderGeometry(0.36, 0.3, 0.08, 24),
    {
      color: "#525A65",
      position: [-0.15, -0.73, 0.05],
      lineWidth: 2.2,
      outlineScale: 1.02,
    }
  );

  // 3B. Circulation Wash Pump Motor (verify_dish_052.png: dark grey cap + ribbed grey cylinder + feet)
  const pumpX = -0.68;
  const pumpY = -1.62;
  const pumpZ = 0.05;
  addOutlinedMesh(
    underTubGroup,
    new THREE.CylinderGeometry(0.34, 0.34, 0.72, 28),
    {
      color: "#8C95A0",
      position: [pumpX, pumpY, pumpZ],
      rotation: [0, 0, Math.PI / 2],
      lineWidth: 2.4,
      outlineScale: 1.03,
    }
  );
  // Dark end-cap housing on left of motor (verify_dish_052.png)
  addOutlinedMesh(
    underTubGroup,
    new THREE.CylinderGeometry(0.37, 0.37, 0.34, 28),
    {
      color: "#3A414A",
      position: [pumpX - 0.46, pumpY, pumpZ],
      rotation: [0, 0, Math.PI / 2],
      lineWidth: 2.5,
      outlineScale: 1.03,
    }
  );
  // Decorative cooling ribs on pump motor
  for (let r = -0.22; r <= 0.22; r += 0.14) {
    addOutlinedMesh(
      underTubGroup,
      new THREE.TorusGeometry(0.345, 0.016, 10, 28),
      {
        color: "#4A525D",
        position: [pumpX + r, pumpY, pumpZ],
        rotation: [0, Math.PI / 2, 0],
        lineWidth: 0,
        outlineScale: 0,
      }
    );
  }
  // Pump mounting feet
  addOutlinedMesh(underTubGroup, new THREE.BoxGeometry(0.18, 0.25, 0.55), {
    color: "#3A414A",
    position: [pumpX - 0.15, pumpY - 0.38, pumpZ],
    lineWidth: 2.0,
    outlineScale: 0,
  });
  addOutlinedMesh(underTubGroup, new THREE.BoxGeometry(0.18, 0.25, 0.55), {
    color: "#3A414A",
    position: [pumpX + 0.22, pumpY - 0.38, pumpZ],
    lineWidth: 2.0,
    outlineScale: 0,
  });

  // Spinning pump impeller blades visible through translucent volute window
  const pumpImpeller = new THREE.Group();
  pumpImpeller.position.set(pumpX + 0.38, pumpY, pumpZ + 0.08);
  underTubGroup.add(pumpImpeller);
  for (let b = 0; b < 4; b++) {
    addOutlinedMesh(pumpImpeller, new THREE.BoxGeometry(0.06, 0.42, 0.06), {
      color: "#38BDF8",
      rotation: [0, 0, (b * Math.PI) / 4],
      lineWidth: 1.5,
      outlineScale: 0,
    });
  }

  // 3C. Translucent Water Softener Box filled with Orange Resin Spheres (verify_dish_045.png & dish_100.png)
  const resinBoxPos: [number, number, number] = [0.64, -1.68, 0.18];
  addOutlinedMesh(underTubGroup, new THREE.BoxGeometry(1.02, 0.72, 0.78), {
    color: "#CBD5E1",
    opacity: 0.32,
    position: resinBoxPos,
    lineWidth: 2.4,
    outlineScale: 0,
  });
  const beadGeom = new THREE.SphereGeometry(0.068, 12, 12);
  const beadMat = new THREE.MeshStandardMaterial({
    color: "#EAA13A",
    roughness: 0.55,
  });
  const beadHullMat = new THREE.MeshBasicMaterial({
    color: "#5C3A0E",
    side: THREE.BackSide,
  });
  for (let ix = 0; ix < 6; ix++) {
    for (let iy = 0; iy < 3; iy++) {
      for (let iz = 0; iz < 3; iz++) {
        const bx = resinBoxPos[0] - 0.38 + ix * 0.15;
        const by = resinBoxPos[1] - 0.2 + iy * 0.15;
        const bz = resinBoxPos[2] - 0.18 + iz * 0.17;
        const bead = new THREE.Mesh(beadGeom, beadMat);
        bead.position.set(bx, by, bz);
        underTubGroup.add(bead);
        const bh = new THREE.Mesh(beadGeom, beadHullMat);
        bh.position.set(bx, by, bz);
        bh.scale.setScalar(1.12);
        underTubGroup.add(bh);
      }
    }
  }

  // 3D. Supply Pipe (Pump -> Lower Spray Arm Hub) & Return Pipe (Sump Filter -> Pump)
  const supplyCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(pumpX + 0.35, pumpY + 0.05, pumpZ),
    new THREE.Vector3(-0.18, -1.52, -0.25),
    new THREE.Vector3(0.0, -1.12, -0.18),
    new THREE.Vector3(0.0, -0.45, -0.05),
  ]);
  addOutlinedMesh(
    underTubGroup,
    new THREE.TubeGeometry(supplyCurve, 36, 0.095, 16, false),
    {
      color: "#E2E8F0",
      opacity: 0.58,
      lineWidth: 1.8,
      outlineScale: 1.06,
    }
  );

  const returnCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-0.15, -0.78, 0.05),
    new THREE.Vector3(-0.18, -1.25, 0.12),
    new THREE.Vector3(-0.42, -1.42, 0.12),
    new THREE.Vector3(pumpX - 0.05, pumpY + 0.08, pumpZ + 0.05),
  ]);
  addOutlinedMesh(
    underTubGroup,
    new THREE.TubeGeometry(returnCurve, 32, 0.088, 16, false),
    {
      color: "#7DD3FC",
      opacity: 0.52,
      lineWidth: 1.6,
      outlineScale: 1.06,
    }
  );

  // Back-wall vertical riser pipe feeding the upper spray arm
  const upperRiserCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.0, -1.15, -0.22),
    new THREE.Vector3(0.0, -0.85, -1.08),
    new THREE.Vector3(0.0, 0.65, -1.08),
    new THREE.Vector3(0.0, 0.72, -0.1),
  ]);
  addOutlinedMesh(
    underTubGroup,
    new THREE.TubeGeometry(upperRiserCurve, 36, 0.07, 14, false),
    {
      color: "#CBD5E1",
      opacity: 0.75,
      lineWidth: 1.6,
      outlineScale: 1.05,
    }
  );

  // ---------------------------------------------------------------------------
  // LAYER 4: WIRE RACKS, PLATES, STAINS & SPINNING SPRAY ARMS (verify_dish_074.png)
  // ---------------------------------------------------------------------------
  const buildWireRack = (rackY: number) => {
    const rg = new THREE.Group();
    rg.position.set(0, rackY, -0.05);
    scene.add(rg);

    // Front, back, left, right frame bars
    addOutlinedMesh(rg, new THREE.BoxGeometry(2.34, 0.065, 0.065), {
      color: "#707882",
      position: [0, 0, 0.85],
      lineWidth: 1.8,
      outlineScale: 0,
    });
    addOutlinedMesh(rg, new THREE.BoxGeometry(2.34, 0.065, 0.065), {
      color: "#707882",
      position: [0, 0.24, 0.85],
      lineWidth: 1.8,
      outlineScale: 0,
    });
    addOutlinedMesh(rg, new THREE.BoxGeometry(2.34, 0.065, 0.065), {
      color: "#707882",
      position: [0, 0, -0.85],
      lineWidth: 1.8,
      outlineScale: 0,
    });
    addOutlinedMesh(rg, new THREE.BoxGeometry(0.065, 0.065, 1.74), {
      color: "#707882",
      position: [-1.14, 0, 0],
      lineWidth: 1.8,
      outlineScale: 0,
    });
    addOutlinedMesh(rg, new THREE.BoxGeometry(0.065, 0.065, 1.74), {
      color: "#707882",
      position: [1.14, 0, 0],
      lineWidth: 1.8,
      outlineScale: 0,
    });
    // Vertical corner posts
    for (const cx of [-1.14, 1.14]) {
      for (const cz of [-0.85, 0.85]) {
        addOutlinedMesh(rg, new THREE.BoxGeometry(0.065, 0.28, 0.065), {
          color: "#707882",
          position: [cx, 0.12, cz],
          lineWidth: 1.6,
          outlineScale: 0,
        });
      }
    }
    // Caster wheels on side rails (verify_dish_045.png & dish_074.png)
    for (const wz of [-0.55, 0.55]) {
      addOutlinedMesh(rg, new THREE.CylinderGeometry(0.11, 0.11, 0.08, 18), {
        color: "#2C323B",
        position: [-1.18, -0.06, wz],
        rotation: [0, 0, Math.PI / 2],
        lineWidth: 2.0,
        outlineScale: 1.04,
      });
      addOutlinedMesh(rg, new THREE.CylinderGeometry(0.11, 0.11, 0.08, 18), {
        color: "#2C323B",
        position: [1.18, -0.06, wz],
        rotation: [0, 0, Math.PI / 2],
        lineWidth: 2.0,
        outlineScale: 1.04,
      });
    }
    return rg;
  };

  const lowerRack = buildWireRack(-0.12);
  const upperRack = buildWireRack(1.02);

  // Ceramic Plates in Lower & Upper Racks + Mustard-Yellow Stain Blobs (verify_dish_005.png)
  const stainBlobs: THREE.Mesh[] = [];
  const plateGeom = new THREE.CylinderGeometry(0.54, 0.44, 0.07, 32);
  const lowerPlateXs = [-0.72, -0.36, 0.02, 0.4, 0.78];
  lowerPlateXs.forEach((px, idx) => {
    const pg = addOutlinedMesh(lowerRack, plateGeom, {
      color: "#F3EFE6",
      position: [px, 0.42, 0.05],
      rotation: [0.12, 0.22, Math.PI / 2 - 0.14],
      lineWidth: 2.2,
      outlineScale: 1.03,
    });

    // Attach 3-4 yellow stain blobs to the front-facing plates
    if (idx >= 1 && idx <= 3) {
      const stainOffsets: [number, number, number][] = [
        [0.045, 0.06, 0.08],
        [0.048, -0.08, 0.14],
        [0.048, 0.14, -0.06],
        [0.046, -0.04, -0.11],
      ];
      stainOffsets.forEach(([sy, sx, sz], sIdx) => {
        const rad = 0.095 - sIdx * 0.012;
        const sg = new THREE.SphereGeometry(rad, 16, 16);
        const sm = new THREE.MeshStandardMaterial({
          color: "#D9A73A",
          roughness: 0.7,
        });
        const blob = new THREE.Mesh(sg, sm);
        blob.position.set(sx, sy, sz);
        blob.scale.set(1.0, 0.25, 1.0);
        pg.add(blob);
        stainBlobs.push(blob);
      });
    }
  });

  // Upper rack plates/bowls
  [-0.65, -0.2, 0.25, 0.7].forEach((px) => {
    addOutlinedMesh(upperRack, new THREE.CylinderGeometry(0.42, 0.34, 0.065, 28), {
      color: "#EFECE4",
      position: [px, 0.34, 0.0],
      rotation: [0.08, 0.18, Math.PI / 2 - 0.12],
      lineWidth: 2.0,
      outlineScale: 1.03,
    });
  });

  // Spinning Spray Arms (verify_dish_074.png: angled grey bar + dark nozzle stubs)
  const buildSprayArm = (armY: number): THREE.Group => {
    const armGroup = new THREE.Group();
    armGroup.position.set(0, armY, -0.05);
    scene.add(armGroup);

    // Central pivot hub
    addOutlinedMesh(armGroup, new THREE.CylinderGeometry(0.14, 0.16, 0.14, 20), {
      color: "#5A6370",
      lineWidth: 2.2,
      outlineScale: 1.04,
    });
    // Left & right angled rotor wings
    addOutlinedMesh(armGroup, new THREE.BoxGeometry(1.92, 0.09, 0.22), {
      color: "#88929E",
      lineWidth: 2.4,
      outlineScale: 1.02,
    });
    // 6 dark angled nozzle stubs on top of the spray arm (verify_dish_074.png)
    const nozzleXs = [-0.78, -0.52, -0.26, 0.26, 0.52, 0.78];
    nozzleXs.forEach((nx, nIdx) => {
      addOutlinedMesh(armGroup, new THREE.BoxGeometry(0.085, 0.085, 0.085), {
        color: "#22272E",
        position: [nx, 0.075, (nIdx % 2 === 0 ? 1 : -1) * 0.03],
        rotation: [0.18, 0, (nx > 0 ? -1 : 1) * 0.15],
        lineWidth: 1.6,
        outlineScale: 0,
      });
      // Translucent cyan water jet cone attached directly to the rotating nozzle!
      const jetGeom = new THREE.ConeGeometry(0.09, 0.52, 14, 1, true);
      const jetMat = new THREE.MeshBasicMaterial({
        color: "#38BDF8",
        transparent: true,
        opacity: 0.42,
        side: THREE.DoubleSide,
      });
      const jet = new THREE.Mesh(jetGeom, jetMat);
      jet.position.set(nx, 0.34, 0);
      jet.rotation.z = (nx > 0 ? -1 : 1) * 0.12;
      armGroup.add(jet);
    });

    return armGroup;
  };

  const lowerSprayArm = buildSprayArm(-0.42);
  const upperSprayArm = buildSprayArm(0.74);

  // ---------------------------------------------------------------------------
  // LAYER 5: CAUSAL FLOW TRACERS (White pipe spheres + Cyan spray droplets)
  // ---------------------------------------------------------------------------
  const dotGeom = new THREE.SphereGeometry(0.052, 14, 14);
  const whiteDotMat = new THREE.MeshBasicMaterial({ color: "#FFFFFF" });
  const dotRimMat = new THREE.MeshBasicMaterial({
    color: "#0284C7",
    side: THREE.BackSide,
  });

  const makeTracerDots = (count: number): THREE.Mesh[] => {
    const arr: THREE.Mesh[] = [];
    for (let i = 0; i < count; i++) {
      const m = new THREE.Mesh(dotGeom, whiteDotMat);
      const rim = new THREE.Mesh(dotGeom, dotRimMat);
      rim.scale.setScalar(1.25);
      m.add(rim);
      scene.add(m);
      arr.push(m);
    }
    return arr;
  };

  const supplyDots = makeTracerDots(14);
  const returnDots = makeTracerDots(10);

  // 56 Cyan water droplets rising from spray arms and raining into sump filter (verify_dish_074.png)
  const dropGeom = new THREE.SphereGeometry(0.048, 12, 12);
  const dropMat = new THREE.MeshStandardMaterial({
    color: "#67E8F9",
    roughness: 0.2,
    emissive: "#0284C7",
    emissiveIntensity: 0.25,
  });
  const dropOutlineMat = new THREE.MeshBasicMaterial({
    color: "#164E63",
    side: THREE.BackSide,
  });

  const sprayDroplets: SceneBundle["sprayDroplets"] = [];
  const nozzleList = [-0.78, -0.52, -0.26, 0.26, 0.52, 0.78];
  for (let i = 0; i < 56; i++) {
    const dm = new THREE.Mesh(dropGeom, dropMat);
    const dOut = new THREE.Mesh(dropGeom, dropOutlineMat);
    dOut.scale.setScalar(1.22);
    dm.add(dOut);
    scene.add(dm);

    const nIdx = i % nozzleList.length;
    sprayDroplets.push({
      mesh: dm,
      armIndex: i < 38 ? 0 : 1,
      nozzleX: nozzleList[nIdx],
      nozzleZ: ((i % 3) - 1) * 0.04,
      phase: (i * 0.173) % 1.0,
      speed: 0.75 + (i % 5) * 0.11,
      spreadX: ((i % 7) - 3) * 0.08,
      spreadZ: ((i % 5) - 2) * 0.09,
    });
  }

  return {
    renderer,
    scene,
    camera,
    frontCoverGroup,
    lowerSprayArm,
    upperSprayArm,
    pumpImpeller,
    supplyCurve,
    returnCurve,
    supplyDots,
    returnDots,
    sprayDroplets,
    stainBlobs,
    waterPoolMesh,
  };
}

function updateSceneForTime(b: SceneBundle, timeSec: number): void {
  // 1. Update Camera Pose
  const pose = getCameraPoseForTime(timeSec);
  b.camera.position.set(pose.pos[0], pose.pos[1], pose.pos[2]);
  b.camera.lookAt(pose.target[0], pose.target[1], pose.target[2]);
  b.camera.updateMatrixWorld(true);

  // 2. Beat 1 Front Door Cutaway Peel-Open (0.15s -> 1.35s)
  const openT = smoothstep(0.15, 1.35, timeSec);
  b.frontCoverGroup.position.x = -openT * 3.4;
  b.frontCoverGroup.position.z = openT * 0.6;
  b.frontCoverGroup.visible = openT < 0.98;

  // 3. Spray Arm & Pump Impeller Rotation (ramps up from t = 1.0s)
  const spinActive = smoothstep(0.8, 2.2, timeSec);
  const armAngle = timeSec * 4.2 * spinActive;
  b.lowerSprayArm.rotation.y = armAngle;
  b.upperSprayArm.rotation.y = -armAngle * 0.85;
  b.pumpImpeller.rotation.z = -timeSec * 14.0;

  // Subtle water pool level breath
  b.waterPoolMesh.position.y = -0.68 + Math.sin(timeSec * 4.0) * 0.012;

  // 4. White Tracer Dots inside Supply Pipe (Pump -> Spray Arm)
  b.supplyDots.forEach((dot, idx) => {
    const u = (idx / b.supplyDots.length + timeSec * 0.68) % 1.0;
    const pt = b.supplyCurve.getPointAt(u);
    dot.position.copy(pt);
    dot.visible = timeSec >= 0.9;
  });

  // 5. White Tracer Dots inside Return Pipe (Sump Filter -> Pump)
  b.returnDots.forEach((dot, idx) => {
    const u = (idx / b.returnDots.length + timeSec * 0.58) % 1.0;
    const pt = b.returnCurve.getPointAt(u);
    dot.position.copy(pt);
    dot.visible = timeSec >= 1.2;
  });

  // 6. Cyan Spray Droplets rising from rotating nozzles & raining back into sump filter
  const isFilterPhase = smoothstep(6.8, 7.6, timeSec);
  b.sprayDroplets.forEach((d) => {
    const cycle = (d.phase + timeSec * d.speed) % 1.0;
    const armY = d.armIndex === 0 ? -0.42 : 0.74;
    const angle = d.armIndex === 0 ? armAngle : -armAngle * 0.85;

    // World nozzle origin on the rotating spray arm
    const cosA = Math.cos(angle);
    const sinA = Math.sin(angle);
    const wx = d.nozzleX * cosA - d.nozzleZ * sinA;
    const wz = -0.05 + d.nozzleX * sinA + d.nozzleZ * cosA;

    // Parabolic fountain trajectory: rise up toward plates (0..0.62), then fall down into tub floor (0.62..1.0)
    let yOffset = 0;
    if (cycle < 0.62) {
      const upT = cycle / 0.62;
      yOffset = Math.sin(upT * Math.PI * 0.5) * 0.92;
    } else {
      const downT = (cycle - 0.62) / 0.38;
      yOffset = (1 - downT * downT) * 0.92 - downT * 0.32;
    }

    // In Beat 3 (Filter Loop), pull falling droplets toward the center-left sump filter (-0.15, -0.72, 0.05)
    const pullToFilter = isFilterPhase * smoothstep(0.55, 0.98, cycle);
    const rawX = wx + d.spreadX * cycle;
    const rawZ = wz + d.spreadZ * cycle;
    const rawY = armY + 0.08 + yOffset;

    d.mesh.position.set(
      lerp(rawX, -0.15, pullToFilter * 0.7),
      lerp(rawY, -0.74, pullToFilter * 0.5),
      lerp(rawZ, 0.05, pullToFilter * 0.7)
    );
    d.mesh.visible = timeSec >= 1.1;
  });

  // 7. Food Stain Blobs progressively washed off plates during Beat 2 & Beat 3
  const cleanProgress = smoothstep(3.8, 8.8, timeSec);
  b.stainBlobs.forEach((blob, idx) => {
    const s = Math.max(0.01, 1.0 - cleanProgress * (0.72 + (idx % 3) * 0.09));
    blob.scale.set(s, 0.25 * s, s);
    blob.visible = s > 0.08;
  });
}

export const DishwasherThreeStage: React.FC<{ timeSec: number }> = ({
  timeSec,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const bundleRef = useRef<SceneBundle | null>(null);

  useLayoutEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    if (!bundleRef.current) {
      bundleRef.current = buildDishwasherScene(canvas);
    }
    const b = bundleRef.current;
    updateSceneForTime(b, timeSec);
    b.renderer.render(b.scene, b.camera);
  }, [timeSec]);

  return (
    <canvas
      ref={canvasRef}
      width={WIDTH}
      height={HEIGHT}
      style={{
        width: "100%",
        height: "100%",
        display: "block",
      }}
    />
  );
};
