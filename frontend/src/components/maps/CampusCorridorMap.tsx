import React, { useState } from 'react';
import { Bike, Building2, Store } from 'lucide-react';
import { DEMO_GEO_CORRIDORS, DEMO_HOSTELS, DEMO_RESTAURANTS } from '../../lib/demoData';
import { formatINR } from '../../lib/formatters';
import { Badge, Card } from '../ui/Primitives';

export const CampusCorridorMap: React.FC = () => {
  const [selectedCorridorId, setSelectedCorridorId] = useState<string>(DEMO_GEO_CORRIDORS[0].id);
  const activeCorridor =
    DEMO_GEO_CORRIDORS.find((c) => c.id === selectedCorridorId) ?? DEMO_GEO_CORRIDORS[0];

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-base font-bold text-charcoal">
            Live Campus Pooling Corridors (Demo Map)
          </h3>
          <p className="text-xs text-charcoal-600">
            Click any corridor to inspect rider consolidation and per-order fee savings.
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs font-semibold">
          <span className="inline-flex items-center gap-1.5 text-charcoal">
            <span className="w-2.5 h-2.5 rounded-full bg-charcoal" /> Hostel Drop Zone
          </span>
          <span className="inline-flex items-center gap-1.5 text-brand-orange">
            <span className="w-2.5 h-2.5 rounded-full bg-brand-orange" /> Partner Kitchen
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-stretch">
        <div className="lg:col-span-2 relative rounded-2xl border border-warm-border bg-[#F7F3EC] overflow-hidden min-h-[260px]">
          <svg viewBox="0 0 100 100" className="w-full h-full min-h-[260px]" preserveAspectRatio="xMidYMid meet">
            {/* Subtle campus grid */}
            <defs>
              <pattern id="campus-grid" width="10" height="10" patternUnits="userSpaceOnUse">
                <path d="M 10 0 L 0 0 0 10" fill="none" stroke="#E5DFD3" strokeWidth="0.35" />
              </pattern>
            </defs>
            <rect width="100" height="100" fill="url(#campus-grid)" />

            {/* Campus boundary ring */}
            <ellipse
              cx="50"
              cy="34"
              rx="38"
              ry="24"
              fill="#EFEAE0"
              fillOpacity="0.65"
              stroke="#D6CFC2"
              strokeDasharray="1.5 1.5"
              strokeWidth="0.5"
            />
            <text x="50" y="14" textAnchor="middle" fontSize="3.2" fontWeight="700" fill="#78716C">
              IIT CREST HOSTEL ZONE
            </text>

            {/* Corridors */}
            {DEMO_GEO_CORRIDORS.map((corr) => {
              const isSelected = corr.id === selectedCorridorId;
              const midX = (corr.from.x + corr.to.x) / 2;
              const midY = (corr.from.y + corr.to.y) / 2 - 4;
              return (
                <g
                  key={corr.id}
                  onClick={() => setSelectedCorridorId(corr.id)}
                  className="cursor-pointer"
                >
                  <path
                    d={`M ${corr.from.x} ${corr.from.y} Q ${midX} ${midY} ${corr.to.x} ${corr.to.y}`}
                    fill="none"
                    stroke={isSelected ? '#E85D04' : '#A8A29E'}
                    strokeWidth={isSelected ? '1.3' : '0.7'}
                    strokeDasharray={isSelected ? 'none' : '1.5 1.5'}
                  />
                  <circle
                    cx={midX}
                    cy={midY + 1.5}
                    r={isSelected ? 3.2 : 2.3}
                    fill={isSelected ? '#15803D' : '#44403C'}
                  />
                  <text
                    x={midX}
                    y={midY + 2.5}
                    textAnchor="middle"
                    fontSize="2.3"
                    fontWeight="700"
                    fill="#FFFFFF"
                  >
                    {corr.activeOrders}
                  </text>
                </g>
              );
            })}

            {/* Hostel Nodes */}
            {DEMO_HOSTELS.map((h) => (
              <g key={h.id}>
                <circle cx={h.coordinates.x} cy={h.coordinates.y} r="3.4" fill="#1C1917" />
                <text
                  x={h.coordinates.x}
                  y={h.coordinates.y - 5}
                  textAnchor="middle"
                  fontSize="2.7"
                  fontWeight="700"
                  fill="#1C1917"
                >
                  {h.code}
                </text>
              </g>
            ))}

            {/* Restaurant Nodes */}
            {DEMO_RESTAURANTS.map((r) => (
              <g key={r.id}>
                <rect
                  x={r.coordinates.x - 2.6}
                  y={r.coordinates.y - 2.6}
                  width="5.2"
                  height="5.2"
                  rx="1.2"
                  fill="#E85D04"
                />
                <text
                  x={r.coordinates.x}
                  y={r.coordinates.y + 6.5}
                  textAnchor="middle"
                  fontSize="2.5"
                  fontWeight="600"
                  fill="#44403C"
                >
                  {r.name.split(' ')[0]}
                </text>
              </g>
            ))}
          </svg>
        </div>

        {/* Selected Corridor Detail Card */}
        <div className="bg-warm-surface rounded-2xl border border-warm-border p-4 flex flex-col justify-between gap-3">
          <div className="space-y-3">
            <Badge tone="green">Active Pooled Corridor</Badge>
            <div className="space-y-2">
              <div className="flex items-start gap-2">
                <Store className="w-4 h-4 text-brand-orange mt-0.5 shrink-0" />
                <div>
                  <p className="text-[11px] uppercase font-semibold text-charcoal-600">Partner Kitchen</p>
                  <p className="text-sm font-bold text-charcoal">{activeCorridor.fromName}</p>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <Building2 className="w-4 h-4 text-charcoal mt-0.5 shrink-0" />
                <div>
                  <p className="text-[11px] uppercase font-semibold text-charcoal-600">Hostel Drop Hub</p>
                  <p className="text-sm font-bold text-charcoal">{activeCorridor.toName}</p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 pt-2">
              <div className="bg-white rounded-xl p-2.5 border border-warm-border">
                <p className="text-[11px] text-charcoal-600">Pooled Orders</p>
                <p className="text-lg font-extrabold text-charcoal">{activeCorridor.activeOrders}</p>
              </div>
              <div className="bg-white rounded-xl p-2.5 border border-warm-border">
                <p className="text-[11px] text-charcoal-600">Delivery Fee</p>
                <p className="text-lg font-extrabold text-savings">
                  {formatINR(activeCorridor.avgFeeDroppedTo)}
                </p>
              </div>
            </div>
          </div>

          <div className="bg-savings-light border border-savings-border rounded-xl p-3 flex items-center gap-2.5">
            <Bike className="w-5 h-5 text-savings shrink-0" />
            <p className="text-xs font-semibold text-savings leading-snug">
              1 rider delivering {activeCorridor.activeOrders} orders —{' '}
              <span className="font-extrabold">{activeCorridor.ridersSaved} solo trips avoided</span>
            </p>
          </div>
        </div>
      </div>
    </Card>
  );
};
