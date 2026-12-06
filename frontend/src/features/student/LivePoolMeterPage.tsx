import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Bike,
  CheckCircle2,
  Clock,
  Lock,
  MapPin,
  Minus,
  Plus,
  Radio,
  RotateCcw,
  Store,
  TrendingDown,
  Users,
  XCircle,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { DynamicFeeBreakdownCard } from '../../components/fees/DynamicFeeBreakdownCard';
import { DeliveryFeeMeter } from '../../components/ui/PoolComponents';
import { Badge, Button, Card, SectionHeader, VegIndicator } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR, getFeeForCount } from '../../lib/formatters';
import { STANDARD_FEE_TIERS } from '../../lib/demoData';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';
const WS_BASE = API_BASE.replace(/^http/, 'ws').replace(/\/api\/v1\/?$/, '/api/batches');

interface LiveParticipantOrder {
  id: string;
  studentName: string;
  room: string;
  dishName: string;
  quantity: number;
  unitPrice: number;
  isMine?: boolean;
  fulfillmentMode: 'pooled_batch' | 'regular_delivery_fallback' | 'cancelled';
}

export const LivePoolMeterPage: React.FC = () => {
  const {
    uiStateMode,
    setUiStateMode,
    batches,
    activeBatchId,
    setActiveBatchId,
    restaurants,
    selectedHostel,
    openBackupBatchForMeal,
    showToast,
  } = useApp();
  const { user, accessToken } = useAuth();

  const selectedBatch = batches.find((b) => b.id === activeBatchId) ?? batches[0];
  const restaurant =
    restaurants.find((r) => r.id === selectedBatch.restaurantId) ?? restaurants[0];

  // Local reactive pool state synchronized with selectedBatch + real-time updates
  const [poolStatus, setPoolStatus] = useState<'Filling' | 'Confirmed' | 'Failed' | 'Cancelled'>('Filling');
  const [secondsLeft, setSecondsLeft] = useState<number>(selectedBatch.minutesToCutoff * 60);
  const [wsConnected, setWsConnected] = useState(false);
  const [riderTripId, setRiderTripId] = useState<string | null>(null);
  const [failureReason, setFailureReason] = useState<string | null>(null);

  const [participants, setParticipants] = useState<LiveParticipantOrder[]>(() => [
    { id: 'p-1', studentName: 'Rohan M.', room: 'B-214', dishName: restaurant.dishes[0].name, quantity: 1, unitPrice: restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
    { id: 'p-2', studentName: 'Ananya S.', room: 'A-108', dishName: restaurant.dishes[1]?.name ?? restaurant.dishes[0].name, quantity: 1, unitPrice: restaurant.dishes[1]?.price ?? restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
    { id: 'p-3', studentName: 'Vikram K.', room: 'B-305', dishName: restaurant.dishes[0].name, quantity: 2, unitPrice: restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
  ]);

  // Selected dish & qty for Join / Update Order
  const [chosenDishId, setChosenDishId] = useState(restaurant.dishes[0].id);
  const [chosenQty, setChosenQty] = useState(1);

  // Sync when switching batch tabs
  useEffect(() => {
    setPoolStatus('Filling');
    setSecondsLeft(selectedBatch.minutesToCutoff * 60);
    setRiderTripId(null);
    setFailureReason(null);
    setChosenDishId(restaurant.dishes[0].id);
    setChosenQty(1);
    setParticipants([
      { id: 'p-1', studentName: 'Rohan M.', room: 'B-214', dishName: restaurant.dishes[0].name, quantity: 1, unitPrice: restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
      { id: 'p-2', studentName: 'Ananya S.', room: 'A-108', dishName: restaurant.dishes[1]?.name ?? restaurant.dishes[0].name, quantity: 1, unitPrice: restaurant.dishes[1]?.price ?? restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
      { id: 'p-3', studentName: 'Vikram K.', room: 'B-305', dishName: restaurant.dishes[0].name, quantity: 2, unitPrice: restaurant.dishes[0].price, fulfillmentMode: 'pooled_batch' },
    ]);
  }, [selectedBatch.id]);

  // Real ticking countdown timer
  useEffect(() => {
    if (poolStatus !== 'Filling') return;
    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [poolStatus]);

  // Optional WebSocket subscription when live backend is running
  useEffect(() => {
    if (!accessToken || selectedBatch.id.startsWith('batch-')) {
      setWsConnected(false);
      return;
    }
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(`${WS_BASE}/${selectedBatch.id}/ws?token=${encodeURIComponent(accessToken)}`);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
    } catch {
      setWsConnected(false);
    }
    return () => {
      ws?.close();
    };
  }, [selectedBatch.id, accessToken]);

  const activeParticipants = participants.filter((p) => p.fulfillmentMode !== 'cancelled');
  const myOrder = activeParticipants.find((p) => p.isMine);

  // Combine base pool count + interactive session joins/cancels cleanly
  const deltaFromBase = activeParticipants.length - 3;
  const effectiveOrderCount = Math.max(0, selectedBatch.currentOrderCount + deltaFromBase);
  const effectiveFee =
    poolStatus === 'Failed'
      ? selectedBatch.baseSoloFee
      : getFeeForCount(Math.max(1, effectiveOrderCount), STANDARD_FEE_TIERS);

  const liveBatchSnapshot = {
    ...selectedBatch,
    currentOrderCount: effectiveOrderCount,
    currentFeePerOrder: effectiveFee,
    minutesToCutoff: Math.ceil(secondsLeft / 60),
  };

  const minsStr = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
  const secsStr = String(secondsLeft % 60).padStart(2, '0');

  const handleJoinBatch = () => {
    if (poolStatus !== 'Filling' || secondsLeft === 0) {
      showToast('Batch is no longer open for joining.');
      return;
    }
    if (myOrder) {
      showToast('You already have an active order in this batch — use Update Order.');
      return;
    }
    if (effectiveOrderCount >= selectedBatch.maxOrdersCapacity) {
      showToast('Batch has reached maximum capacity.');
      return;
    }
    const dish = restaurant.dishes.find((d) => d.id === chosenDishId) ?? restaurant.dishes[0];
    setParticipants((prev) => [
      {
        id: `mine-${Date.now()}`,
        studentName: `${user?.fullName ?? 'You'} (You)`,
        room: user?.roomNumber ?? 'B-214',
        dishName: dish.name,
        quantity: chosenQty,
        unitPrice: dish.price,
        isMine: true,
        fulfillmentMode: 'pooled_batch',
      },
      ...prev,
    ]);
    showToast(`Joined ${restaurant.name} pool! Delivery fee recalculated live.`);
  };

  const handleUpdateMyOrder = () => {
    if (!myOrder || poolStatus !== 'Filling') return;
    const dish = restaurant.dishes.find((d) => d.id === chosenDishId) ?? restaurant.dishes[0];
    setParticipants((prev) =>
      prev.map((p) =>
        p.isMine && p.fulfillmentMode !== 'cancelled'
          ? { ...p, dishName: dish.name, quantity: chosenQty, unitPrice: dish.price }
          : p
      )
    );
    showToast(`Updated your order to ${chosenQty}x ${dish.name} (pool count unchanged).`);
  };

  const handleCancelMyOrder = () => {
    if (!myOrder || poolStatus !== 'Filling') return;
    setParticipants((prev) =>
      prev.map((p) => (p.isMine ? { ...p, fulfillmentMode: 'cancelled' } : p))
    );
    showToast('Cancelled your order before cutoff — removed from pool calculation.');
  };

  const handleSimulateExternalJoin = () => {
    if (poolStatus !== 'Filling' || effectiveOrderCount >= selectedBatch.maxOrdersCapacity) return;
    const dish = restaurant.dishes[participants.length % restaurant.dishes.length];
    setParticipants((prev) => [
      {
        id: `ext-${Date.now()}`,
        studentName: `Hostel Mate #${prev.length + 1}`,
        room: `A-${100 + prev.length}`,
        dishName: dish.name,
        quantity: 1,
        unitPrice: dish.price,
        fulfillmentMode: 'pooled_batch',
      },
      ...prev,
    ]);
  };

  const handleCloseAtCutoff = (forceFailTest = false) => {
    const countForCheck = forceFailTest ? 2 : effectiveOrderCount;
    if (countForCheck >= selectedBatch.minOrdersRequired) {
      setPoolStatus('Confirmed');
      setRiderTripId(`TRIP-${restaurant.id.slice(-4).toUpperCase()}-${selectedBatch.id.slice(-4).toUpperCase()}`);
      setFailureReason(null);
      showToast('Minimum threshold met — Batch Confirmed for single-restaurant rider trip!');
    } else {
      setPoolStatus('Failed');
      setRiderTripId(null);
      setFailureReason(
        `Only ${countForCheck}/${selectedBatch.minOrdersRequired} minimum orders reached before cutoff. Active orders converted to Regular Delivery Fallback (${formatINR(selectedBatch.baseSoloFee)}).`
      );
      setParticipants((prev) =>
        prev.map((p) =>
          p.fulfillmentMode === 'pooled_batch'
            ? { ...p, fulfillmentMode: 'regular_delivery_fallback' }
            : p
        )
      );
      showToast('Batch failed minimum threshold — switched to regular delivery fallback.');
    }
  };

  const feeCurveData = [
    { students: '1', fee: 40, solo: selectedBatch.baseSoloFee },
    { students: '5', fee: 25, solo: selectedBatch.baseSoloFee },
    { students: '10', fee: 12, solo: selectedBatch.baseSoloFee },
    { students: '15', fee: 12, solo: selectedBatch.baseSoloFee },
    { students: '20+', fee: 5, solo: selectedBatch.baseSoloFee },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Live Pooled Ordering Engine & Fee Meter"
          subtitle="1 Restaurant · 1 Hostel · 1 Slot · 1 Drop Point — live participant counter, countdown, cancel & fallback handling."
          action={
            <div className="flex items-center gap-2">
              <Badge tone={wsConnected ? 'green' : 'orange'}>
                <Radio className="w-3 h-3" />
                {wsConnected ? 'WebSocket Connected' : 'Realtime Sync Ready'}
              </Badge>
              {(user?.role === 'hostel_rep' || user?.role === 'ops_admin') && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => openBackupBatchForMeal(restaurants[2].id, 'dinner')}
                >
                  <Plus className="w-3.5 h-3.5" /> Create Batch
                </Button>
              )}
            </div>
          }
        />

        {/* Batch Selector Tabs */}
        <div className="flex flex-wrap gap-2">
          {batches.map((b) => {
            const r = restaurants.find((rest) => rest.id === b.restaurantId);
            const active = b.id === selectedBatch.id;
            return (
              <button
                key={b.id}
                onClick={() => setActiveBatchId(b.id)}
                className={`px-3.5 py-2 rounded-xl text-xs font-bold border transition-all cursor-pointer flex items-center gap-2 ${
                  active
                    ? 'bg-charcoal text-white border-charcoal shadow-sm'
                    : 'bg-white text-charcoal border-warm-border hover:bg-warm-surface'
                }`}
              >
                <Store className="w-3.5 h-3.5 text-brand-orange" />
                <span>{r?.name}</span>
                <span className="px-2 py-0.5 rounded-full bg-savings-light text-savings text-[11px]">
                  {b.id === selectedBatch.id ? effectiveOrderCount : b.currentOrderCount} orders
                </span>
              </button>
            );
          })}
        </div>

        {/* Single-Restaurant Batch Identity Strip */}
        <Card className="p-4 sm:p-5 bg-charcoal text-white border-none">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 items-center">
            <div>
              <p className="text-[10px] uppercase text-stone-400 font-bold">Restaurant (Isolated)</p>
              <p className="text-sm font-extrabold text-white">{restaurant.name}</p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-stone-400 font-bold">Hostel &amp; Drop Point</p>
              <p className="text-xs font-bold text-stone-200 flex items-center gap-1">
                <MapPin className="w-3.5 h-3.5 text-brand-orange shrink-0" />
                {selectedHostel.code} · {selectedHostel.dropPoints[0]?.label}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-stone-400 font-bold">Delivery Slot</p>
              <p className="text-sm font-bold text-white">{selectedBatch.cutoffTimeLabel} Cutoff</p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-stone-400 font-bold">Pool Progress</p>
              <p className="text-sm font-extrabold text-emerald-400">
                {effectiveOrderCount} / 20 target (Min {selectedBatch.minOrdersRequired})
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-stone-400 font-bold">Cutoff Countdown</p>
              <p className="text-lg font-mono font-extrabold text-brand-orange">
                {poolStatus === 'Filling' ? `${minsStr}:${secsStr}` : '00:00'}
              </p>
            </div>
            <div className="text-left lg:text-right">
              <p className="text-[10px] uppercase text-stone-400 font-bold mb-1">Status</p>
              <Badge
                tone={
                  poolStatus === 'Confirmed'
                    ? 'green'
                    : poolStatus === 'Failed' || poolStatus === 'Cancelled'
                      ? 'red'
                      : 'orange'
                }
              >
                {poolStatus}
              </Badge>
            </div>
          </div>
        </Card>

        {/* Status Outcome Banners */}
        {poolStatus === 'Confirmed' && riderTripId && (
          <Card className="p-4 border-savings-border bg-savings-light/60 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-savings">
              <CheckCircle2 className="w-5 h-5 shrink-0" />
              <div>
                <p className="text-sm font-extrabold">
                  Batch Confirmed! Assigned Single-Restaurant Rider Trip: {riderTripId}
                </p>
                <p className="text-xs font-medium">
                  Final pooled fee locked at {formatINR(effectiveFee)} per student. Zero cross-restaurant mixing.
                </p>
              </div>
            </div>
            <Button size="sm" variant="outline" onClick={() => setPoolStatus('Filling')}>
              <RotateCcw className="w-3.5 h-3.5" /> Reset Demo Batch
            </Button>
          </Card>
        )}

        {poolStatus === 'Failed' && failureReason && (
          <Card className="p-4 border-red-200 bg-red-50 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-red-700">
              <AlertTriangle className="w-5 h-5 shrink-0" />
              <div>
                <p className="text-sm font-extrabold">
                  Batch Failed Threshold — Regular Delivery Fallback Active
                </p>
                <p className="text-xs font-medium">{failureReason}</p>
              </div>
            </div>
            <Button size="sm" variant="outline" onClick={() => setPoolStatus('Filling')}>
              <RotateCcw className="w-3.5 h-3.5" /> Reset Demo Batch
            </Button>
          </Card>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Live Meter + Join/Update/Cancel + Chart */}
          <div className="lg:col-span-7 space-y-5">
            <Card className="p-5 sm:p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-lg font-extrabold text-charcoal">
                    {restaurant.name} · Live Pool Meter
                  </h3>
                  <p className="text-xs text-charcoal-600">
                    Max capacity {selectedBatch.maxOrdersCapacity} · Minimum threshold{' '}
                    {selectedBatch.minOrdersRequired} orders
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={poolStatus !== 'Filling'}
                    onClick={handleSimulateExternalJoin}
                  >
                    <Plus className="w-3.5 h-3.5" /> +1 Student
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={poolStatus !== 'Filling'}
                    onClick={() => handleCloseAtCutoff(false)}
                  >
                    <Lock className="w-3.5 h-3.5" /> Close Batch
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={poolStatus !== 'Filling'}
                    onClick={() => handleCloseAtCutoff(true)}
                  >
                    Test Fallback
                  </Button>
                </div>
              </div>

              <DeliveryFeeMeter batch={liveBatchSnapshot} showTierSteps />
            </Card>

            {/* Join / Update / Cancel Interactive Card */}
            <Card className="p-5 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h4 className="text-base font-bold text-charcoal">
                  {myOrder ? 'Manage Your Order in This Batch' : `Join ${restaurant.name} Pool`}
                </h4>
                <Badge tone="neutral">Single Restaurant Only</Badge>
              </div>

              <div className="space-y-2">
                {restaurant.dishes.map((dish) => {
                  const selected = dish.id === chosenDishId;
                  return (
                    <button
                      key={dish.id}
                      type="button"
                      disabled={poolStatus !== 'Filling'}
                      onClick={() => setChosenDishId(dish.id)}
                      className={`w-full p-3 rounded-xl border text-left flex items-center justify-between gap-3 transition-all cursor-pointer ${
                        selected
                          ? 'bg-brand-orange-soft border-brand-orange ring-1 ring-brand-orange'
                          : 'bg-white border-warm-border hover:bg-warm-surface'
                      }`}
                    >
                      <div className="flex items-center gap-2.5">
                        <VegIndicator isVeg={dish.isVeg} />
                        <div>
                          <p className="text-sm font-bold text-charcoal">{dish.name}</p>
                          <p className="text-xs text-charcoal-600">{formatINR(dish.price)}</p>
                        </div>
                      </div>
                      {selected && <Badge tone="orange">Selected</Badge>}
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <div className="inline-flex items-center gap-2 bg-warm-surface border border-warm-border rounded-xl px-2.5 py-1.5">
                  <span className="text-xs font-bold text-charcoal-600">Qty:</span>
                  <button
                    type="button"
                    onClick={() => setChosenQty((q) => Math.max(1, q - 1))}
                    className="p-1 rounded-lg hover:bg-white cursor-pointer"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <span className="text-sm font-extrabold min-w-[20px] text-center">{chosenQty}</span>
                  <button
                    type="button"
                    onClick={() => setChosenQty((q) => Math.min(10, q + 1))}
                    className="p-1 rounded-lg hover:bg-white cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>

                {!myOrder ? (
                  <Button disabled={poolStatus !== 'Filling'} onClick={handleJoinBatch}>
                    <Plus className="w-4 h-4" />
                    Join Batch Before Cutoff
                  </Button>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      disabled={poolStatus !== 'Filling'}
                      onClick={handleUpdateMyOrder}
                    >
                      Update Order
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={poolStatus !== 'Filling'}
                      onClick={handleCancelMyOrder}
                    >
                      <XCircle className="w-4 h-4 text-red-400" />
                      Cancel Before Cutoff
                    </Button>
                  </div>
                )}
              </div>
            </Card>

            <Card className="p-5 sm:p-6">
              <h4 className="text-sm font-bold text-charcoal mb-1">
                Dynamic Fee Drop Curve vs. Solo Ordering
              </h4>
              <p className="text-xs text-charcoal-600 mb-4">
                Cancelled orders are automatically removed from pool calculations.
              </p>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={feeCurveData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                    <XAxis dataKey="students" tick={{ fontSize: 12, fill: '#57534E' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#57534E' }} unit="₹" />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="solo"
                      name="Solo Delivery Fee"
                      stroke="#A8A29E"
                      fill="#F4F0EA"
                      strokeDasharray="4 4"
                    />
                    <Area
                      type="monotone"
                      dataKey="fee"
                      name="Pooled Fee"
                      stroke="#15803D"
                      fill="#DCFCE7"
                      strokeWidth={2.5}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Right: Live Participant Feed */}
          <div className="lg:col-span-5 space-y-4">
            <Card className="p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h4 className="text-base font-bold text-charcoal">Live Batch Participants</h4>
                <Badge tone="green">
                  <Users className="w-3 h-3" /> {effectiveOrderCount} Active
                </Badge>
              </div>

              <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                {participants.map((entry) => {
                  const isCancelled = entry.fulfillmentMode === 'cancelled';
                  const isFallback = entry.fulfillmentMode === 'regular_delivery_fallback';
                  return (
                    <div
                      key={entry.id}
                      className={`flex items-center justify-between p-3 rounded-xl border text-xs ${
                        isCancelled
                          ? 'bg-red-50/40 border-red-200 opacity-60'
                          : entry.isMine
                            ? 'bg-brand-orange-soft border-brand-orange-border'
                            : 'bg-warm-surface border-warm-border'
                      }`}
                    >
                      <div>
                        <p className={`font-bold text-charcoal ${isCancelled ? 'line-through' : ''}`}>
                          {entry.studentName} · {entry.room}
                        </p>
                        <p className="text-charcoal-600">
                          {entry.quantity}x {entry.dishName} ({formatINR(entry.unitPrice * entry.quantity)})
                        </p>
                      </div>
                      <Badge
                        tone={isCancelled ? 'red' : isFallback ? 'amber' : 'green'}
                      >
                        {isCancelled
                          ? 'Cancelled'
                          : isFallback
                            ? 'Regular Fallback'
                            : `${formatINR(effectiveFee)} fee`}
                      </Badge>
                    </div>
                  );
                })}
              </div>

              <div className="p-3.5 rounded-xl bg-savings-light border border-savings-border flex items-center gap-2.5">
                <TrendingDown className="w-5 h-5 text-savings shrink-0" />
                <p className="text-xs font-semibold text-savings">
                  {poolStatus === 'Failed'
                    ? 'Fallback active: orders routed individually without cancellation.'
                    : `Collective hostel savings on this batch: ${formatINR(
                        (selectedBatch.baseSoloFee - effectiveFee) * effectiveOrderCount
                      )}`}
                </p>
              </div>

              <div className="p-3 rounded-xl bg-warm-surface border border-warm-border flex items-center gap-2 text-xs text-charcoal-700 font-medium">
                <Bike className="w-4 h-4 text-brand-orange shrink-0" />
                <span>
                  Single-restaurant dispatch guarantee: only {restaurant.name} orders ride together.
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-[11px] text-charcoal-500">
                <Clock className="w-3.5 h-3.5" />
                <span>Cutoff at {selectedBatch.cutoffTimeLabel} · Drop-off {selectedHostel.dropPoints[0]?.label}</span>
              </div>
            </Card>
          </div>
        </div>

        {/* Configurable Dynamic Fee Engine & Live Solo vs Pooled Comparison */}
        <DynamicFeeBreakdownCard
          initialOrders={10}
          initialSoloFee={35}
          initialSubscription={
            'free'
          }
        />
      </AsyncBoundary>
    </div>
  );
};
