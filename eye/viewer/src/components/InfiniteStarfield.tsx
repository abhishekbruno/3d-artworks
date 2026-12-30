import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

const STAR_COUNT = 220;

export function InfiniteStarfield() {
  const matRef = useRef<THREE.ShaderMaterial>(null);

  const { geometry, uniforms } = useMemo(() => {
    const positions = new Float32Array(STAR_COUNT * 3);
    const sizes = new Float32Array(STAR_COUNT);
    const colors = new Float32Array(STAR_COUNT * 3);
    const seeds = new Float32Array(STAR_COUNT * 2); // phase, speed

    let s = 13379;
    const rand = () => {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };

    const gold = new THREE.Color('#dfb26a');
    const neutral = new THREE.Color('#e8e8e8');
    const tmp = new THREE.Color();

    let filled = 0;
    let tries = 0;
    while (filled < STAR_COUNT && tries < 2000) {
      tries++;
      const u = rand();
      const v = rand();
      const theta = 2 * Math.PI * u;
      const phi = Math.acos(2 * v - 1);
      const r = 7.5 + rand() * 18.0;
      const px = r * Math.sin(phi) * Math.cos(theta);
      const py = r * Math.sin(phi) * Math.sin(theta);
      const pz = r * Math.cos(phi);
      // Keep sparse particles clear of central front eye cone & pupil!
      if (Math.hypot(px, py) < 2.2) continue;

      const i = filled++;
      positions[i * 3] = px;
      positions[i * 3 + 1] = py;
      positions[i * 3 + 2] = pz;

      tmp.copy(rand() < 0.34 ? gold : neutral);
      const brightness = 0.28 + Math.pow(rand(), 1.5) * 0.56;
      colors[i * 3] = tmp.r * brightness;
      colors[i * 3 + 1] = tmp.g * brightness;
      colors[i * 3 + 2] = tmp.b * brightness;

      sizes[i] = 0.9 + Math.pow(rand(), 2.0) * 1.8;
      seeds[i * 2] = rand() * Math.PI * 2;
      seeds[i * 2 + 1] = 0.25 + rand() * 0.85;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));
    geo.setAttribute('aColor', new THREE.BufferAttribute(colors, 3));
    geo.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 2));

    return {
      geometry: geo,
      uniforms: {
        uTime: { value: 0 },
        uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 2) },
      },
    };
  }, []);

  const groupRef = useRef<THREE.Points>(null);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    if (matRef.current) {
      matRef.current.uniforms.uTime.value += dt;
    }
    if (groupRef.current) {
      groupRef.current.rotation.y += dt * 0.004;
      groupRef.current.rotation.x += dt * 0.0012;
    }
  });

  return (
    <points ref={groupRef} geometry={geometry} frustumCulled={false}>
      <shaderMaterial
        ref={matRef}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
        vertexShader={`
          attribute float aSize;
          attribute vec3 aColor;
          attribute vec2 aSeed;
          uniform float uTime;
          uniform float uPixelRatio;
          varying vec3 vColor;
          varying float vTwinkle;
          void main() {
            vColor = aColor;
            vTwinkle = 0.62 + 0.38 * sin(uTime * aSeed.y + aSeed.x);
            vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
            gl_PointSize = aSize * uPixelRatio * (24.0 / max(2.0, -mvPosition.z));
            gl_PointSize = clamp(gl_PointSize, 1.1, 6.2);
            gl_Position = projectionMatrix * mvPosition;
          }
        `}
        fragmentShader={`
          varying vec3 vColor;
          varying float vTwinkle;
          void main() {
            vec2 d = gl_PointCoord - vec2(0.5);
            float dist = length(d) * 2.0;
            if (dist > 1.0) discard;
            float core = pow(1.0 - dist, 2.2);
            gl_FragColor = vec4(vColor * core * vTwinkle, core * vTwinkle);
          }
        `}
      />
    </points>
  );
}
