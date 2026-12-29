import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame, useThree } from '@react-three/fiber';

interface ObsidianMirrorFloorProps {
  isMobile?: boolean;
  reflectivity?: number;
  fadeStart?: number;
  fadeEnd?: number;
}

const VERTEX_SHADER = /* glsl */ `
  uniform mat4 uTextureMatrix;
  varying vec4 vReflectUv;
  varying vec3 vWorldPos;

  void main() {
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vWorldPos = worldPos.xyz;
    vReflectUv = uTextureMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  uniform sampler2D uReflection;
  uniform vec3 uBaseColor;
  uniform float uReflectivity;
  uniform float uFadeStart;
  uniform float uFadeEnd;
  uniform float uTexelSize;

  varying vec4 vReflectUv;
  varying vec3 vWorldPos;

  void main() {
    vec2 projUv = vReflectUv.xy / max(0.0001, vReflectUv.w);
    float dist = length(vWorldPos.xz);
    float radialFade = 1.0 - smoothstep(uFadeStart, uFadeEnd, dist);

    // Subtle physical micro-roughness (0.025-0.055 feel) increasing softly with distance
    float spread = uTexelSize * mix(0.65, 2.25, smoothstep(0.0, 2.8, dist));
    vec3 refl = texture2D(uReflection, projUv).rgb * 0.44;
    refl += texture2D(uReflection, projUv + vec2( spread,  0.0)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2(-spread,  0.0)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2( 0.0,  spread)).rgb * 0.14;
    refl += texture2D(uReflection, projUv + vec2( 0.0, -spread)).rgb * 0.14;

    // Physically controlled dielectric Schlick Fresnel (IOR 1.52 -> F0 = 0.043)
    vec3 viewDir = normalize(cameraPosition - vWorldPos);
    float ndv = clamp(viewDir.y, 0.0, 1.0);
    float schlick = 0.043 + 0.957 * pow(1.0 - ndv, 4.2);
    float fresnel = mix(0.32, 0.92, clamp(schlick * 1.45, 0.0, 1.0));

    // Subtract tiny background clear bleed so outer floor merges seamlessly into #020204
    vec3 reflClean = max(refl - vec3(0.0012), vec3(0.0));
    vec3 color = mix(uBaseColor, uBaseColor + reflClean * uReflectivity * fresnel, radialFade);
    gl_FragColor = vec4(color, 1.0);
  }
`;

export default function ObsidianMirrorFloor({
  isMobile = false,
  reflectivity = 0.78,
  fadeStart = 1.35,
  fadeEnd = 5.6,
}: ObsidianMirrorFloorProps) {
  const { gl, scene, camera } = useThree();
  const meshRef = useRef<THREE.Mesh>(null);
  const res = isMobile ? 512 : 1024;

  const renderTarget = useMemo(() => {
    return new THREE.WebGLRenderTarget(res, res, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      type: THREE.HalfFloatType,
      depthBuffer: true,
      stencilBuffer: false,
    });
  }, [res]);

  useEffect(() => () => renderTarget.dispose(), [renderTarget]);

  const textureMatrix = useMemo(() => new THREE.Matrix4(), []);

  const material = useMemo(() => {
    return new THREE.ShaderMaterial({
      vertexShader: VERTEX_SHADER,
      fragmentShader: FRAGMENT_SHADER,
      uniforms: {
        uReflection: { value: renderTarget.texture },
        uTextureMatrix: { value: textureMatrix },
        // Seamless obsidian base #020204 (linear space)
        uBaseColor: { value: new THREE.Color('#020204') },
        uReflectivity: { value: reflectivity },
        uFadeStart: { value: fadeStart },
        uFadeEnd: { value: fadeEnd },
        uTexelSize: { value: 1.0 / res },
      },
      toneMapped: false,
      depthWrite: true,
    });
  }, [renderTarget, textureMatrix, reflectivity, fadeStart, fadeEnd, res]);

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

  useFrame(() => {
    const mesh = meshRef.current;
    if (!mesh || !(camera instanceof THREE.PerspectiveCamera)) return;

    const {
      reflectorPlane,
      normal,
      reflectorWorldPos,
      cameraWorldPos,
      rotationMatrix,
      lookAtPos,
      clipPlane,
      view,
      target,
      q,
      virtualCamera,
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

    target.subVectors(reflectorWorldPos, lookAtPos);
    target.reflect(normal).negate().add(reflectorWorldPos);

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
    clipPlane.set(
      reflectorPlane.normal.x,
      reflectorPlane.normal.y,
      reflectorPlane.normal.z,
      reflectorPlane.constant,
    );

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
    <mesh
      ref={meshRef}
      position={[0, 0, 0]}
      rotation={[-Math.PI / 2, 0, 0]}
      material={material}
      frustumCulled={false}
    >
      <planeGeometry args={[36, 36]} />
    </mesh>
  );
}
