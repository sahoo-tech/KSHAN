import React from 'react';
import { DISTRICT_BUILDINGS, type DistrictBuilding } from './districtLayout';

interface DistrictFallbackViewProps {
  selectedBuilding: DistrictBuilding | null;
  hoveredId: string | null;
  onHover: (id: string | null) => void;
  onSelect: (building: DistrictBuilding) => void;
  highlightStage?: 'all' | 'ecosystem' | 'retail' | 'transaction' | 'logistics';
}

export const DistrictFallbackView: React.FC<DistrictFallbackViewProps> = ({
  selectedBuilding,
  hoveredId,
  onHover,
  onSelect,
  highlightStage = 'all',
}) => {
  const toSvgX = (x: number) => 400 + x * 28;
  const toSvgY = (z: number) => 275 + z * 22;

  return (
    <div className="relative w-full h-full bg-[#F3F0E8] maquette-grid flex items-center justify-center overflow-hidden select-none">
      <svg
        viewBox="0 0 840 520"
        className="w-full h-full max-w-[960px] max-h-full p-4"
        role="img"
        aria-label="Architectural plan of the KSHAN commercial district"
      >
        {/* Stepped plinth outline */}
        <rect x="70" y="34" width="700" height="450" fill="#EAE4D6" stroke="#20211F" strokeWidth="1.5" />
        <rect x="84" y="48" width="672" height="422" fill="none" stroke="#B9B5AB" strokeDasharray="4 4" />

        {/* Roadway network */}
        <rect x="95" y="258" width="650" height="42" fill="#30312E" />
        <rect x="95" y="388" width="650" height="32" fill="#30312E" />
        <rect x="115" y="132" width="580" height="36" fill="#30312E" />
        <rect x="262" y="132" width="32" height="288" fill="#30312E" />
        <rect x="572" y="132" width="34" height="288" fill="#30312E" />

        {/* Supply & delivery route curves */}
        {(highlightStage === 'all' || highlightStage === 'ecosystem' || highlightStage === 'logistics') && (
          <>
            <path
              d="M 590 92 L 590 150 L 344 150 L 278 278 L 220 340"
              fill="none"
              stroke="#526B91"
              strokeWidth="3"
              strokeDasharray="6 4"
            />
            <path
              d="M 640 280 L 278 280 L 278 404 L 590 404 L 640 310"
              fill="none"
              stroke="#C56C45"
              strokeWidth="3"
            />
          </>
        )}

        {(highlightStage === 'all' || highlightStage === 'retail' || highlightStage === 'transaction') && (
          <path
            d="M 360 342 Q 290 365 220 342"
            fill="none"
            stroke="#89947D"
            strokeWidth="3"
          />
        )}

        {/* Interactive architectural building footprints */}
        {DISTRICT_BUILDINGS.map((b) => {
          const cx = toSvgX(b.position[0]);
          const cy = toSvgY(b.position[2]);
          const w = b.footprint[0] * 24;
          const h = b.footprint[1] * 19;
          const active = selectedBuilding?.id === b.id || hoveredId === b.id;

          return (
            <g
              key={b.id}
              transform={`translate(${cx - w / 2}, ${cy - h / 2})`}
              className="cursor-pointer"
              onMouseEnter={() => onHover(b.id)}
              onMouseLeave={() => onHover(null)}
              onClick={() => onSelect(b)}
            >
              {/* Architectural elevation shadow */}
              <rect x="6" y="6" width={w} height={h} fill="rgba(32, 33, 31, 0.16)" />
              <rect
                x="0"
                y="0"
                width={w}
                height={h}
                fill={active ? '#FAF8F3' : '#F3F0E8'}
                stroke={active ? b.accentColor : '#20211F'}
                strokeWidth={active ? 2.5 : 1.2}
              />
              <rect x="0" y="0" width={w} height="7" fill={b.accentColor} />
              <text
                x={w / 2}
                y={h / 2 + 2}
                textAnchor="middle"
                fill="#20211F"
                fontSize="10"
                fontWeight="600"
                fontFamily="Plus Jakarta Sans, sans-serif"
              >
                {b.name}
              </text>
              <text
                x={w / 2}
                y={h / 2 + 15}
                textAnchor="middle"
                fill="#526B91"
                fontSize="8"
                fontFamily="JetBrains Mono, monospace"
              >
                {b.functionLabel.toUpperCase()}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
