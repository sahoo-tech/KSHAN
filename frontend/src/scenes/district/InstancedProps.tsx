import React, { useMemo } from 'react';
import { useGLTF } from '@react-three/drei';

const CRATE_POSITIONS: Array<[number, number, number, number]> = [
  [-0.2, 0, -6.1, 0.2],
  [4.8, 0, -6.2, -0.3],
  [-8.4, 0, 2.2, 0.5],
  [9.2, 0, 2.2, 0],
];

const TREE_POSITIONS: Array<[number, number, number]> = [
  [-9.2, 0, 4.9],
  [-3.8, 0, 4.9],
  [1.2, 0, 4.9],
  [6.0, 0, 4.9],
  [-9.2, 0, -1.2],
  [1.2, 0, -1.2],
];

export const InstancedProps: React.FC = () => {
  const crateGltf = useGLTF('/models/crate_cluster.glb');
  const treeGltf = useGLTF('/models/street_furniture.glb');

  const crates = useMemo(
    () =>
      CRATE_POSITIONS.map((pos, idx) => {
        const clone = crateGltf.scene.clone(true);
        clone.traverse((c: any) => {
          if (c.isMesh) {
            c.castShadow = true;
            c.receiveShadow = true;
          }
        });
        return { key: `crate-${idx}`, scene: clone, pos };
      }),
    [crateGltf.scene]
  );

  const trees = useMemo(
    () =>
      TREE_POSITIONS.map((pos, idx) => {
        const clone = treeGltf.scene.clone(true);
        clone.traverse((c: any) => {
          if (c.isMesh) {
            c.castShadow = true;
            c.receiveShadow = true;
          }
        });
        return { key: `tree-${idx}`, scene: clone, pos };
      }),
    [treeGltf.scene]
  );

  return (
    <group>
      {crates.map((c) => (
        <primitive
          key={c.key}
          object={c.scene}
          position={[c.pos[0], c.pos[1], c.pos[2]]}
          rotation={[0, c.pos[3], 0]}
          scale={0.75}
        />
      ))}
      {trees.map((t) => (
        <primitive key={t.key} object={t.scene} position={t.pos} scale={0.72} />
      ))}
    </group>
  );
};
