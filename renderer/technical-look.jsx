import * as T from 'three';
import {FullScreenQuad} from 'three/examples/jsm/postprocessing/Pass.js';

// One normal and depth prepass covers both imported meshes and compiled primitives.
// Pixel offsets operate in deliverable coordinates, independent of camera distance.
export function technicalLook(renderer, scene, camera, width, height, look) {
  const beauty = new T.WebGLRenderTarget(width, height, {
    type:T.HalfFloatType, samples:Math.min(4, renderer.capabilities.maxSamples),
  });
  const surface = new T.WebGLRenderTarget(width, height, {
    minFilter:T.NearestFilter, magFilter:T.NearestFilter,
    depthTexture:new T.DepthTexture(width, height,T.UnsignedIntType),
  });
  const normals = new T.MeshNormalMaterial({side:T.DoubleSide});
  const material = new T.ShaderMaterial({
    depthTest:false, depthWrite:false,
    uniforms:{
      beauty:{value:beauty.texture}, depths:{value:surface.depthTexture}, normals:{value:surface.texture},
      invProjection:{value:camera.projectionMatrixInverse}, texel:{value:new T.Vector2(1/width,1/height)},
      ink:{value:new T.Color(look.outline_color ?? '#172131')},
      lineWidth:{value:look.outline_px ?? Math.max(1, Math.min(width,height)/540)},
      useAO:{value:look.ao ? 1 : 0},
    },
    vertexShader:`varying vec2 uvScreen;
      void main(){uvScreen=uv; gl_Position=vec4(position.xy,0.0,1.0);}`,
    fragmentShader:`varying vec2 uvScreen;
      uniform sampler2D beauty, depths, normals;
      uniform mat4 invProjection;
      uniform vec3 ink;
      uniform vec2 texel;
      uniform float lineWidth, useAO;
      vec3 viewAt(vec2 uv, float depth){
        vec4 view=invProjection*vec4(uv*2.0-1.0,depth*2.0-1.0,1.0);
        return view.xyz/view.w;
      }
      float contour(vec2 stepUV, float z, vec3 p, vec3 n, float pixelSize){
        vec2 at=uvScreen+stepUV;
        float other=texture2D(depths,at).r;
        if(z>=1.0 || other>=1.0) return float((z>=1.0)!=(other>=1.0));
        vec3 dir=viewAt(at,other)-p;
        float crease=1.0-dot(n,normalize(texture2D(normals,at).xyz*2.0-1.0));
        float gap=abs(dot(dir,n));
        return max(smoothstep(0.16,0.32,crease),smoothstep(2.0,4.5,gap/pixelSize));
      }
      void main(){
        vec3 color=texture2D(beauty,uvScreen).rgb;
        float z=texture2D(depths,uvScreen).r;
        vec3 p=viewAt(uvScreen,z);
        vec3 n=normalize(texture2D(normals,uvScreen).xyz*2.0-1.0);
        float pixelSize=max(1e-6,length(viewAt(uvScreen+vec2(0.0,texel.y),z)-p));
        float edge=0.0, occlusion=0.0;
        for(int i=0;i<8;i++){
          float angle=float(i)*0.78539816;
          vec2 dir=vec2(cos(angle),sin(angle))*texel;
          if(lineWidth>0.0)
            edge=max(edge,contour(dir*max(0.75,lineWidth*0.5),z,p,n,pixelSize));
          if(useAO>0.0 && z<1.0){
            float horizon=0.0;
            float radius=max(4.0,0.027/min(max(texel.x,texel.y),1.0));
            for(int k=1;k<=3;k++){
              vec2 sampleUV=uvScreen+dir*radius*float(k)/3.0;
              float zi=texture2D(depths,sampleUV).r;
              if(zi>=1.0) continue;
              vec3 delta=viewAt(sampleUV,zi)-p;
              float dist=length(delta);
              float nearMask=1.0-smoothstep(radius*pixelSize,radius*pixelSize*2.5,dist);
              horizon=max(horizon,max(0.0,dot(n,delta/max(dist,1e-6))-0.08)*nearMask);
            }
            occlusion+=horizon;
          }
        }
        color*=1.0-0.8*occlusion/8.0;
        color=mix(color,ink,edge*min(1.0,lineWidth)*0.78);
        gl_FragColor=vec4(color,1.0);
        #include <colorspace_fragment>
      }`,
  });
  const quad = new FullScreenQuad(material);
  const isTransparentOnly = (obj) => {
    const mats = [].concat(obj.material ?? []);
    return mats.length > 0 && mats.every(m => m && m.transparent && (m.opacity ?? 1) < 0.99);
  };
  return {
    draw(){
      renderer.setRenderTarget(beauty);
      renderer.render(scene,camera);
      // Exclude semi-transparent glass shells from depth/normal prepass so interior
      // mechanisms behind glass keep crisp technical contours and contact AO.
      const hiddenGlass = [];
      scene.traverse(obj => {
        if (obj.isMesh && obj.visible && isTransparentOnly(obj)) {
          obj.visible = false;
          hiddenGlass.push(obj);
        }
      });
      const bg=scene.background;
      scene.background=null;
      scene.overrideMaterial=normals;
      renderer.setRenderTarget(surface);
      renderer.render(scene,camera);
      scene.overrideMaterial=null;
      scene.background=bg;
      for (const obj of hiddenGlass) obj.visible = true;
      renderer.setRenderTarget(null);
      quad.render(renderer);
    },
    dispose(){
      quad.dispose(); material.dispose(); normals.dispose(); beauty.dispose(); surface.dispose();
    },
  };
}
