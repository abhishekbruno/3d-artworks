import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame, useThree } from '@react-three/fiber';

// ==============================================================================
// ObsidianMirrorFloor (v5 Master Spec — 360 mm x 10 mm Bevelled Obsidian Disc!)
//   - Live planar reflection clipped cleanly inside radius 0.18 m (360 mm dia)
//   - Dielectric #050508, IOR 1.52 Schlick Fresnel, micro-roughness 0.042-0.066 feel
//   - Projected wispy pink-crimson procedural caustics beneath the floating rose!
// ==============================================================================

interface ObsidianMirrorFloorProps {
  resolution?: number;
  reflectivity?: number;
  paused?: boolean;
}

const DISC_RADIUS = 0.18; // 360 mm diameter

const VERT = /* glsl */ `
  uniform mat4 uTextureMatrix;
  varying vec4 vReflectUv;
  varying vec3 vWorldPos;
  varying vec2 vLocalXy;

  void main() {
    vLocalXy = position.xy;
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vWorldPos = worldPos.xyz;
    vReflectUv = uTextureMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const FRAG = /* glsl */ `
  uniform sampler2D uReflection;
  uniform vec3 uBaseColor;
  uniform float uReflectivity;
  uniform float uTexelSize;
  uniform float uRadius;
  uniform float uTime;

  varying vec4 vReflectUv;
  varying vec3 vWorldPos;
  varying vec2 vLocalXy;

  // Lightweight wispy caustic filaments beneath the ruby crystal rose
  float causticPattern(vec2 p, float t) {
    vec2 uv = p * 22.0;
    float w1 = sin(uv.x * 1.4 + t * 0.45 + sin(uv.y * 1.2 - t * 0.35));
    float w2 = cos(uv.y * 1.7 - t * 0.38 + cos(uv.x * 1.3 + t * 0.28));
    float w3 = sin((uv.x + uv.y) * 1.1 + t * 0.31);
    float f = abs(w1 + w2 * 0.8 + w3 * 0.5) / 2.3;
    return pow(clamp(1.0 - f, 0.0, 1.0), 4.5);
  }

  void main() {
    float r = length(vLocalXy);
    if (r > uRadius) discard;

    vec2 projUv = vReflectUv.xy / max(0.0001, vReflectUv.w);
    // Subtle physical roughness (0.042 - 0.066 feel)
    float spread = uTexelSize * mix(0.85, 1.85, r / uRadius);
    vec3 refl = texture2D(uReflection, projUv).rgb * 0.44;
    refl += texture2D(uReflection, projUv + vec2( spread,  0.0)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2(-spread,  0.0)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2( 0.0,  spread)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2( 0.0, -spread)).rgb * 0.14;

    vec3 viewDir = normalize(cameraPosition - vWorldPos);
    float ndv = clamp(viewDir.y, 0.0, 1.0);
    float schlick = 0.043 + 0.957 * pow(1.0 - ndv, 4.0);
    float fresnel = mix(0.42, 0.96, clamp(schlick * 1.5, 0.0, 1.0));

    // Delicate pink-crimson projected caustics concentrated under the floating rose
    float cMask = exp(-r * r * 155.0);
    float cVal = causticPattern(vLocalXy, uTime) * cMask;
    vec3 causticCol = mix(vec3(0.48, 0.04, 0.16), vec3(1.0, 0.72, 0.84), cVal) * cVal * 0.55;

    // Fine chamfered bevel highlight right at outer 2.5 mm lip
    float rim = smoothstep(uRadius - 0.0055, uRadius - 0.0008, r);
    vec3 rimCol = vec3(0.18, 0.14, 0.18) * rim * 0.65;

    vec3 reflClean = max(refl - vec3(0.0012), vec3(0.0));
    vec3 color = uBaseColor + reflClean * uReflectivity * fresnel + causticCol + rimCol;
    gl_FragColor = vec4(color, 1.0);
  }
