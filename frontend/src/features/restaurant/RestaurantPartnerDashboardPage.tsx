import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckCircle2, ChefHat, Clock, Package, TrendingUp } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader, StatCard, VegIndicator } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';
import type { BatchStatus } from '../../types';

const NEXT_STATUS: Partial<Record<BatchStatus, { next: BatchStatus; label: string }>> = {
  open: { next: 'locked', label: 'Lock Batch Now' },
  locked: { next: 'confirmed', label: 'Confirm Bulk Prep' },
  confirmed: { next: 'preparing', label: 'Start Thermal Packing' },
  preparing: { next: 'out_for_delivery', label: 'Hand Off to Swiggy Rider' },
  out_for_delivery: { next: 'delivered', label: 'Mark Delivered' },
};

const HOURLY_PREP_LOAD = [
  { slot: '6:30 PM', individual: 19, pooled: 8 },
  { slot: '7:30 PM', individual: 12, pooled: 28 },
  { slot: '8:15 PM', individual: 7, pooled: 42 },
  { slot: '9:00 PM', individual: 5, pooled: 18 },
];

export const RestaurantPartnerDashboardPage: React.FC = () => {
  const {
    uiStateMode,
    setUiStateMode,
    restaurants,
    batches,
    hostels,
    advanceBatchStatus,
    showToast,
  } = useApp();

  const [partnerRestId, setPartnerRestId] = useState(restaurants[0].id);
  const [disabledDishIds, setDisabledDishIds] = useState<string[]>([]);

  const restaurant = restaurants.find((r) => r.id === partnerRestId) ?? restaurants[0];
  const partnerBatches = batches.filter((b) => b.restaurantId === restaurant.id);
  const totalPooledOrders = partnerBatches.reduce((s, b) => s + b.currentOrderCount, 0);

  const toggleDish = (dishId: string, name: string) => {
    setDisabledDishIds((prev) =>
      prev.includes(dishId) ? prev.filter((id) => id !== dishId) : [...prev, dishId]
    );
    showToast(`Updated kitchen availability for ${name}`);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Restaurant Partner Kitchen Console"
          subtitle="Predictable bulk batches with synchronized prep windows and fewer chaotic solo tickets."
          action={
            <select
              value={partnerRestId}
              onChange={(e) => setPartnerRestId(e.target.value)}
              className="px-3.5 py-2 rounded-xl bg-white border border-warm-border text-sm font-bold text-charcoal"
            >
              {restaurants.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          }
        />

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <StatCard
            label="Tonight Pooled Orders"
            value={`${totalPooledOrders}`}
            sublabel="Consolidated into 1 dispatch crate"
            icon={<Package className="w-5 h-5" />}
            accent="orange"
          />
          <StatCard
            label="Predicted Batch Revenue"
            value={formatINR(totalPooledOrders * 195)}
            sublabel="Zero packaging confusion via batch labels"
            icon={<TrendingUp className="w-5 h-5" />}
            accent="green"
          />
          <StatCard
            label="Avg Kitchen Prep Lead"
            value={`${restaurant.avgPrepMins} mins`}
            sublabel="Synchronized with 8:15 PM cutoff"
            icon={<ChefHat className="w-5 h-5" />}
            accent="charcoal"
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Batch Fulfillment Queue */}
          <div className="lg:col-span-7 space-y-4">
            <Card className="p-5 sm:p-6 space-y-4">
              <h3 className="text-lg font-extrabold text-charcoal">
                Incoming Pooled Batches ({partnerBatches.length})
              </h3>

              {partnerBatches.map((batch) => {
                const hostel = hostels.find((h) => h.id === batch.hostelId) ?? hostels[0];
                const transition = NEXT_STATUS[batch.status];
                return (
                  <div
                    key={batch.id}
                    className="p-4 rounded-2xl border border-warm-border bg-warm-surface/70 space-y-3"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <Badge tone={batch.status === 'delivered' ? 'green' : 'orange'}>
                            {batch.status.replace(/_/g, ' ').toUpperCase()}
                          </Badge>
                          <span className="text-xs font-bold text-charcoal">{hostel.name}</span>
                        </div>
                        <p className="text-sm font-extrabold text-charcoal mt-1.5">
                          {batch.currentOrderCount} Pooled Meals · {batch.mealSlot.toUpperCase()}
                        </p>
                        <p className="text-xs text-charcoal-600 inline-flex items-center gap-1 mt-0.5">
                          <Clock className="w-3.5 h-3.5" /> Cutoff {batch.cutoffTimeLabel} · Target Drop{' '}
                          {batch.estimatedDeliveryLabel}
                        </p>
                      </div>

                      {transition ? (
                        <Button
                          size="sm"
                          onClick={() => advanceBatchStatus(batch.id, transition.next)}
                        >
                          {transition.label}
                        </Button>
                      ) : (
                        <Badge tone="green">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Completed
                        </Badge>
                      )}
                    </div>

                    {/* Dish Prep Tally */}
                    <div className="bg-white rounded-xl p-3 border border-warm-border">
                      <p className="text-[11px] font-bold uppercase text-charcoal-600 mb-1.5">
                        Bulk Kitchen Prep Tally
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {batch.popularDishes.map((d, i) => (
                          <span
                            key={d}
                            className="text-xs font-semibold px-2.5 py-1 rounded-lg bg-warm-surface border border-warm-border text-charcoal"
                          >
                            {i === 0
                              ? `${Math.ceil(batch.currentOrderCount * 0.6)}x`
                              : `${Math.floor(batch.currentOrderCount * 0.4)}x`}{' '}
                            {d}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                );
              })}
            </Card>

            <Card className="p-5 sm:p-6">
              <h4 className="text-sm font-bold text-charcoal mb-1">
                Evening Kitchen Load: Pooled Batches vs. Solo Tickets
              </h4>
              <p className="text-xs text-charcoal-600 mb-4">
                Predictable batch cutoffs smooth out 7:30–8:30 PM kitchen surges.
              </p>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={HOURLY_PREP_LOAD}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                    <XAxis dataKey="slot" tick={{ fontSize: 12, fill: '#57534E' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#57534E' }} />
                    <Tooltip />
                    <Bar dataKey="individual" name="Solo Tickets" fill="#A8A29E" radius={[5, 5, 0, 0]} />
                    <Bar dataKey="pooled" name="Pooled Batch Meals" fill="#E85D04" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Menu Capacity & Availability */}
          <div className="lg:col-span-5">
            <Card className="p-5 space-y-4">
              <h3 className="text-base font-bold text-charcoal">
                Batch Catalog Availability
              </h3>
              <p className="text-xs text-charcoal-600">
                Toggle items in real time before batch lockouts.
              </p>
              <div className="space-y-2.5">
                {restaurant.dishes.map((dish) => {
                  const isOff = disabledDishIds.includes(dish.id);
                  return (
                    <div
                      key={dish.id}
                      className="p-3 rounded-xl border border-warm-border bg-white flex items-center justify-between gap-3"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <VegIndicator isVeg={dish.isVeg} />
                        <div className="min-w-0">
                          <p
                            className={`text-sm font-bold truncate ${
                              isOff ? 'line-through text-charcoal-400' : 'text-charcoal'
                            }`}
                          >
                            {dish.name}
                          </p>
                          <p className="text-xs text-charcoal-600">
                            {formatINR(dish.price)} · {dish.prepMins}m prep
                          </p>
                        </div>
                      </div>
                      <button
                        onClick={() => toggleDish(dish.id, dish.name)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer border ${
                          isOff
                            ? 'bg-red-50 text-red-700 border-red-200'
                            : 'bg-savings-light text-savings border-savings-border'
                        }`}
                      >
                        {isOff ? 'Sold Out' : 'In Stock'}
                      </button>
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>
        </div>
      </AsyncBoundary>
    </div>
  );
};
