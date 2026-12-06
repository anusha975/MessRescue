import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Clock, Flame, MapPin, ShieldAlert, Star } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { DeliveryFeeMeter } from '../../components/ui/PoolComponents';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

export const TonightBackupBatchPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    batches,
    restaurants,
    selectedHostel,
    simulateBatchJoin,
    setActiveBatchId,
    addToCart,
  } = useApp();

  const [filterTrigger, setFilterTrigger] = useState<'all' | 'auto_prediction' | 'hostel_rep'>('all');

  const visibleBatches = batches.filter(
    (b) => filterTrigger === 'all' || b.triggerSource === filterTrigger
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Tonight's Backup Meal Batches"
          subtitle={`Auto-opened for ${selectedHostel.name} due to 78% predicted dinner skip risk.`}
          action={
            <div className="flex items-center gap-2">
              {(['all', 'auto_prediction', 'hostel_rep'] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setFilterTrigger(t)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                    filterTrigger === t
                      ? 'bg-charcoal text-white border-charcoal'
                      : 'bg-white text-charcoal-700 border-warm-border hover:bg-warm-surface'
                  }`}
                >
                  {t === 'all' ? 'All Open Pools' : t === 'auto_prediction' ? 'AI Auto-Opened' : 'Rep Requested'}
                </button>
              ))}
            </div>
          }
        />

        {/* Alert Strip */}
        <div className="bg-brand-orange-soft border border-brand-orange-border rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-brand-orange shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-bold text-charcoal">
                Lauki Chana Dal &amp; Cabbage Matar tonight — {Math.round(selectedHostel.studentCapacity * 0.78)} of{' '}
                {selectedHostel.studentCapacity} hostel students predicted to skip
              </p>
              <p className="text-xs text-charcoal-700">
                Join any pooled batch before cutoff to lock low shared delivery fees. Drop-off at{' '}
                <span className="font-bold">{selectedHostel.dropPoints[0]?.label}</span>.
              </p>
            </div>
          </div>
          <Button size="sm" variant="outline" onClick={() => navigate('/slot-drop')}>
            <MapPin className="w-3.5 h-3.5 text-brand-orange" />
            Change Drop Point
          </Button>
        </div>

        {/* Batch Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {visibleBatches.map((batch) => {
            const restaurant = restaurants.find((r) => r.id === batch.restaurantId) ?? restaurants[0];
            return (
              <Card key={batch.id} className="p-5 sm:p-6 flex flex-col justify-between gap-5">
                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={batch.triggerSource === 'auto_prediction' ? 'orange' : 'charcoal'}>
                          <Flame className="w-3 h-3" />
                          {batch.triggerSource === 'auto_prediction'
                            ? 'AI Predictive Batch'
                            : 'Hostel Rep Approved'}
                        </Badge>
                        <Badge tone="green">{batch.status.toUpperCase()}</Badge>
                      </div>
                      <h3 className="text-xl font-extrabold text-charcoal mt-2">{restaurant.name}</h3>
                      <p className="text-xs text-charcoal-600 mt-0.5">
                        {restaurant.cuisines.join(' · ')} · {restaurant.distanceKm} km away ·{' '}
                        <span className="inline-flex items-center gap-0.5 font-bold text-charcoal">
                          <Star className="w-3 h-3 text-amber-500 fill-amber-500" />
                          {restaurant.rating}
                        </span>
                      </p>
                    </div>
                    <div className="text-right shrink-0">
                      <span className="text-xs font-semibold text-charcoal-600 inline-flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-brand-orange" />
                        Cutoff {batch.cutoffTimeLabel}
                      </span>
                      <p className="text-xs font-bold text-charcoal mt-0.5">
                        ETA {batch.estimatedDeliveryLabel}
                      </p>
                    </div>
                  </div>

                  <DeliveryFeeMeter batch={batch} onSimulateJoin={simulateBatchJoin} />

                  {/* Quick-Add Popular Dishes */}
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-2">
                      Popular in This Pool
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {restaurant.dishes.slice(0, 2).map((dish) => (
                        <div
                          key={dish.id}
                          className="p-2.5 rounded-xl border border-warm-border bg-white flex items-center justify-between gap-2"
                        >
                          <div className="min-w-0">
                            <p className="text-xs font-bold text-charcoal truncate">{dish.name}</p>
                            <p className="text-xs font-semibold text-charcoal-600">{formatINR(dish.price)}</p>
                          </div>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              addToCart(dish, batch.id);
                              navigate('/checkout');
                            }}
                          >
                            + Add
                          </Button>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-warm-border gap-3">
                  <Button
                    variant="outline"
                    className="flex-1"
                    onClick={() => {
                      setActiveBatchId(batch.id);
                      navigate('/pool-meter');
                    }}
                  >
                    Inspect Fee Meter
                  </Button>
                  <Button
                    className="flex-1"
                    onClick={() => {
                      setActiveBatchId(batch.id);
                      navigate(`/restaurants?restaurant=${restaurant.id}`);
                    }}
                  >
                    Select Dishes
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      </AsyncBoundary>
    </div>
  );
};