`;

export default function ObsidianMirrorFloor({
  resolution = 1024,
  reflectivity = 0.86,
  paused = false,
}: ObsidianMirrorFloorProps) {
  const { gl, scene, camera } = useThree();
  const meshRef = useRef<THREE.Mesh>(null);
  const tRef = useRef(0);

  const renderTarget = useMemo(() => {
    return new THREE.WebGLRenderTarget(resolution, resolution, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      type: THREE.HalfFloatType,
      depthBuffer: true,
      stencilBuffer: false,
    });
  }, [resolution]);

  useEffect(() => () => renderTarget.dispose(), [renderTarget]);

  const textureMatrix = useMemo(() => new THREE.Matrix4(), []);

  const material = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: FRAG,
      uniforms: {
        uReflection: { value: renderTarget.texture },
        uTextureMatrix: { value: textureMatrix },
        uBaseColor: { value: new THREE.Color('#050508') },
        uReflectivity: { value: reflectivity },
        uTexelSize: { value: 1.0 / resolution },
        uRadius: { value: DISC_RADIUS },
        uTime: { value: 0 },
      },
      toneMapped: false,
      depthWrite: true,
    });
  }, [renderTarget, textureMatrix, reflectivity, resolution]);

  useEffect(() => () => material.dispose(), [material]);

  const math = useMemo(
    () => ({
      reflectorPlane: new THREE.Plane(),
      normal: new THREE.Vector3(),
      reflectorWorldPos: new THREE.Vector3(),
      cameraWorldPos: new THREE.Vector3(),
      rotationMatrix: new THREE.Matrix4(),
      lookAtPos: new THREE.Vector3(),
      clipPlane: new THREE.Vector4(),
      view: new THREE.Vector3(),
      target: new THREE.Vector3(),
      q: new THREE.Vector4(),
      virtualCamera: new THREE.PerspectiveCamera(),
    }),
    [],
  );

  useFrame((_, rawDelta) => {
    if (!paused) tRef.current += Math.min(0.05, rawDelta);
    material.uniforms.uTime.value = tRef.current;

    const mesh = meshRef.current;
    if (!mesh || !(camera instanceof THREE.PerspectiveCamera)) return;

    const {
      reflectorPlane, normal, reflectorWorldPos, cameraWorldPos, rotationMatrix,
      lookAtPos, clipPlane, view, target, q, virtualCamera,
    } = math;

    reflectorWorldPos.setFromMatrixPosition(mesh.matrixWorld);
    cameraWorldPos.setFromMatrixPosition(camera.matrixWorld);
    rotationMatrix.extractRotation(mesh.matrixWorld);
    normal.set(0, 0, 1).applyMatrix4(rotationMatrix);

    view.subVectors(reflectorWorldPos, cameraWorldPos);
    if (view.dot(normal) > 0) return;

    view.reflect(normal).negate().add(reflectorWorldPos);
    rotationMatrix.extractRotation(camera.matrixWorld);
    lookAtPos.set(0, 0, -1).applyMatrix4(rotationMatrix).add(cameraWorldPos);
    target.subVectors(reflectorWorldPos, lookAtPos).reflect(normal).negate().add(reflectorWorldPos);

    virtualCamera.position.copy(view);
    virtualCamera.up.set(0, 1, 0).applyMatrix4(rotationMatrix).reflect(normal);
    virtualCamera.lookAt(target);
    virtualCamera.near = camera.near;
    virtualCamera.far = camera.far;
    virtualCamera.fov = camera.fov;
    virtualCamera.aspect = camera.aspect;
    virtualCamera.updateMatrixWorld();
    virtualCamera.projectionMatrix.copy(camera.projectionMatrix);

    textureMatrix.set(
      0.5, 0.0, 0.0, 0.5,
      0.0, 0.5, 0.0, 0.5,
      0.0, 0.0, 0.5, 0.5,
      0.0, 0.0, 0.0, 1.0,
    );
    textureMatrix.multiply(virtualCamera.projectionMatrix);
    textureMatrix.multiply(virtualCamera.matrixWorldInverse);
    textureMatrix.multiply(mesh.matrixWorld);

    reflectorPlane.setFromNormalAndCoplanarPoint(normal, reflectorWorldPos);
    reflectorPlane.applyMatrix4(virtualCamera.matrixWorldInverse);
    clipPlane.set(reflectorPlane.normal.x, reflectorPlane.normal.y, reflectorPlane.normal.z, reflectorPlane.constant);

    const pm = virtualCamera.projectionMatrix;
    q.x = (Math.sign(clipPlane.x) + pm.elements[8]) / pm.elements[0];
    q.y = (Math.sign(clipPlane.y) + pm.elements[9]) / pm.elements[5];
    q.z = -1.0;
    q.w = (1.0 + pm.elements[10]) / pm.elements[14];
    clipPlane.multiplyScalar(2.0 / clipPlane.dot(q));
    pm.elements[2] = clipPlane.x;
    pm.elements[6] = clipPlane.y;
    pm.elements[10] = clipPlane.z + 1.0;
    pm.elements[14] = clipPlane.w;

    const prevRT = gl.getRenderTarget();
    const prevXr = gl.xr.enabled;
    const prevShadowAuto = gl.shadowMap.autoUpdate;

    mesh.visible = false;
    gl.xr.enabled = false;
    gl.shadowMap.autoUpdate = false;
    gl.setRenderTarget(renderTarget);
    gl.state.buffers.depth.setMask(true);
    gl.clear(true, true, false);
    gl.render(scene, virtualCamera);

    gl.xr.enabled = prevXr;
    gl.shadowMap.autoUpdate = prevShadowAuto;
    gl.setRenderTarget(prevRT);
    mesh.visible = true;
  });

  return (
    <group name="SM_V5_MirrorDisc_Group">
      {/* Mirror top reflective surface + caustics at y = 0 */}
      <mesh ref={meshRef} position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]} material={material} frustumCulled={false}>
        <circleGeometry args={[DISC_RADIUS, 96]} />
      </mesh>
      {/* Solid 360 mm x 10 mm bevelled obsidian mirror body directly below y = 0 */}
      <mesh position={[0, -0.0052, 0]}>
        <cylinderGeometry args={[DISC_RADIUS, DISC_RADIUS - 0.0025, 0.010, 96]} />
        <meshStandardMaterial color="#0A0A10" metalness={0.22} roughness={0.18} />
      </mesh>
    </group>
  );
}
