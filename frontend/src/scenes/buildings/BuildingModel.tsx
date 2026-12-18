import React, { useMemo, useRef, useState } from 'react';
import { useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { DistrictBuilding } from '../district/districtLayout';

interface BuildingModelProps {
  building: DistrictBuilding;
  isSelected: boolean;
  isHovered: boolean;
  assemblyProgress?: number;
  reducedMotion?: boolean;
  onHover: (id: string | null) => void;
  onSelect: (building: DistrictBuilding) => void;
}

export const BuildingModel: React.FC<BuildingModelProps> = ({
  building,
  isSelected,
  isHovered,
  assemblyProgress = 1,
  reducedMotion = false,
  onHover,
  onSelect,
}) => {
  const gltf = useGLTF(building.modelUrl);
  const groupRef = useRef<THREE.Group>(null);
  const [localReady] = useState(true);

  const clonedScene = useMemo(() => {
    const clone = gltf.scene.clone(true);
    clone.traverse((child: THREE.Object3D) => {
      if ((child as THREE.Mesh).isMesh) {
        const mesh = child as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
      }
    });
    return clone;
  }, [gltf.scene]);

  useFrame((_, delta) => {
    if (!groupRef.current || !localReady) return;
    const targetY =
      reducedMotion
        ? 0
        : isSelected || isHovered
        ? 0.24
        : (1 - assemblyProgress) * -0.45;
    const targetScale =
      reducedMotion
        ? building.scale
        : building.scale * (isSelected ? 1.035 : isHovered ? 1.02 : 1.0);
    groupRef.current.position.y = THREE.MathUtils.lerp(
      groupRef.current.position.y,
      building.position[1] + targetY,
      Math.min(1, delta * 7)
    );
    groupRef.current.scale.setScalar(
      THREE.MathUtils.lerp(groupRef.current.scale.x, targetScale, Math.min(1, delta * 8))
    );
  });

  const active = isSelected || isHovered;
  const [fw, fd] = building.footprint;

  return (
    <group
      position={[building.position[0], 0, building.position[2]]}
      rotation={[0, building.rotationY, 0]}
    >
      {/* Architectural selection/highlight plinth ring */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]} receiveShadow>
        <planeGeometry args={[fw + 0.35, fd + 0.35]} />
        <meshStandardMaterial
          color={active ? building.accentColor : '#D8D2C5'}
          transparent
          opacity={active ? 0.38 : 0.22}
          roughness={0.9}
        />
      </mesh>

      {active && (
        <mesh position={[0, 0.035, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[Math.max(fw, fd) * 0.56, Math.max(fw, fd) * 0.6, 4]} />
          <meshBasicMaterial color={building.accentColor} transparent opacity={0.85} />
        </mesh>
      )}

      <group
        ref={groupRef}
        onPointerOver={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'pointer';
          onHover(building.id);
        }}
        onPointerOut={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'auto';
          onHover(null);
        }}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(building);
        }}
      >
        <primitive object={clonedScene} />
      </group>
    </group>
  );
};
