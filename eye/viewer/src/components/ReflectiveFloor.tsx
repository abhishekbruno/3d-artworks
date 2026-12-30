import { useLayoutEffect, useMemo, useRef } from 'react';
import { MeshReflectorMaterial } from '@react-three/drei';
import * as THREE from 'three';

/**
 * Pure obsidian mirror floor — preserves real-time planar mirror reflection while stripping
 * ALL directional/ambient light wash so the floor fades invisibly into #000000!
 */
export function ReflectiveFloor() {
  const matRef = useRef<any>(null);

  const alphaMap = useMemo(() => {
    const size = 256;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d')!;
    const grad = ctx.createRadialGradient(size / 2, size / 2, size * 0.04, size / 2, size / 2, size * 0.44);
    grad.addColorStop(0.0, '#b5b5b5');
    grad.addColorStop(0.32, '#626262');
    grad.addColorStop(0.70, '#141414');
    grad.addColorStop(1.0, '#000000');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
    const tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    return tex;
  }, []);

  useLayoutEffect(() => {
    const mat = matRef.current;
    if (!mat) return;
    const orig = Object.getPrototypeOf(mat).onBeforeCompile;
    mat.onBeforeCompile = function (shader: any, renderer: any) {
      if (typeof orig === 'function') {
        orig.call(this, shader, renderer);
      }
      // Keep the real-time planar mirror reflection computed in diffuseColor.rgb,
      // while eliminating ALL directional/ambient light grey/brown floor wash!
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <opaque_fragment>',
        `outgoingLight = diffuseColor.rgb;
         #include <opaque_fragment>`
      );
    };
    mat.customProgramCacheKey = () => 'obsidian_pure_mirror_v7';
    mat.needsUpdate = true;
  }, []);

  return (
    <mesh position={[0, -0.35, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <circleGeometry args={[2.2, 64]} />
      <MeshReflectorMaterial
        ref={matRef}
        transparent
        alphaMap={alphaMap}
        depthWrite={false}
        mirror={1.0}
        blur={[180, 70]}
        resolution={512}
        mixBlur={0.55}
        mixStrength={0.68}
        roughness={1.0}
        metalness={0.0}
        envMapIntensity={0.0}
        color="#ffffff"
        toneMapped={false}
      />
    </mesh>
  );
}
