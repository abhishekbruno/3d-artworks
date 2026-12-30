import { useMemo } from 'react';
import * as THREE from 'three';
import { Environment, Lightformer } from '@react-three/drei';
import { EffectComposer, Bloom, ToneMapping } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';

function SoftObsidianHalo() {
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        toneMapped: false,
        side: THREE.FrontSide,
        uniforms: {},
        vertexShader: `
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          varying vec2 vUv;
          void main() {
            float d = length((vUv - vec2(0.5)) * vec2(1.9, 2.5));
            float f = clamp(1.0 - d, 0.0, 1.0);
            float a = f * f * f * 0.85;
            gl_FragColor = vec4(vec3(0.068, 0.036, 0.044) * a, a);
          }
        `,
      }),
    []
  );
  return (
    <mesh position={[0, 0.02, -1.65]} material={mat} renderOrder={-10}>
      <planeGeometry args={[4.4, 3.0]} />
    </mesh>
  );
}

export function StudioLighting() {
  return (
    <>
      <color attach="background" args={['#000000']} />
      <SoftObsidianHalo />

      {/* Subtle ambient lift so deep velvety creases keep sculpted tonal separation */}
      <ambientLight intensity={0.28} color="#ece4dc" />

      {/* 5500 K 45° off-axis sculpted key light */}
      <directionalLight position={[-1.4, 1.35, 1.65]} intensity={2.15} color="#fff4e6" />
      {/* 8200 K subtle cool fill */}
      <directionalLight position={[1.85, 0.45, 0.85]} intensity={0.68} color="#d6e6ff" />
      {/* Warm crimson/amber rear rim backlighting */}
      <directionalLight position={[0.15, 0.35, -2.0]} intensity={2.25} color="#ffc4b2" />
      <directionalLight position={[-1.65, -0.65, -0.85]} intensity={1.35} color="#ffd8b8" />

      {/* Restrained studio reflection environment (ONLY cornea gets strong glossy catchlight!) */}
      <Environment resolution={256} frames={1} environmentIntensity={0.65}>
        <Lightformer
          form="circle"
          intensity={5.5}
          color="#ffffff"
          position={[1.1, 1.0, 4.0]}
          scale={0.38}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="rect"
          intensity={1.4}
          color="#fff4e8"
          position={[-3.2, 2.6, 3.0]}
          scale={[3.2, 2.2, 1]}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="rect"
          intensity={1.1}
          color="#d6e6ff"
          position={[3.8, 1.0, 0.8]}
          scale={[2.0, 3.6, 1]}
          target={[0, 0, 0]}
        />
        <Lightformer
          form="ring"
          intensity={1.3}
          color="#ffbfa8"
          position={[0, 0.4, -3.8]}
          scale={4.2}
          target={[0, 0, 0]}
        />
      </Environment>

      {/* Restrained cinematic bloom strictly on cornea catchlight; zero petal haze */}
      <EffectComposer multisampling={4}>
        <Bloom mipmapBlur luminanceThreshold={1.35} intensity={0.14} radius={0.38} />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      </EffectComposer>
    </>
  );
}
