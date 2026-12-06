import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Building2, CheckCircle2, Clock, Footprints, MapPin } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatMealSlot } from '../../lib/formatters';
import type { MealSlot } from '../../types';

const SLOTS: { slot: MealSlot; window: string; cutoff: string; status: string }[] = [
  { slot: 'breakfast', window: '8:15 AM – 8:45 AM', cutoff: '7:45 AM', status: 'Tomorrow' },
  { slot: 'lunch', window: '12:45 PM – 1:15 PM', cutoff: '12:05 PM', status: 'Tomorrow' },
  { slot: 'snacks', window: '5:30 PM – 6:00 PM', cutoff: '5:00 PM', status: 'Closed Today' },
  { slot: 'dinner', window: '8:45 PM – 9:15 PM', cutoff: '8:15 PM', status: 'Open Now · Hot Pool' },
];

export const SlotDropPointPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    hostels,
    selectedHostelId,
    setSelectedHostelId,
    selectedHostel,
    selectedDropPointId,
    setSelectedDropPointId,
    selectedSlot,
    setSelectedSlot,
    showToast,
  } = useApp();

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Meal Slot & Hostel Drop-Point Selection"
          subtitle="Pooled batches consolidate to verified hostel drop hubs so one rider delivers effortlessly."
        />

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Hostel & Drop Point */}
          <div className="lg:col-span-7 space-y-5">
            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-2">
                <Building2 className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">1. Choose Your Hostel</h3>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                {hostels.map((h) => {
                  const active = h.id === selectedHostelId;
                  return (
                    <button
                      key={h.id}
                      onClick={() => setSelectedHostelId(h.id)}
                      className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                        active
                          ? 'bg-charcoal text-white border-charcoal shadow-sm'
                          : 'bg-warm-surface text-charcoal border-warm-border hover:bg-white'
                      }`}
                    >
                      <p className="text-xs font-extrabold">{h.code}</p>
                      <p className={`text-xs mt-0.5 ${active ? 'text-stone-300' : 'text-charcoal-600'}`}>
                        {h.name}
                      </p>
                    </button>
                  );
                })}
              </div>
            </Card>

            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-2">
                <MapPin className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">
                  2. Select Drop Point at {selectedHostel.code}
                </h3>
              </div>
              <div className="space-y-2.5">
                {selectedHostel.dropPoints.map((dp) => {
                  const active = dp.id === selectedDropPointId;
                  return (
                    <button
                      key={dp.id}
                      onClick={() => setSelectedDropPointId(dp.id)}
                      className={`w-full p-4 rounded-2xl border text-left flex items-center justify-between gap-3 transition-all cursor-pointer ${
                        active
                          ? 'bg-brand-orange-soft border-brand-orange ring-1 ring-brand-orange'
                          : 'bg-white border-warm-border hover:bg-warm-surface'
                      }`}
                    >
                      <div>
                        <p className="text-sm font-extrabold text-charcoal">{dp.label}</p>
                        <p className="text-xs text-charcoal-600 mt-0.5">{dp.landmark}</p>
                        <p className="text-[11px] font-semibold text-savings mt-1 inline-flex items-center gap-1">
                          <Footprints className="w-3 h-3" /> {dp.walkingMins} min walk from hostel rooms
                        </p>
                      </div>
                      {active && <CheckCircle2 className="w-5 h-5 text-brand-orange shrink-0" />}
                    </button>
                  );
                })}
              </div>
            </Card>
          </div>

          {/* Meal Slot Selection */}
          <div className="lg:col-span-5 space-y-5">
            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">3. Select Delivery Slot</h3>
              </div>
              <div className="space-y-2.5">
                {SLOTS.map((s) => {
                  const active = s.slot === selectedSlot;
                  return (
                    <button
                      key={s.slot}
                      onClick={() => setSelectedSlot(s.slot)}
                      className={`w-full p-3.5 rounded-xl border text-left transition-all cursor-pointer flex items-center justify-between gap-2 ${
                        active
                          ? 'bg-charcoal text-white border-charcoal'
                          : 'bg-white border-warm-border hover:bg-warm-surface'
                      }`}
                    >
                      <div>
                        <p className="text-sm font-bold">{formatMealSlot(s.slot)}</p>
                        <p className={`text-xs ${active ? 'text-stone-300' : 'text-charcoal-600'}`}>
                          Delivery {s.window} · Cutoff {s.cutoff}
                        </p>
                      </div>
                      <Badge tone={s.slot === 'dinner' ? 'green' : 'neutral'}>{s.status}</Badge>
                    </button>
                  );
                })}
              </div>

              <div className="pt-2 flex flex-col gap-2">
                <Button
                  className="w-full"
                  onClick={() => {
                    showToast('Drop point & meal slot saved');
                    navigate('/checkout');
                  }}
                >
                  Save &amp; Continue to Checkout
                  <ArrowRight className="w-4 h-4" />
                </Button>
                <Button variant="outline" className="w-full" onClick={() => navigate('/restaurants')}>
                  Browse Restaurants for This Slot
                </Button>
              </div>
            </Card>
          </div>
        </div>
      </AsyncBoundary>
    </div>
  );
};
