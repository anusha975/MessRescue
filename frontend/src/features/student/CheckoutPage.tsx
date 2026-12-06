import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  CreditCard,
  Crown,
  MapPin,
  Minus,
  Plus,
  ShieldCheck,
  TrendingDown,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader, VegIndicator } from '../../components/ui/Primitives';
import { AsyncBoundary, EmptyState } from '../../components/ui/StateViews';
import { computeDynamicFeeBreakdown, type FeeSubscriptionStatus } from '../../lib/feeCalculator';
import { formatINR } from '../../lib/formatters';
import type { StudentOrder } from '../../types';

export const CheckoutPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    cart,
    updateCartQty,
    cartSubtotal,
    batches,
    activeBatchId,
    restaurants,
    selectedHostel,
    selectedDropPointId,
    activePassId,
    placePooledOrder,
  } = useApp();

  const [paymentMethod, setPaymentMethod] = useState('Sandbox UPI Sim');
  const [simulateDecline, setSimulateDecline] = useState(false);
  const [paymentError, setPaymentError] = useState<string | null>(null);
  const [instructions, setInstructions] = useState('Leave at thermal rack if I am 2 mins late');
  const [confirmedOrder, setConfirmedOrder] = useState<StudentOrder | null>(null);

  const batch = batches.find((b) => b.id === activeBatchId) ?? batches[0];
  const restaurant = restaurants.find((r) => r.id === batch.restaurantId) ?? restaurants[0];
  const dropPoint =
    selectedHostel.dropPoints.find((dp) => dp.id === selectedDropPointId) ??
    selectedHostel.dropPoints[0];

  const projectedCount = batch.currentOrderCount + 1;
  const subStatus: FeeSubscriptionStatus =
    activePassId === 'plan-semester'
      ? 'semester_pass'
      : activePassId === 'plan-pro'
        ? 'pro_pass'
        : 'free';
  const hasPass = subStatus !== 'free';

  const feeBreakdown = computeDynamicFeeBreakdown({
    soloDeliveryCost: batch.baseSoloFee,
    totalRiderBatchCost: 100,
    confirmedOrders: projectedCount,
    minGuaranteedBatchSize: batch.minOrdersRequired,
    swiggyPromoSubsidyPerOrder: 0,
    subscriptionStatus: subStatus,
    minimumGuaranteeMode: 'fallback_to_solo_on_failure',
    batchFailedFallback: false,
  });

  const rawPoolFee = feeBreakdown.deliveryCostPerOrder;
  const passDiscount = feeBreakdown.passDiscount;
  const finalDeliveryFee = feeBreakdown.studentDeliveryFee;
  const grandTotal = cartSubtotal + finalDeliveryFee;
  const savings = feeBreakdown.savingsPerStudent;

  if (confirmedOrder) {
    return (
      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-10 animate-fade-up">
        <Card className="p-6 sm:p-8 text-center space-y-5 shadow-elevated">
          <div className="w-16 h-16 rounded-full bg-savings-light text-savings flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-9 h-9" />
          </div>
          <div>
            <Badge tone="green">Pooled Order Confirmed</Badge>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-charcoal mt-2">
              Order #{confirmedOrder.orderCode} Joined the Pool!
            </h1>
            <p className="text-sm text-charcoal-600 mt-1">
              {confirmedOrder.restaurantName} · Delivering to {confirmedOrder.dropPointLabel}
            </p>
          </div>

          <div className="bg-savings-light/70 border border-savings-border rounded-2xl p-4 flex items-center justify-between text-left">
            <div>
              <p className="text-xs font-bold uppercase text-savings">Delivery Fee Saved</p>
              <p className="text-xl font-extrabold text-savings">
                {formatINR(confirmedOrder.totalSavings)} Saved
              </p>
              <p className="text-[11px] text-charcoal-600 mt-0.5">
                Sandbox TXN: {confirmedOrder.sandboxTxnId} · Status: {confirmedOrder.lifecycleStatus}
              </p>
            </div>
            <div className="text-right">
              <p className="text-xs text-charcoal-600">Total Paid</p>
              <p className="text-lg font-extrabold text-charcoal">
                {formatINR(confirmedOrder.totalPaid)}
              </p>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 pt-2">
            <Button className="flex-1" onClick={() => navigate(`/orders/${confirmedOrder.id}`)}>
              View Order Details &amp; Progress
              <ArrowRight className="w-4 h-4" />
            </Button>
            <Button variant="outline" className="flex-1" onClick={() => navigate('/tracking')}>
              Live Tracking
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Pooled Checkout & Savings Summary"
          subtitle={`Joining ${restaurant.name} batch for ${selectedHostel.name} (${batch.cutoffTimeLabel} cutoff).`}
        />

        {cart.length === 0 ? (
          <EmptyState
            title="Your pooled basket is empty"
            description="Pick dishes from tonight's open partner restaurants to join a shared hostel delivery pool."
            actionLabel="Browse Restaurants"
            onAction={() => navigate('/restaurants')}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left: Basket Items + Drop Point + Payment */}
            <div className="lg:col-span-7 space-y-5">
              <Card className="p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-bold text-charcoal">{restaurant.name}</h3>
                  <Badge tone="orange">Pool #{batch.currentOrderCount + 1}</Badge>
                </div>

                <div className="space-y-3">
                  {cart.map((item) => (
                    <div
                      key={item.dish.id}
                      className="flex items-center justify-between gap-3 p-3 rounded-xl bg-warm-surface border border-warm-border"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <VegIndicator isVeg={item.dish.isVeg} />
                        <div className="min-w-0">
                          <p className="text-sm font-bold text-charcoal truncate">{item.dish.name}</p>
                          <p className="text-xs text-charcoal-600">{formatINR(item.dish.price)} each</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <div className="inline-flex items-center gap-2 bg-white border border-warm-border rounded-xl px-2 py-1">
                          <button
                            onClick={() => updateCartQty(item.dish.id, -1)}
                            className="p-0.5 text-charcoal cursor-pointer"
                          >
                            <Minus className="w-3.5 h-3.5" />
                          </button>
                          <span className="text-xs font-extrabold min-w-[16px] text-center">
                            {item.quantity}
                          </span>
                          <button
                            onClick={() => updateCartQty(item.dish.id, 1)}
                            className="p-0.5 text-charcoal cursor-pointer"
                          >
                            <Plus className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        <span className="text-sm font-extrabold text-charcoal min-w-[54px] text-right">
                          {formatINR(item.dish.price * item.quantity)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>

              <Card className="p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-brand-orange" />
                    <h3 className="text-sm font-bold text-charcoal">Hostel Drop Point</h3>
                  </div>
                  <Button size="sm" variant="ghost" onClick={() => navigate('/slot-drop')}>
                    Change
                  </Button>
                </div>
                <p className="text-sm font-bold text-charcoal">
                  {selectedHostel.name} · {dropPoint.label}
                </p>
                <p className="text-xs text-charcoal-600">{dropPoint.landmark}</p>

                <div className="pt-2">
                  <label className="text-xs font-bold text-charcoal-600 block mb-1">
                    Drop Instructions
                  </label>
                  <input
                    type="text"
                    value={instructions}
                    onChange={(e) => setInstructions(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
                  />
                </div>
              </Card>

              <Card className="p-5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <CreditCard className="w-4 h-4 text-brand-orange" />
                    <h3 className="text-sm font-bold text-charcoal">Sandbox Payment Gateway</h3>
                  </div>
                  <Badge tone="orange">Mock Gateway · No Real Credentials</Badge>
                </div>
                <p className="text-[11px] text-charcoal-600">
                  Prototype sandbox only — never enter real credit card numbers, CVVs, or UPI PINs.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {['Sandbox UPI Sim', 'Sandbox Wallet Sim', 'Campus Credits Sim'].map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setPaymentMethod(m)}
                      className={`px-3 py-2.5 rounded-xl border text-xs font-bold cursor-pointer ${
                        paymentMethod === m
                          ? 'bg-charcoal text-white border-charcoal'
                          : 'bg-white text-charcoal border-warm-border hover:bg-warm-surface'
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <div className="flex items-center justify-between pt-1 text-xs">
                  <span className="font-semibold text-charcoal-600">Sandbox Outcome Test:</span>
                  <button
                    type="button"
                    onClick={() => {
                      setSimulateDecline((v) => !v);
                      setPaymentError(null);
                    }}
                    className={`px-2.5 py-1 rounded-lg border font-bold cursor-pointer ${
                      simulateDecline
                        ? 'bg-red-50 border-red-200 text-red-700'
                        : 'bg-savings-light border-savings-border text-savings'
                    }`}
                  >
                    {simulateDecline ? 'Simulate Declined (402)' : 'Simulate Authorized'}
                  </button>
                </div>
                {paymentError && (
                  <p className="text-xs font-semibold text-red-700 bg-red-50 border border-red-200 rounded-xl p-2.5">
                    {paymentError}
                  </p>
                )}
              </Card>
            </div>

            {/* Right: Bill & Savings Breakdown */}
            <div className="lg:col-span-5">
              <Card className="p-5 sm:p-6 space-y-4 sticky top-24">
                <h3 className="text-lg font-extrabold text-charcoal">Bill &amp; Pool Breakdown</h3>

                <div className="space-y-2.5 text-sm">
                  <div className="flex justify-between">
                    <span className="text-charcoal-600">Item Subtotal</span>
                    <span className="font-bold text-charcoal">{formatINR(cartSubtotal)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-charcoal-600">
                    <span>Batch Total Rider Cost ({projectedCount} orders)</span>
                    <span>{formatINR(feeBreakdown.totalDeliveryCost)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-charcoal-600">Solo Delivery Cost</span>
                    <span className="line-through text-charcoal-400">{formatINR(feeBreakdown.soloComparison)}</span>
                  </div>
                  <div className="flex justify-between text-savings font-semibold">
                    <span>Delivery Cost / Order ({projectedCount} in pool)</span>
                    <span>{formatINR(rawPoolFee)}</span>
                  </div>
                  {feeBreakdown.swiggySubsidy > 0 && (
                    <div className="flex justify-between text-xs text-charcoal-600">
                      <span>Swiggy Promotional Subsidy</span>
                      <span>-{formatINR(feeBreakdown.swiggySubsidy)}</span>
                    </div>
                  )}
                  {hasPass && (
                    <div className="flex justify-between text-brand-orange font-semibold">
                      <span className="inline-flex items-center gap-1">
                        <Crown className="w-3.5 h-3.5" /> Rescue Pass Discount
                      </span>
                      <span>-{formatINR(passDiscount)}</span>
                    </div>
                  )}
                  <div className="flex justify-between text-xs text-charcoal-600">
                    <span>Student Delivery Fee</span>
                    <span className="font-bold text-charcoal">{formatINR(finalDeliveryFee)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-charcoal-600">
                    <span>Platform Contribution</span>
                    <span>{formatINR(feeBreakdown.platformContributionPerOrder)}/order</span>
                  </div>
                  <div className="border-t border-warm-border pt-3 flex justify-between text-base font-extrabold text-charcoal">
                    <span>To Pay</span>
                    <span>{formatINR(grandTotal)}</span>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-warm-surface border border-warm-border text-[11px] text-charcoal-600">
                  Demo fee comparison: Solo {formatINR(feeBreakdown.soloComparison)} vs Pooled{' '}
                  {formatINR(finalDeliveryFee)} (Potential saving {formatINR(savings)}). Demo assumptions, not actual Swiggy commercial prices.
                </div>

                <div className="p-3.5 rounded-xl bg-savings-light border border-savings-border flex items-center gap-2.5">
                  <TrendingDown className="w-5 h-5 text-savings shrink-0" />
                  <p className="text-xs font-bold text-savings">
                    You save {formatINR(savings)} vs ordering solo! If more students join before{' '}
                    {batch.cutoffTimeLabel}, your fee drops automatically.
                  </p>
                </div>

                {!hasPass && (
                  <button
                    onClick={() => navigate('/pass')}
                    className="w-full p-3 rounded-xl bg-brand-orange-soft border border-brand-orange-border text-left flex items-center justify-between cursor-pointer hover:bg-brand-orange-soft/70"
                  >
                    <div>
                      <p className="text-xs font-extrabold text-brand-orange">
                        Unlock ₹0 delivery on 10+ pools
                      </p>
                      <p className="text-[11px] text-charcoal-700">Activate Mess Rescue Pro Pass (₹99/mo)</p>
                    </div>
                    <ArrowRight className="w-4 h-4 text-brand-orange" />
                  </button>
                )}

                <Button
                  size="lg"
                  className="w-full"
                  onClick={() => {
                    if (simulateDecline) {
                      setPaymentError('Sandbox payment declined (simulated test failure). Order remains in Cart.');
                      return;
                    }
                    setPaymentError(null);
                    setConfirmedOrder(placePooledOrder(paymentMethod, instructions));
                  }}
                >
                  <ShieldCheck className="w-4 h-4" />
                  Authorize Sandbox Payment · {formatINR(grandTotal)}
                </Button>
              </Card>
            </div>
          </div>
        )}
      </AsyncBoundary>
    </div>
  );
};
