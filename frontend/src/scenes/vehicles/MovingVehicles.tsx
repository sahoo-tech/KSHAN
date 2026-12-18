import React, { useMemo, useRef } from 'react';
import { useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export const MovingVehicles: React.FC<{ reducedMotion?: boolean }> = ({ reducedMotion = false }) => {
  const vanGltf = useGLTF('/models/delivery_van.glb');
  const scooterGltf = useGLTF('/models/delivery_scooter.glb');

  const vanRef = useRef<THREE.Group>(null);
  const scooterRef = useRef<THREE.Group>(null);

  const vanScene = useMemo(() => {
    const c = vanGltf.scene.clone(true);
    c.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    return c;
  }, [vanGltf.scene]);

  const scooterScene = useMemo(() => {
    const c = scooterGltf.scene.clone(true);
    c.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    return c;
  }, [scooterGltf.scene]);

  const vanRoute = useMemo(
    () =>
      new THREE.CatmullRomCurve3(
        [
          new THREE.Vector3(6.8, 0.04, -5.6),
          new THREE.Vector3(-4.2, 0.04, -5.6),
          new THREE.Vector3(-4.2, 0.04, 0.3),
          new THREE.Vector3(-6.4, 0.04, 0.3),
          new THREE.Vector3(-4.2, 0.04, 0.3),
          new THREE.Vector3(6.8, 0.04, 0.3),
          new THREE.Vector3(6.8, 0.04, -5.6),
        ],
        true
      ),
    []
  );

  const scooterRoute = useMemo(
    () =>
      new THREE.CatmullRomCurve3(
        [
          new THREE.Vector3(6.8, 0.04, 0.3),
          new THREE.Vector3(-4.2, 0.04, 0.3),
          new THREE.Vector3(-4.2, 0.04, 6.2),
          new THREE.Vector3(6.8, 0.04, 6.2),
          new THREE.Vector3(6.8, 0.04, 0.3),
        ],
        true
      ),
    []
  );

  useFrame(({ clock }) => {
    const t = reducedMotion ? 0.15 : clock.getElapsedTime();
    if (vanRef.current) {
      const u = (t * 0.045) % 1;
      const pos = vanRoute.getPointAt(u);
      const look = vanRoute.getPointAt((u + 0.01) % 1);
      vanRef.current.position.copy(pos);
      vanRef.current.lookAt(look);
    }
    if (scooterRef.current) {
      const u = (t * 0.075 + 0.35) % 1;
      const pos = scooterRoute.getPointAt(u);
      const look = scooterRoute.getPointAt((u + 0.01) % 1);
      scooterRef.current.position.copy(pos);
      scooterRef.current.lookAt(look);
    }
  });

  return (
    <group>
      <group ref={vanRef} scale={0.62}>
        <primitive object={vanScene} />
      </group>
      <group ref={scooterRef} scale={0.7}>
        <primitive object={scooterScene} />
      </group>
    </group>
  );
};
