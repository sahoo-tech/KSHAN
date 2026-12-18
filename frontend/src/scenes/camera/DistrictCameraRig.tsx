import React, { useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { CAMERA_KEYFRAMES, type DistrictBuilding } from '../district/districtLayout';

interface DistrictCameraRigProps {
  scrollProgress: number;
  selectedBuilding: DistrictBuilding | null;
  reducedMotion?: boolean;
}

function sampleKeyframes(progress: number): { pos: THREE.Vector3; target: THREE.Vector3 } {
  const p = THREE.MathUtils.clamp(progress, 0, 1);
  let start = CAMERA_KEYFRAMES[0];
  let end = CAMERA_KEYFRAMES[CAMERA_KEYFRAMES.length - 1];

  for (let i = 0; i < CAMERA_KEYFRAMES.length - 1; i++) {
    const a = CAMERA_KEYFRAMES[i];
    const b = CAMERA_KEYFRAMES[i + 1];
    if (p >= a.progress && p <= b.progress) {
      start = a;
      end = b;
      break;
    }
  }

  const span = Math.max(0.0001, end.progress - start.progress);
  const localT = THREE.MathUtils.smoothstep((p - start.progress) / span, 0, 1);

  const pos = new THREE.Vector3(...start.position).lerp(new THREE.Vector3(...end.position), localT);
  const target = new THREE.Vector3(...start.target).lerp(new THREE.Vector3(...end.target), localT);
  return { pos, target };
}

export const DistrictCameraRig: React.FC<DistrictCameraRigProps> = ({
  scrollProgress,
  selectedBuilding,
  reducedMotion = false,
}) => {
  const { camera } = useThree();
  const currentTarget = useRef(new THREE.Vector3(0.5, 0.8, -1.2));
  const desiredPos = useMemo(() => new THREE.Vector3(), []);
  const desiredTarget = useMemo(() => new THREE.Vector3(), []);

  useFrame((_, delta) => {
    if (selectedBuilding) {
      const [bx, by, bz] = selectedBuilding.position;
      desiredPos.set(bx + 6.4, by + 5.2, bz + 9.2);
      desiredTarget.set(bx, by + 1.1, bz);
    } else {
      const { pos, target } = sampleKeyframes(scrollProgress);
      desiredPos.copy(pos);
      desiredTarget.copy(target);
    }

    const alpha = reducedMotion ? 1 : Math.min(1, delta * 3.8);
    camera.position.lerp(desiredPos, alpha);
    currentTarget.current.lerp(desiredTarget, alpha);
    camera.lookAt(currentTarget.current);
  });

  return null;
};
