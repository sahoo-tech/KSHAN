import React, { Component, Suspense, useEffect, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { ContactShadows } from '@react-three/drei';
import { DISTRICT_BUILDINGS, type DistrictBuilding } from './districtLayout';
import { BuildingModel } from '../buildings/BuildingModel';
import { DistrictRoadsAndRoutes } from '../roads/DistrictRoadsAndRoutes';
import { MovingVehicles } from '../vehicles/MovingVehicles';
import { InstancedProps } from './InstancedProps';
import { DistrictCameraRig } from '../camera/DistrictCameraRig';
import { DistrictFallbackView } from './DistrictFallbackView';

interface DistrictCanvasProps {
  scrollProgress: number;
  selectedBuilding: DistrictBuilding | null;
  hoveredId: string | null;
  onHover: (id: string | null) => void;
  onSelect: (building: DistrictBuilding) => void;
  highlightStage?: 'all' | 'ecosystem' | 'retail' | 'transaction' | 'logistics';
  className?: string;
}

class WebGLErrorBoundary extends Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  render() {
    if (this.state.hasError) return this.props.fallback;
    return this.props.children;
  }
}

function detectWebGL(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') || canvas.getContext('webgl'))
    );
  } catch {
    return false;
  }
}

const MaquettePlaceholder: React.FC = () => (
  <group>
    {DISTRICT_BUILDINGS.map((b) => (
      <mesh key={b.id} position={[b.position[0], 1.1, b.position[2]]}>
        <boxGeometry args={[b.footprint[0] * 0.78, 2.2, b.footprint[1] * 0.78]} />
        <meshStandardMaterial color="#EAE4D6" wireframe />
      </mesh>
    ))}
  </group>
);

export const DistrictCanvas: React.FC<DistrictCanvasProps> = ({
  scrollProgress,
  selectedBuilding,
  hoveredId,
  onHover,
  onSelect,
  highlightStage = 'all',
  className = '',
}) => {
  const [webglSupported] = useState(() => detectWebGL());
  const [reducedMotion, setReducedMotion] = useState(false);
  const [lowTierDevice, setLowTierDevice] = useState(false);
  const [forcePlanView, setForcePlanView] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener('change', handler);

    const cores = navigator.hardwareConcurrency || 4;
    if (cores <= 2) setLowTierDevice(true);
    return () => mq.removeEventListener('change', handler);
  }, []);

  const fallbackNode = (
    <DistrictFallbackView
      selectedBuilding={selectedBuilding}
      hoveredId={hoveredId}
      onHover={onHover}
      onSelect={onSelect}
      highlightStage={highlightStage}
    />
  );

  if (!webglSupported || forcePlanView) {
    return (
      <div className={`relative w-full h-full ${className}`}>
        {fallbackNode}
        {webglSupported && (
          <button
            type="button"
            onClick={() => setForcePlanView(false)}
            className="absolute bottom-3 right-3 px-3 py-1.5 text-xs bg-[#20211F] text-[#F3F0E8] border border-[#20211F]"
          >
            Switch to 3D Maquette
          </button>
        )}
      </div>
    );
  }

  return (
    <div className={`relative w-full h-full ${className}`}>
      <WebGLErrorBoundary fallback={fallbackNode}>
        <Canvas
          shadows={!lowTierDevice}
          dpr={lowTierDevice ? [1, 1.25] : [1, 1.75]}
          camera={{ position: [15.5, 12.0, 17.5], fov: 36, near: 0.2, far: 120 }}
          gl={{ antialias: true, powerPreference: 'high-performance' }}
          onPointerMissed={() => onHover(null)}
        >
          <color attach="background" args={['#F3F0E8']} />
          <fog attach="fog" args={['#F3F0E8', 26, 56]} />

          {/* Warm studio architectural lighting (100% local, zero external HDRI fetch) */}
          <ambientLight intensity={0.88} color="#FFF8EE" />
          <hemisphereLight args={['#FFFDF9', '#D6CFC0', 0.65]} />
          <directionalLight
            position={[18, 24, 14]}
            intensity={1.65}
            color="#FFF5E6"
            castShadow={!lowTierDevice}
            shadow-mapSize-width={lowTierDevice ? 512 : 1024}
            shadow-mapSize-height={lowTierDevice ? 512 : 1024}
            shadow-camera-near={2}
            shadow-camera-far={60}
            shadow-camera-left={-18}
            shadow-camera-right={18}
            shadow-camera-top={18}
            shadow-camera-bottom={-18}
            shadow-bias={-0.0005}
          />
          <directionalLight position={[-14, 10, -12]} intensity={0.55} color="#CBD7E8" />
          <directionalLight position={[0, 12, 18]} intensity={0.35} color="#F7EFE2" />

          <DistrictCameraRig
            scrollProgress={scrollProgress}
            selectedBuilding={selectedBuilding}
            reducedMotion={reducedMotion}
          />

          <DistrictRoadsAndRoutes highlightStage={highlightStage} reducedMotion={reducedMotion} />

          <Suspense fallback={<MaquettePlaceholder />}>
            <group>
              {DISTRICT_BUILDINGS.map((b, idx) => (
                <BuildingModel
                  key={b.id}
                  building={b}
                  isSelected={selectedBuilding?.id === b.id}
                  isHovered={hoveredId === b.id}
                  assemblyProgress={Math.min(1, scrollProgress * 2.5 + 0.85 - idx * 0.02)}
                  reducedMotion={reducedMotion}
                  onHover={onHover}
                  onSelect={onSelect}
                />
              ))}
              <MovingVehicles reducedMotion={reducedMotion} />
              <InstancedProps />
            </group>
          </Suspense>

          {!lowTierDevice && (
            <ContactShadows
              position={[0.6, 0.002, -1.6]}
              opacity={0.28}
              scale={28}
              blur={1.8}
              far={6}
              resolution={256}
              frames={1}
              color="#20211F"
            />
          )}
        </Canvas>
      </WebGLErrorBoundary>

      <button
        type="button"
        onClick={() => setForcePlanView(true)}
        className="absolute bottom-3 right-3 z-10 px-2.5 py-1 text-[11px] font-mono-num uppercase tracking-wider bg-[#FAF8F3]/90 text-[#20211F] border border-[#20211F]/20 hover:bg-[#FAF8F3]"
      >
        Plan View
      </button>
    </div>
  );
};
