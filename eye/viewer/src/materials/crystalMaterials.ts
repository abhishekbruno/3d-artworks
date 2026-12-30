import * as THREE from 'three';

export interface WindUniforms {
  uTime: { value: number };
  uWindStrength: { value: number };
  uGustEnvelope: { value: number };
}

export const windUniforms: WindUniforms = {
  uTime: { value: 0 },
  uWindStrength: { value: 1.0 },
  uGustEnvelope: { value: 0.0 },
};

let cachedVeinNormal: THREE.Texture | null = null;
function getVeinNormalMap(): THREE.Texture {
  if (!cachedVeinNormal) {
    const loader = new THREE.TextureLoader();
    const tex = loader.load('/textures/T_PetalVein_N.png');
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3.0, 3.0);
    tex.colorSpace = THREE.NoColorSpace;
    cachedVeinNormal = tex;
  }
  return cachedVeinNormal;
}

interface BotanicalSpec {
  color: string;
  creaseColor: string;
  roughness: number;
  metalness: number;
  sheen?: number;
  sheenColor?: string;
  sheenRoughness?: number;
  sssColor?: string;
  sssStrength?: number;
  aoStrength?: number;
  normalStrength?: number;
  envMapIntensity?: number;
  animated?: boolean;
  doubleSided?: boolean;
  transparent?: boolean;
  opacity?: number;
  ior?: number;
  transmission?: number;
  clearcoat?: number;
  clearcoatRoughness?: number;
  emissive?: string;
  emissiveIntensity?: number;
  freqScale?: number;
}

