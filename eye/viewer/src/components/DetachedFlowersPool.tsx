import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { getCrystalMaterial, windUniforms } from '../materials/crystalMaterials';

export interface DetachCandidateRecord {
  proto: string;
  localIdx: number;
  family: 'ruby' | 'rose' | 'iris';
  layer: string;
  sizeClass?: string;
  position: [number, number, number];
  euler: [number, number, number];
  scale: number;
}

export interface DetachedProtoData {
  prims: { geometry: THREE.BufferGeometry; material: THREE.MeshPhysicalMaterial; matName: string }[];
}

interface PoolSlot {
  active: boolean;
  state: 'RELEASING' | 'DETACHED' | 'DRIFTING' | 'DISSOLVING' | 'INACTIVE';
  cand: DetachCandidateRecord | null;
  isPetal: boolean;
  proto: string;
  pos: THREE.Vector3;
  vel: THREE.Vector3;
  restRot: THREE.Quaternion;
  angCur: THREE.Vector3;
  angVel: THREE.Vector3;
  p0: THREE.Vector3;
  p1: THREE.Vector3;
  p2: THREE.Vector3;
  p3: THREE.Vector3;
  totalTime: number;
  stateTime: number;
  releaseDur: number;
  fullVisDur: number;
  partStart: number;
  partDur: number;
  dissolveDur: number;
  massKg: number;
  dragCoeff: number;
  gravScale: number;
  outImpulse: number;
  dissolve: number;
  moteAccum: number;
  motesSpawned: number;
  group: THREE.Group | null;
  mats: THREE.MeshPhysicalMaterial[];
}

interface Mote {
  alive: boolean;
  pos: THREE.Vector3;
  vel: THREE.Vector3;
  age: number;
  life: number;
  radius: number;
  colorIdx: number;
}

interface DetachedFlowersPoolProps {
  candidates: DetachCandidateRecord[];
  protoMap: Map<string, { geometry: THREE.BufferGeometry; material: THREE.MeshPhysicalMaterial; matName: string }[]>;
  onSetHidden: (proto: string, localIdx: number, hidden: boolean) => void;
  apiRef: React.MutableRefObject<{
    trigger: (includePetal?: boolean, styleHint?: number) => boolean;
    reset: () => void;
    getStats: () => { active: number; totalEvents: number; aliveMotes: number; stateSummary: string[] };
  } | null>;
}

const POOL_SIZE = 8;
const MAX_MOTES = 72;
const FLOOR_Y = -0.34;
const MOTE_BASE_RADIUS = 0.002;
const MOTE_COLORS = [new THREE.Color('#f6efe2'), new THREE.Color('#d4a24e'), new THREE.Color('#a81e26')];

function sampleSharedWind(pos: THREE.Vector3, t: number): THREE.Vector3 {
  const dir = new THREE.Vector3(0.86, 0.36, -0.14).normalize();
  const gust = Math.pow(0.65 * (0.5 + 0.5 * Math.sin((2 * Math.PI * t) / 12.0)) + 0.35 * (0.5 + 0.5 * Math.sin((2 * Math.PI * t) / 19.4 + 1.9)), 2);
  const proj = pos.dot(dir);
  const wave = 0.65 * Math.sin(3.1 * proj - 1.1 * t) + 0.35 * Math.sin(1.74 * proj - 0.75 * t + pos.y * 2.0 + 1.3);
  const wStr = windUniforms.uWindStrength.value;
  const speed = (0.085 * (0.82 + 0.22 * wave) + 0.068 * gust) * Math.max(0.1, wStr);
  const turb = 0.085 * 0.08;
  return new THREE.Vector3(
    dir.x * speed + Math.sin(pos.y * 3.2 + t * 0.55) * turb,
    dir.y * speed + Math.sin(pos.x * 2.7 + t * 0.48 + 1.1) * turb,
    dir.z * speed + Math.cos(pos.x * 2.3 - pos.y * 1.9 + t * 0.41) * turb
  );
}

function evalBezier(p0: THREE.Vector3, p1: THREE.Vector3, p2: THREE.Vector3, p3: THREE.Vector3, u: number, out: THREE.Vector3): THREE.Vector3 {
  const cu = Math.max(0, Math.min(1, u));
  const m = 1 - cu;
  return out.set(
    m * m * m * p0.x + 3 * m * m * cu * p1.x + 3 * m * cu * cu * p2.x + cu * cu * cu * p3.x,
    m * m * m * p0.y + 3 * m * m * cu * p1.y + 3 * m * cu * cu * p2.y + cu * cu * cu * p3.y,
    m * m * m * p0.z + 3 * m * m * cu * p1.z + 3 * m * cu * cu * p2.z + cu * cu * cu * p3.z
  );
}

