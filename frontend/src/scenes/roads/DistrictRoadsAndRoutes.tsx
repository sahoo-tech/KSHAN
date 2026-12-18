import React, { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

interface DistrictRoadsProps {
  highlightStage?: 'all' | 'ecosystem' | 'retail' | 'transaction' | 'logistics';
  reducedMotion?: boolean;
}

export const DistrictRoadsAndRoutes: React.FC<DistrictRoadsProps> = ({
  highlightStage = 'all',
  reducedMotion = false,
}) => {
  const pulseSupplyRef = useRef<THREE.Mesh>(null);
  const pulseDeliveryRef = useRef<THREE.Mesh>(null);
  const pulseTxRef = useRef<THREE.Mesh>(null);

  const supplyCurve = useMemo(
    () =>
      new THREE.CatmullRomCurve3([
        new THREE.Vector3(6.8, 0.14, -6.2), // Supplier
        new THREE.Vector3(2.8, 0.14, -6.4),
        new THREE.Vector3(-2.0, 0.14, -6.2), // Warehouse
        new THREE.Vector3(-4.4, 0.14, -2.5),
        new THREE.Vector3(-6.4, 0.14, 0.8), // Kirana
      ]),
    []
  );

  const deliveryCurve = useMemo(
    () =>
      new THREE.CatmullRomCurve3([
        new THREE.Vector3(8.0, 0.14, 0.4), // Delivery Hub
        new THREE.Vector3(3.8, 0.14, 0.3),
        new THREE.Vector3(-1.4, 0.14, 0.3),
        new THREE.Vector3(-6.4, 0.14, 0.3),
        new THREE.Vector3(-6.4, 0.14, 6.2), // Customer Plaza
        new THREE.Vector3(-1.4, 0.14, 6.2),
        new THREE.Vector3(3.8, 0.14, 6.2),
        new THREE.Vector3(8.0, 0.14, 3.8),
      ]),
    []
  );

  const txCurve = useMemo(
    () =>
      new THREE.CatmullRomCurve3([
        new THREE.Vector3(-1.4, 0.16, 5.5),
        new THREE.Vector3(-3.8, 0.16, 5.2),
        new THREE.Vector3(-6.4, 0.16, 4.6),
      ]),
    []
  );

  const supplyTube = useMemo(() => new THREE.TubeGeometry(supplyCurve, 48, 0.06, 8, false), [supplyCurve]);
  const deliveryTube = useMemo(() => new THREE.TubeGeometry(deliveryCurve, 64, 0.055, 8, false), [deliveryCurve]);
  const txTube = useMemo(() => new THREE.TubeGeometry(txCurve, 28, 0.05, 8, false), [txCurve]);

  useFrame(({ clock }) => {
    if (reducedMotion) return;
    const t = clock.getElapsedTime();
    if (pulseSupplyRef.current) {
      const pt = supplyCurve.getPointAt((t * 0.14) % 1);
      pulseSupplyRef.current.position.copy(pt).setY(0.26);
    }
    if (pulseDeliveryRef.current) {
      const pt = deliveryCurve.getPointAt((t * 0.11 + 0.3) % 1);
      pulseDeliveryRef.current.position.copy(pt).setY(0.26);
    }
    if (pulseTxRef.current) {
      const pt = txCurve.getPointAt((t * 0.25) % 1);
      pulseTxRef.current.position.copy(pt).setY(0.28);
    }
  });

  const showSupply = highlightStage === 'all' || highlightStage === 'ecosystem' || highlightStage === 'logistics';
  const showDelivery = highlightStage === 'all' || highlightStage === 'ecosystem' || highlightStage === 'logistics';
  const showTx = highlightStage === 'all' || highlightStage === 'retail' || highlightStage === 'transaction';

  return (
    <group>
      {/* Architectural Stepped Plinth Base */}
      <mesh position={[0.6, -0.38, -1.6]} receiveShadow>
        <boxGeometry args={[26, 0.72, 23]} />
        <meshStandardMaterial color="#E6E0D3" roughness={0.92} />
      </mesh>
      <mesh position={[0.6, -0.78, -1.6]} receiveShadow>
        <boxGeometry args={[27.2, 0.16, 24.2]} />
        <meshStandardMaterial color="#20211F" roughness={0.7} />
      </mesh>

      {/* Architectural Grid Lines on Maquette Deck */}
      <gridHelper args={[24, 24, '#B9B5AB', '#D5CFC3']} position={[0.6, 0.005, -1.6]} />

      {/* East-West Boulevard Roadway */}
      <mesh position={[0.6, 0.015, 0.3]} receiveShadow>
        <boxGeometry args={[21.5, 0.03, 1.9]} />
        <meshStandardMaterial color="#30312E" roughness={0.85} />
      </mesh>
      {/* Southern Customer Promenade Road */}
      <mesh position={[0.6, 0.015, 6.2]} receiveShadow>
        <boxGeometry args={[21.5, 0.03, 1.5]} />
        <meshStandardMaterial color="#30312E" roughness={0.85} />
      </mesh>
      {/* Northern Logistics Corridor */}
      <mesh position={[1.4, 0.015, -5.6]} receiveShadow>
        <boxGeometry args={[19.5, 0.03, 1.65]} />
        <meshStandardMaterial color="#30312E" roughness={0.85} />
      </mesh>
      {/* Cross Streets (West & East Connectors) */}
      <mesh position={[-4.2, 0.015, 0.2]} receiveShadow>
        <boxGeometry args={[1.4, 0.03, 13.5]} />
        <meshStandardMaterial color="#30312E" roughness={0.85} />
      </mesh>
      <mesh position={[6.8, 0.015, 0.2]} receiveShadow>
        <boxGeometry args={[1.5, 0.03, 13.5]} />
        <meshStandardMaterial color="#30312E" roughness={0.85} />
      </mesh>

      {/* Dashed Architectural Road Markings */}
      {[-8, -5.5, -3, -0.5, 2, 4.5, 7, 9.5].map((x) => (
        <mesh key={`dash-${x}`} position={[x, 0.034, 0.3]} receiveShadow>
          <boxGeometry args={[1.05, 0.01, 0.08]} />
          <meshStandardMaterial color="#F3F0E8" roughness={0.8} />
        </mesh>
      ))}

      {/* Supply Corridor Route (Muted Cobalt) */}
      {showSupply && (
        <mesh geometry={supplyTube}>
          <meshStandardMaterial
            color="#526B91"
            emissive="#526B91"
            emissiveIntensity={highlightStage === 'logistics' ? 0.35 : 0.12}
            roughness={0.45}
          />
        </mesh>
      )}

      {/* Delivery Route (Oxidised Orange) */}
      {showDelivery && (
        <mesh geometry={deliveryTube}>
          <meshStandardMaterial
            color="#C56C45"
            emissive="#C56C45"
            emissiveIntensity={highlightStage === 'logistics' ? 0.38 : 0.14}
            roughness={0.45}
          />
        </mesh>
      )}

      {/* Transaction / Shared Basket Pulse Route (Muted Sage) */}
      {showTx && (
        <mesh geometry={txTube}>
          <meshStandardMaterial
            color="#89947D"
            emissive="#89947D"
            emissiveIntensity={highlightStage === 'transaction' ? 0.4 : 0.15}
            roughness={0.45}
          />
        </mesh>
      )}

      {/* Purposeful Goods & Transaction Markers */}
      {!reducedMotion && showSupply && (
        <mesh ref={pulseSupplyRef}>
          <boxGeometry args={[0.24, 0.24, 0.24]} />
          <meshStandardMaterial color="#526B91" roughness={0.35} />
        </mesh>
      )}
      {!reducedMotion && showDelivery && (
        <mesh ref={pulseDeliveryRef}>
          <boxGeometry args={[0.22, 0.22, 0.22]} />
          <meshStandardMaterial color="#C56C45" roughness={0.35} />
        </mesh>
      )}
      {!reducedMotion && showTx && (
        <mesh ref={pulseTxRef}>
          <boxGeometry args={[0.2, 0.2, 0.2]} />
          <meshStandardMaterial color="#89947D" roughness={0.35} />
        </mesh>
      )}
    </group>
  );
};