const V32_SPECS: Record<string, BotanicalSpec> = {
  // --- Ruby Japanese Spider Lily (velvety deep crimson, NO plastic clearcoat or coral blowout!) ---
  MAT_Ruby_Deep: {
    color: '#6c0910',
    creaseColor: '#210205',
    roughness: 0.76,
    metalness: 0.0,
    sheen: 0.34,
    sheenColor: '#b8242c',
    sheenRoughness: 0.56,
    sssColor: '#b8242c',
    sssStrength: 0.24,
    aoStrength: 0.56,
    normalStrength: 0.22,
    envMapIntensity: 0.40,
    animated: true,
    doubleSided: true,
    freqScale: 1.0,
  },
  MAT_Ruby_ScarletTip: {
    color: '#961218',
    creaseColor: '#340508',
    roughness: 0.72,
    metalness: 0.0,
    sheen: 0.34,
    sheenColor: '#cc3230',
    sheenRoughness: 0.54,
    sssColor: '#cc3230',
    sssStrength: 0.28,
    aoStrength: 0.50,
    normalStrength: 0.22,
    envMapIntensity: 0.42,
    animated: true,
    doubleSided: true,
    freqScale: 1.0,
  },
  MAT_Ruby_CenterMaroon: {
    color: '#3b0609',
    creaseColor: '#140102',
    roughness: 0.84,
    metalness: 0.0,
    sheen: 0.20,
    sheenColor: '#6b1016',
    sheenRoughness: 0.65,
    sssColor: '#600c12',
    sssStrength: 0.12,
    aoStrength: 0.62,
    normalStrength: 0.16,
    envMapIntensity: 0.28,
    animated: true,
    doubleSided: true,
    freqScale: 1.0,
  },
  MAT_Ruby_Stamen: {
    color: '#911118',
    creaseColor: '#320407',
    roughness: 0.70,
    metalness: 0.0,
    sheen: 0.32,
    sheenColor: '#cc2932',
    sheenRoughness: 0.55,
    sssColor: '#d42c34',
    sssStrength: 0.28,
    aoStrength: 0.45,
    normalStrength: 0.14,
    envMapIntensity: 0.42,
    animated: true,
    freqScale: 1.45,
  },
  MAT_Ruby_Anther: {
    color: '#996528',
    creaseColor: '#3a2209',
    roughness: 0.86,
    metalness: 0.0,
    sheen: 0.24,
    sheenColor: '#d4a25e',
    sheenRoughness: 0.62,
    aoStrength: 0.50,
    normalStrength: 0.18,
    envMapIntensity: 0.32,
    animated: true,
    freqScale: 1.45,
  },

  // --- Pearl-White Garden Rose V3.3 (warm champagne-ivory centers, ZERO dark holes!) ---
  MAT_Rose_Ivory: {
    color: '#dcd5ca',
    creaseColor: '#9a9288',
    roughness: 0.76,
    metalness: 0.0,
    sheen: 0.28,
    sheenColor: '#ece6dc',
    sheenRoughness: 0.56,
    sssColor: '#ece6dc',
    sssStrength: 0.16,
    aoStrength: 0.42,
    normalStrength: 0.14,
    envMapIntensity: 0.34,
    animated: true,
    doubleSided: true,
    freqScale: 0.50,
  },
  MAT_Rose_OuterCream: {
    color: '#e2dbd0',
    creaseColor: '#a69e92',
    roughness: 0.74,
    metalness: 0.0,
    sheen: 0.28,
    sheenColor: '#f2ece2',
    sheenRoughness: 0.56,
    sssColor: '#f2ece2',
    sssStrength: 0.18,
    aoStrength: 0.38,
    normalStrength: 0.14,
    envMapIntensity: 0.36,
    animated: true,
    doubleSided: true,
    freqScale: 0.50,
  },
  MAT_Rose_InnerBlush: {
    color: '#c6beb2',
    creaseColor: '#8d857a',
    roughness: 0.79,
    metalness: 0.0,
    sheen: 0.24,
    sheenColor: '#dcd5ca',
    sheenRoughness: 0.60,
    sssColor: '#dcd5ca',
    sssStrength: 0.14,
    aoStrength: 0.44,
    normalStrength: 0.12,
    envMapIntensity: 0.30,
    animated: true,
    doubleSided: true,
    freqScale: 0.50,
  },
  MAT_Rose_CoreShadow: {
    color: '#b5aca0',
    creaseColor: '#7f776d',
    roughness: 0.82,
    metalness: 0.0,
    sheen: 0.18,
    sheenColor: '#cec5b8',
    sheenRoughness: 0.64,
    aoStrength: 0.42,
    normalStrength: 0.10,
    envMapIntensity: 0.26,
    animated: true,
    doubleSided: true,
    freqScale: 0.50,
  },

  // --- V7 Golden Botanical Iris: deep burnished gold (0.42), honey amber (0.56), dark velvet bronze (0.72)! ---
  MAT_Iris_SatinGold: {
    color: '#9e6210',
    creaseColor: '#381e04',
    roughness: 0.42,
    metalness: 0.24,
    sheen: 0.20,
    sheenColor: '#d8a438',
    sheenRoughness: 0.42,
    sssColor: '#c89028',
    sssStrength: 0.06,
    aoStrength: 0.54,
    normalStrength: 0.14,
    envMapIntensity: 0.58,
    animated: true,
    doubleSided: true,
    freqScale: 0.72,
  },
  MAT_Iris_HoneyAmber: {
    color: '#743606',
    creaseColor: '#240f02',
    roughness: 0.56,
    metalness: 0.06,
    sheen: 0.24,
    sheenColor: '#b86e1e',
    sheenRoughness: 0.52,
    sssColor: '#a45a16',
    sssStrength: 0.08,
    aoStrength: 0.58,
    normalStrength: 0.16,
    envMapIntensity: 0.42,
    animated: true,
    doubleSided: true,
    freqScale: 0.72,
  },
  MAT_Iris_VelvetBronze: {
    color: '#441b07',
    creaseColor: '#140601',
    roughness: 0.72,
    metalness: 0.05,
    sheen: 0.20,
    sheenColor: '#84441f',
    sheenRoughness: 0.58,
    sssColor: '#703416',
    sssStrength: 0.06,
    aoStrength: 0.64,
    normalStrength: 0.16,
    envMapIntensity: 0.30,
    animated: true,
    doubleSided: true,
    freqScale: 0.72,
  },
  // --- Deep burnished honey-amber, antique-gold, bronze & espresso Iris (V5 back-compat) ---
  MAT_Iris_Amber: {
    color: '#7c3e08',
    creaseColor: '#261102',
    roughness: 0.60,
    metalness: 0.06,
    sheen: 0.24,
    sheenColor: '#c27920',
    sheenRoughness: 0.50,
    sssColor: '#a65c14',
    sssStrength: 0.14,
    aoStrength: 0.58,
    normalStrength: 0.16,
    envMapIntensity: 0.42,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },
  MAT_Iris_HoneyGold: {
    color: '#a46514',
    creaseColor: '#361c04',
    roughness: 0.56,
    metalness: 0.10,
    sheen: 0.24,
    sheenColor: '#dc9f38',
    sheenRoughness: 0.48,
    sssColor: '#c28426',
    sssStrength: 0.12,
    aoStrength: 0.54,
    normalStrength: 0.15,
    envMapIntensity: 0.48,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },
  MAT_Iris_BronzeCopper: {
    color: '#58270b',
    creaseColor: '#1a0902',
    roughness: 0.64,
    metalness: 0.08,
    sheen: 0.22,
    sheenColor: '#995328',
    sheenRoughness: 0.54,
    sssColor: '#863e1a',
    sssStrength: 0.12,
    aoStrength: 0.60,
    normalStrength: 0.16,
    envMapIntensity: 0.38,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },
  MAT_Iris_OchreGold: {
    color: '#bc7e22',
    creaseColor: '#4e2c08',
    roughness: 0.58,
    metalness: 0.08,
    sheen: 0.22,
    sheenColor: '#e6b654',
    sheenRoughness: 0.48,
    sssColor: '#d9a23a',
    sssStrength: 0.16,
    aoStrength: 0.52,
    normalStrength: 0.18,
    envMapIntensity: 0.48,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },
  MAT_Iris_CopperPetal: {
    color: '#823e16',
    creaseColor: '#2a1205',
    roughness: 0.66,
    metalness: 0.05,
    sheen: 0.22,
    sheenColor: '#bc703e',
    sheenRoughness: 0.56,
    sssColor: '#b05e2c',
    sssStrength: 0.16,
    aoStrength: 0.58,
    normalStrength: 0.18,
    envMapIntensity: 0.40,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },
  MAT_Iris_Espresso: {
    color: '#220e04',
    creaseColor: '#0a0301',
    roughness: 0.82,
    metalness: 0.0,
    sheen: 0.12,
    sheenColor: '#462312',
    aoStrength: 0.62,
    normalStrength: 0.12,
    envMapIntensity: 0.18,
    animated: true,
    doubleSided: true,
    freqScale: 0.82,
  },

  // --- V5 Optical Eye Core & Sculpted Eyelid Cushions ---
  MAT_Sclera_IvoryBed: {
    color: '#aba398',
    creaseColor: '#766f66',
    roughness: 0.88,
    metalness: 0.0,
    sheen: 0.16,
    sheenColor: '#d6cfc4',
    envMapIntensity: 0.22,
    animated: false,
    doubleSided: true,
  },
  MAT_Eyelid_CrimsonCushion: {
    color: '#260508',
    creaseColor: '#0e0203',
    roughness: 0.90,
    metalness: 0.0,
    sheen: 0.18,
    sheenColor: '#581218',
    envMapIntensity: 0.14,
    animated: false,
    doubleSided: true,
  },
  MAT_Pupil_VelvetChamber: {
    color: '#040202',
    creaseColor: '#000000',
    roughness: 0.98,
    metalness: 0.0,
    envMapIntensity: 0.0,
    animated: false,
  },
  MAT_Limbal_OrganicRoot: {
    color: '#180c07',
    creaseColor: '#080402',
    roughness: 0.88,
    metalness: 0.0,
    sheen: 0.16,
    sheenColor: '#361b10',
    envMapIntensity: 0.18,
    animated: false,
  },
  MAT_Eyelid_MarginVelvet: {
    color: '#0e0606',
    creaseColor: '#050202',
    roughness: 0.72,
    metalness: 0.0,
    sheen: 0.18,
    sheenColor: '#281212',
    envMapIntensity: 0.16,
    animated: false,
  },
  MAT_Cornea_Optical: {
    color: '#000000',
    creaseColor: '#000000',
    roughness: 0.02,
    metalness: 0.0,
    ior: 1.376,
    clearcoat: 1.0,
    clearcoatRoughness: 0.02,
    transparent: true,
    opacity: 0.035,
    envMapIntensity: 2.1,
    animated: false,
  },
  MAT_TearMeniscus_Wet: {
    color: '#0c1018',
    creaseColor: '#0c1018',
    roughness: 0.025,
    metalness: 0.0,
    ior: 1.34,
    clearcoat: 1.0,
    clearcoatRoughness: 0.025,
    transparent: true,
    opacity: 0.14,
    envMapIntensity: 1.4,
    animated: false,
  },
  MAT_Eyelash_VelvetBlack: {
    color: '#0f0807',
    creaseColor: '#050202',
    roughness: 0.58,
    metalness: 0.0,
    sheen: 0.16,
    sheenColor: '#2e1614',
    envMapIntensity: 0.25,
    animated: false,
  },
  MAT_RearCalyx_MatteBotanical: {
    color: '#0a0203',
    creaseColor: '#030001',
    roughness: 0.95,
    metalness: 0.0,
    envMapIntensity: 0.08,
    animated: false,
    doubleSided: true,
  },
  MAT_DriftingPetal_Ruby: {
    color: '#8f1216',
    creaseColor: '#3f0508',
    roughness: 0.74,
    metalness: 0.0,
    sheen: 0.34,
    sheenColor: '#cb2c32',
    envMapIntensity: 0.38,
    doubleSided: true,
    animated: false,
  },
  MAT_PollenMote_Gold: {
    color: '#e0a442',
    creaseColor: '#9c681c',
    roughness: 0.65,
    metalness: 0.0,
    emissive: '#d99834',
    emissiveIntensity: 0.55,
    envMapIntensity: 0.3,
    animated: false,
  },
};