export function DetachedFlowersPool({ candidates, protoMap, onSetHidden, apiRef }: DetachedFlowersPoolProps) {
  const poolRootRef = useRef<THREE.Group>(null);
  const motesMeshRef = useRef<THREE.InstancedMesh>(null);
  const cursorRef = useRef(0);
  const eventCountRef = useRef(0);
  const cooldownRef = useRef(4.8);
  const tmpTarget = useMemo(() => new THREE.Vector3(), []);
  const tmpDummy = useMemo(() => new THREE.Object3D(), []);
  const tmpQuat = useMemo(() => new THREE.Quaternion(), []);
  const tmpEuler = useMemo(() => new THREE.Euler(), []);

  const slots = useMemo<PoolSlot[]>(
    () =>
      Array.from({ length: POOL_SIZE }, () => ({
        active: false,
        state: 'INACTIVE',
        cand: null,
        isPetal: false,
        proto: '',
        pos: new THREE.Vector3(),
        vel: new THREE.Vector3(),
        restRot: new THREE.Quaternion(),
        angCur: new THREE.Vector3(),
        angVel: new THREE.Vector3(),
        p0: new THREE.Vector3(),
        p1: new THREE.Vector3(),
        p2: new THREE.Vector3(),
        p3: new THREE.Vector3(),
        totalTime: 0,
        stateTime: 0,
        releaseDur: 0.65,
        fullVisDur: 2.2,
        partStart: 1.95,
        partDur: 1.5,
        dissolveDur: 2.6,
        massKg: 0.011,
        dragCoeff: 1.45,
        gravScale: 0.22,
        outImpulse: 0.055,
        dissolve: 0,
        moteAccum: 0,
        motesSpawned: 0,
        group: null,
        mats: [],
      })),
    []
  );

  const motes = useMemo<Mote[]>(
    () =>
      Array.from({ length: MAX_MOTES }, (_, i) => ({
        alive: false,
        pos: new THREE.Vector3(),
        vel: new THREE.Vector3(),
        age: 0,
        life: 2.0,
        radius: 0.0022,
        colorIdx: i % 10 < 5 ? 0 : i % 10 < 8 ? 1 : 2,
      })),
    []
  );

  const moteGeo = useMemo(() => new THREE.IcosahedronGeometry(MOTE_BASE_RADIUS, 1), []);
  const moteMat = useMemo(() => new THREE.MeshBasicMaterial({ color: '#ffffff', toneMapped: false }), []);

  const spawnMote = (origin: THREE.Vector3, baseVel: THREE.Vector3) => {
    const m = motes.find((x) => !x.alive);
    if (!m) return;
    const ang = Math.random() * Math.PI * 2;
    const rad = 0.012 + Math.random() * 0.022;
    m.alive = true;
    m.pos.set(origin.x + Math.cos(ang) * rad, origin.y + Math.sin(ang) * rad, origin.z + (Math.random() - 0.5) * 0.016);
    m.vel.set(baseVel.x * 0.55 + (Math.random() - 0.5) * 0.02, baseVel.y * 0.55 + 0.006 + Math.random() * 0.016, baseVel.z * 0.55 + (Math.random() - 0.5) * 0.02);
    m.age = 0;
    m.life = 1.6 + Math.random() * 1.0;
    m.radius = 0.0018 + Math.random() * 0.0016;
  };

  const clearSlotGroup = (s: PoolSlot) => {
    if (s.group && poolRootRef.current) {
      poolRootRef.current.remove(s.group);
    }
    for (const mat of s.mats) mat.dispose();
    s.group = null;
    s.mats = [];
  };

  const trigger = (includePetal = false, styleHint = -1): boolean => {
    const s = slots.find((x) => !x.active);
    if (!s || !poolRootRef.current) return false;
    const usePetal = includePetal && protoMap.has('SM_Ruby_DetachedPetal');
    let cand: DetachCandidateRecord | null = null;
    let proto = 'SM_Ruby_DetachedPetal';

    if (!usePetal) {
      if (candidates.length === 0) return false;
      for (let a = 0; a < candidates.length; a++) {
        const idx = (cursorRef.current + a) % candidates.length;
        const c = candidates[idx];
        if (slots.some((o) => o.active && o.cand && o.cand.proto === c.proto && o.cand.localIdx === c.localIdx)) continue;
        if (slots.some((o) => o.active && Math.hypot(c.position[0] - o.p0.x, c.position[1] - o.p0.y) < 0.14)) continue;
        cand = c;
        proto = c.proto;
        cursorRef.current = (idx + 1) % candidates.length;
        break;
      }
      if (!cand) return false;
    }

    const prims = protoMap.get(proto);
    if (!prims || prims.length === 0) return false;

    clearSlotGroup(s);
    const grp = new THREE.Group();
    const mats: THREE.MeshPhysicalMaterial[] = [];
    for (const prim of prims) {
      const mat = getCrystalMaterial(prim.matName, false).clone();
      mat.transparent = true;
      mat.opacity = 1.0;
      mat.depthWrite = true;
      mats.push(mat);
      const mesh = new THREE.Mesh(prim.geometry, mat);
      mesh.frustumCulled = false;
      grp.add(mesh);
    }

    if (cand) {
      s.p0.set(cand.position[0], cand.position[1], cand.position[2]);
      tmpEuler.set(cand.euler[0], cand.euler[1], cand.euler[2], 'XYZ');
      s.restRot.setFromEuler(tmpEuler);
      grp.scale.setScalar(cand.scale);
      onSetHidden(cand.proto, cand.localIdx, true);
      s.massKg = cand.sizeClass === 'hero' ? 0.0145 : cand.sizeClass === 'medium' ? 0.011 : 0.0085;
      s.dragCoeff = cand.sizeClass === 'hero' ? 1.32 : 1.52;
    } else {
      s.p0.set(-0.29, 0.20, 0.04);
      tmpEuler.set(0.2, -0.3, 0.6, 'XYZ');
      s.restRot.setFromEuler(tmpEuler);
      grp.scale.setScalar(1.1);
      s.massKg = 0.0038;
      s.dragCoeff = 1.95;
    }

    const style = styleHint >= 0 ? styleHint % 3 : eventCountRef.current % 3;
    const sgn = s.p0.x >= 0 ? 1 : -1;
    if (style === 0) {
      s.p1.copy(s.p0).add(new THREE.Vector3(sgn * 0.05, 0.07, 0.03));
      s.p2.copy(s.p0).add(new THREE.Vector3(sgn * 0.22, 0.20, -0.04));
      s.p3.copy(s.p0).add(new THREE.Vector3(sgn * 0.46, 0.34, -0.18));
    } else if (style === 1) {
      s.p1.copy(s.p0).add(new THREE.Vector3(sgn * 0.08, 0.03, 0.04));
      s.p2.copy(s.p0).add(new THREE.Vector3(sgn * 0.28, 0.08, 0.01));
      s.p3.copy(s.p0).add(new THREE.Vector3(sgn * 0.52, 0.06, -0.16));
    } else {
      const ys = s.p0.y < 0 ? -1 : 1;
      s.p1.copy(s.p0).add(new THREE.Vector3(sgn * 0.04, ys * 0.03, 0.07));
      s.p2.copy(s.p0).add(new THREE.Vector3(sgn * 0.14, ys * 0.05, 0.18));
      s.p3.copy(s.p0).add(new THREE.Vector3(sgn * 0.34, ys * 0.06, 0.28));
    }

    s.pos.copy(s.p0);
    s.vel.set(0, 0, 0);
    s.angCur.set(0, 0, 0);
    s.angVel.set(
      THREE.MathUtils.degToRad((3 + Math.random() * 5.5) * (Math.random() > 0.5 ? 1 : -1)),
      THREE.MathUtils.degToRad((4 + Math.random() * 6.0) * (Math.random() > 0.5 ? 1 : -1)),
      THREE.MathUtils.degToRad((2.5 + Math.random() * 5.0) * (Math.random() > 0.5 ? 1 : -1))
    );
    s.cand = cand;
    s.isPetal = usePetal;
    s.proto = proto;
    s.totalTime = 0;
    s.stateTime = 0;
    s.releaseDur = 0.65;
    s.fullVisDur = 2.1;
    s.partStart = 1.9;
    s.partDur = 1.5;
    s.dissolveDur = 2.6;
    s.dissolve = 0;
    s.moteAccum = 0;
    s.motesSpawned = 0;
    s.active = true;
    s.state = 'RELEASING';
    s.group = grp;
    s.mats = mats;

    grp.position.copy(s.pos);
    grp.quaternion.copy(s.restRot);
    poolRootRef.current.add(grp);
    eventCountRef.current++;
    return true;
  };

  const reset = () => {
    for (const s of slots) {
      if (s.cand) onSetHidden(s.cand.proto, s.cand.localIdx, false);
      clearSlotGroup(s);
      s.active = false;
      s.state = 'INACTIVE';
      s.cand = null;
      s.dissolve = 0;
    }
    for (const m of motes) m.alive = false;
    if (motesMeshRef.current) {
      motesMeshRef.current.count = 0;
      tmpDummy.position.set(0, -100, 0);
      tmpDummy.scale.setScalar(0);
      tmpDummy.updateMatrix();
      for (let i = 0; i < MAX_MOTES; i++) motesMeshRef.current.setMatrixAt(i, tmpDummy.matrix);
      motesMeshRef.current.instanceMatrix.needsUpdate = true;
    }
    cooldownRef.current = 5.5;
  };

  useLayoutEffect(() => {
    const im = motesMeshRef.current;
    if (!im) return;
    im.count = 0;
    tmpDummy.position.set(0, -100, 0);
    tmpDummy.scale.setScalar(0);
    tmpDummy.updateMatrix();
    for (let i = 0; i < MAX_MOTES; i++) {
      im.setMatrixAt(i, tmpDummy.matrix);
      im.setColorAt(i, MOTE_COLORS[motes[i].colorIdx]);
    }
    im.instanceMatrix.needsUpdate = true;
    if (im.instanceColor) im.instanceColor.needsUpdate = true;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    return () => {
      moteGeo.dispose();
      moteMat.dispose();
    };
  }, [moteGeo, moteMat]);

  useEffect(() => {
    apiRef.current = {
      trigger,
      reset,
      getStats: () => ({
        active: slots.filter((x) => x.active).length,
        totalEvents: eventCountRef.current,
        aliveMotes: motes.filter((x) => x.alive).length,
        stateSummary: slots.filter((x) => x.active).map((x) => `${x.proto}:${x.state}:${x.dissolve.toFixed(2)}`),
      }),
    };
    return () => {
      reset();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candidates, protoMap]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.04);
    const t = windUniforms.uTime.value;

    // Gentle rare automatic scheduler
    if (windUniforms.uWindStrength.value > 0.05) {
      cooldownRef.current -= dt;
      if (cooldownRef.current <= 0) {
        trigger(Math.random() < 0.25);
        cooldownRef.current = 6.0 + Math.random() * 5.5;
      }
    }

    for (const s of slots) {
      if (!s.active || !s.group) continue;
      s.totalTime += dt;
      s.stateTime += dt;
      const w = sampleSharedWind(s.pos, t);
      const outDir = tmpTarget.copy(s.p1).sub(s.p0).normalize();
      const totalFlight = Math.max(1, s.fullVisDur + s.dissolveDur);

      if (s.state === 'RELEASING') {
        const prog = Math.min(1, s.totalTime / s.releaseDur);
        const kEff = 18.0 * (1 - prog) * (1 - prog);
        const cEff = 2 * 0.85 * Math.sqrt(18.0 * s.massKg);
        const pull = outDir.clone().multiplyScalar(s.outImpulse * s.massKg * 12.0 * Math.pow(prog, 1.4)).addScaledVector(w, s.massKg * 0.25);
        const spring = s.pos.clone().sub(s.p0).multiplyScalar(-kEff).addScaledVector(s.vel, -cEff);
        s.vel.addScaledVector(spring.add(pull).divideScalar(s.massKg), dt).clampLength(0, 0.15);
        s.pos.addScaledVector(s.vel, dt);
        const disp = s.pos.clone().sub(s.p0);
        if (disp.length() > 0.015) s.pos.copy(s.p0).addScaledVector(disp.normalize(), 0.015);
        s.angCur.copy(s.angVel).multiplyScalar(0.12 * prog * prog);
        if (s.totalTime >= s.releaseDur) {
          if (s.vel.length() < s.outImpulse * 0.45) s.vel.copy(outDir).multiplyScalar(s.outImpulse);
          s.state = 'DETACHED';
          s.stateTime = 0;
        }
      } else {
        const ft = s.totalTime - s.releaseDur;
        const vRel = s.vel.clone().sub(w);
        const fDrag = vRel.clone().multiplyScalar(-0.0022 * s.dragCoeff * vRel.length() - 0.026);
        const fGrav = new THREE.Vector3(0, -s.massKg * 9.81 * s.gravScale * 0.012, 0);
        const bez = evalBezier(s.p0, s.p1, s.p2, s.p3, ft / totalFlight, new THREE.Vector3());
        const fBez = bez.sub(s.pos).multiplyScalar(s.massKg * 2.15);
        s.vel.addScaledVector(fDrag.add(fGrav).add(fBez).divideScalar(s.massKg), dt).clampLength(0, 0.16);
        s.pos.addScaledVector(s.vel, dt);

        // Eye ellipsoid exclusion & floor cushion
        const ex = (s.pos.x + 0.02) / 0.365;
        const ey = s.pos.y / 0.185;
        const ez = s.pos.z / 0.175;
        const er = Math.hypot(ex, ey, ez);
        if (er < 1.0 && er > 1e-4) s.pos.set(-0.02 + (ex / er) * 0.37, (ey / er) * 0.188, (ez / er) * 0.178);
        if (s.pos.y < FLOOR_Y + 0.038) {
          s.pos.y = FLOOR_Y + 0.038;
          if (s.vel.y < 0) s.vel.y *= -0.15;
        }
        s.angCur.multiplyScalar(Math.exp(-0.22 * dt)).addScaledVector(s.angVel, 0.22 * dt);

        if (s.state === 'DETACHED' && s.stateTime >= 0.35) {
          s.state = 'DRIFTING';
          s.stateTime = 0;
        } else if (s.state === 'DRIFTING' && ft >= s.fullVisDur) {
          s.state = 'DISSOLVING';
          s.stateTime = 0;
        }

        if (ft >= s.partStart && ft <= s.partStart + s.partDur && s.motesSpawned < 10) {
          s.moteAccum += dt;
          if (s.moteAccum >= 0.16) {
            s.moteAccum = 0;
            spawnMote(s.pos, s.vel);
            s.motesSpawned++;
          }
        }

        if (s.state === 'DISSOLVING') {
          const du = Math.min(1, s.stateTime / s.dissolveDur);
          s.dissolve = du * du * (3 - 2 * du);
          for (const mat of s.mats) mat.opacity = Math.max(0, 1 - s.dissolve);
          if (du >= 1) {
            if (s.cand) onSetHidden(s.cand.proto, s.cand.localIdx, false);
            clearSlotGroup(s);
            s.active = false;
            s.state = 'INACTIVE';
            s.cand = null;
            continue;
          }
        }
      }

      tmpEuler.set(s.angCur.x, s.angCur.y, s.angCur.z, 'XYZ');
      tmpQuat.setFromEuler(tmpEuler);
      s.group.position.copy(s.pos);
      s.group.quaternion.copy(s.restRot).multiply(tmpQuat);
    }

    if (motesMeshRef.current) {
      const im = motesMeshRef.current;
      let writeIdx = 0;
      for (let i = 0; i < MAX_MOTES; i++) {
        const m = motes[i];
        if (!m.alive) continue;
        m.age += dt;
        if (m.age >= m.life) {
          m.alive = false;
          continue;
        }
        const w = sampleSharedWind(m.pos, t);
        m.vel.multiplyScalar(0.94).addScaledVector(w, 0.06);
        m.pos.addScaledVector(m.vel, dt);
        const env = Math.pow(Math.sin(Math.max(0, Math.min(1, m.age / m.life)) * Math.PI), 0.7);
        tmpDummy.position.copy(m.pos);
        tmpDummy.scale.setScalar((m.radius / MOTE_BASE_RADIUS) * env);
        tmpDummy.updateMatrix();
        im.setMatrixAt(writeIdx, tmpDummy.matrix);
        im.setColorAt(writeIdx, MOTE_COLORS[m.colorIdx]);
        writeIdx++;
      }
      im.count = writeIdx;
      if (writeIdx > 0) {
        im.instanceMatrix.needsUpdate = true;
        if (im.instanceColor) im.instanceColor.needsUpdate = true;
      }
    }
  });

  return (
    <>
      <group ref={poolRootRef} name="V71_DETACHED_FLOWERS_POOL" />
      <instancedMesh ref={motesMeshRef} args={[moteGeo, moteMat, MAX_MOTES]} frustumCulled={false} name="V71_DISSOLUTION_MOTES" />
    </>
  );
}