const materialCache = new Map<string, THREE.MeshPhysicalMaterial>();

export function getCrystalMaterial(matName: string, instanced: boolean): THREE.MeshPhysicalMaterial {
  const key = `${matName}__${instanced ? 'inst' : 'core'}`;
  const hit = materialCache.get(key);
  if (hit) return hit;

  const clean = matName.replace(/\.\d+$/, '');
  const spec = V32_SPECS[clean] ?? V32_SPECS.MAT_Ruby_Deep;
  const isBotanical = !!spec.animated;

  const mat = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(spec.color),
    roughness: spec.roughness,
    metalness: spec.metalness,
    ior: spec.ior ?? 1.45,
    reflectivity: spec.clearcoat ? 0.95 : 0.22,
    clearcoat: spec.clearcoat ?? 0.0,
    clearcoatRoughness: spec.clearcoatRoughness ?? 0.5,
    sheen: spec.sheen ?? 0.0,
    sheenColor: spec.sheenColor ? new THREE.Color(spec.sheenColor) : new THREE.Color('#ffffff'),
    sheenRoughness: spec.sheenRoughness ?? 0.6,
    emissive: spec.emissive ? new THREE.Color(spec.emissive) : new THREE.Color('#000000'),
    emissiveIntensity: spec.emissiveIntensity ?? 0.0,
    envMapIntensity: spec.envMapIntensity ?? 0.35,
    transparent: spec.transparent ?? false,
    opacity: spec.opacity ?? 1.0,
    depthWrite: !(spec.transparent ?? false),
    side: spec.doubleSided ? THREE.DoubleSide : THREE.FrontSide,
  });

  if (isBotanical && (spec.normalStrength ?? 0) > 0) {
    mat.normalMap = getVeinNormalMap();
    mat.normalScale = new THREE.Vector2(spec.normalStrength!, spec.normalStrength!);
  }

  const creaseColor = new THREE.Color(spec.creaseColor);
  const sssColor = new THREE.Color(spec.sssColor ?? spec.color);
  const sssStr = spec.sssStrength ?? 0.0;
  const aoStr = spec.aoStrength ?? 0.0;
  const freqScale = spec.freqScale ?? 1.0;

  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = windUniforms.uTime;
    shader.uniforms.uWindStrength = windUniforms.uWindStrength;
    shader.uniforms.uGustEnvelope = windUniforms.uGustEnvelope;
    shader.uniforms.uCreaseColor = { value: creaseColor };
    shader.uniforms.uSssColor = { value: sssColor };
    shader.uniforms.uSssStrength = { value: sssStr };
    shader.uniforms.uAoStrength = { value: aoStr };
    shader.uniforms.uFreqScale = { value: freqScale };

    if (isBotanical || instanced) {
      shader.vertexShader = shader.vertexShader
        .replace(
          '#include <common>',
          `#include <common>
          attribute vec4 aMotion;
          ${instanced ? 'attribute vec4 aInstancePhase;' : ''}
          uniform float uTime;
          uniform float uWindStrength;
          uniform float uGustEnvelope;
          uniform float uFreqScale;
          varying float vCreaseAO;`
        )
        .replace(
          '#include <begin_vertex>',
          `#include <begin_vertex>
          vCreaseAO = clamp(aMotion.z, 0.0, 1.0);
          ${
            isBotanical
              ? `
          float flex = aMotion.x;
          float tier = aMotion.y;
          float famAmp = aMotion.w;
          float iPhase = ${instanced ? 'aInstancePhase.x' : '0.0'};
          vec2 iXY = ${instanced ? 'aInstancePhase.yz' : 'vec2(0.0)'};
          float iGust = ${instanced ? 'aInstancePhase.w' : '1.0'};

          // Master coherent 12 s travelling spatial wave W(x,t)=A(x)*sin(kx-wt+phi)
          float baseFreq = 1.95 * uFreqScale;
          vec2 windDir = normalize(vec2(0.86, 0.36));
          float flowCoord = dot(iXY, windDir) * 3.1 - uTime * (0.52 * baseFreq) + iPhase * 0.20;
          float regionalWave = sin(flowCoord) * 0.68 + sin(flowCoord * 0.56 + iXY.y * 2.0 + 1.3) * 0.32;
          float slowSwell = 0.74 + 0.26 * sin(uTime * 0.32 + iXY.x * 1.2);
          float amp = uWindStrength * (0.72 + 1.05 * uGustEnvelope) * iGust * slowSwell * famAmp;

          // Root-locked flower/petal displacement (zero spinning! inner iris strictly locked when famAmp <= 0.12)
          float lockMask = famAmp <= 0.12 ? 0.0 : 1.0;
          float sway = flex * 0.0072 * amp * lockMask;
          transformed.x += regionalWave * sway * windDir.x;
          transformed.y += regionalWave * sway * windDir.y;
          transformed.z += cos(flowCoord * 0.80 + 0.4) * sway * 0.38;

          // Delayed trailing secondary sway for slender curved stamens & anthers
          if (tier > 0.78 && famAmp > 0.12) {
            float sWave = sin(flowCoord * 1.45 - 0.65 + uTime * 1.45) * (0.55 + 0.45 * uGustEnvelope);
            float sMag = flex * 0.0095 * amp * (tier > 0.92 ? 1.20 : 1.0);
            transformed.xy += windDir * (sWave * sMag);
            transformed.z += cos(flowCoord * 1.45 - 0.78) * sMag * 0.42;
          }`
              : ''
          }`
        );

      shader.fragmentShader = shader.fragmentShader
        .replace(
          '#include <common>',
          `#include <common>
          uniform vec3 uCreaseColor;
          uniform vec3 uSssColor;
          uniform float uSssStrength;
          uniform float uAoStrength;
          varying float vCreaseAO;`
        )
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
          float aoT = clamp((vCreaseAO - 0.18) / 0.78, 0.0, 1.0);
          float aoFac = mix(1.0 - uAoStrength, 1.0, aoT);
          diffuseColor.rgb = mix(uCreaseColor, diffuseColor.rgb, aoFac);`
        )
        .replace(
          '#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>
          // Subtle velvety grazing backlighting SSS (never mirror-glossy!)
          float rimDot = 1.0 - abs(dot(normalize(vNormal), normalize(vViewPosition)));
          totalEmissiveRadiance += uSssColor * pow(clamp(rimDot, 0.0, 1.0), 3.0) * uSssStrength * aoT;`
        );
    }
  };
  mat.customProgramCacheKey = () => `v6_${clean}_${instanced ? '1' : '0'}`;
  mat.name = matName;
  materialCache.set(key, mat);
  return mat;
}
