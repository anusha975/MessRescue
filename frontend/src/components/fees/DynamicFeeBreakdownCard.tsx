import React, { useMemo, useState } from 'react';
import { Calculator, Info, ShieldCheck, SlidersHorizontal, TrendingDown } from 'lucide-react';
import {
  computeDynamicFeeBreakdown,
  type FeeSubscriptionStatus,
  type GuaranteeMode,
} from '../../lib/feeCalculator';
import { formatINR } from '../../lib/formatters';
import { Badge, Card } from '../ui/Primitives';

export const DynamicFeeBreakdownCard: React.FC<{
  initialOrders?: number;
  initialSoloFee?: number;
  initialSubscription?: FeeSubscriptionStatus;
  initialFailedFallback?: boolean;
}> = ({
  initialOrders = 10,
  initialSoloFee = 35,
  initialSubscription = 'free',
  initialFailedFallback = false,
}) => {
  const [soloCost, setSoloCost] = useState(initialSoloFee);
  const [totalRiderCost, setTotalRiderCost] = useState(100);
  const [confirmedOrders, setConfirmedOrders] = useState(initialOrders);
  const [minGuarantee, setMinGuarantee] = useState(5);
  const [promoSubsidy, setPromoSubsidy] = useState(0);
  const [subscription, setSubscription] = useState<FeeSubscriptionStatus>(initialSubscription);
  const [guaranteeMode, setGuaranteeMode] = useState<GuaranteeMode>('fallback_to_solo_on_failure');
  const [failedFallback, setFailedFallback] = useState(initialFailedFallback);

  const breakdown = useMemo(
    () =>
      computeDynamicFeeBreakdown({
        soloDeliveryCost: soloCost,
        totalRiderBatchCost: totalRiderCost,
        confirmedOrders,
        minGuaranteedBatchSize: minGuarantee,
        swiggyPromoSubsidyPerOrder: promoSubsidy,
        subscriptionStatus: subscription,
        minimumGuaranteeMode: guaranteeMode,
        batchFailedFallback: failedFallback,
      }),
    [
      soloCost,
      totalRiderCost,
      confirmedOrders,
      minGuarantee,
      promoSubsidy,
      subscription,
      guaranteeMode,
      failedFallback,
    ]
  );

  return (
    <Card className="p-5 sm:p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Calculator className="w-5 h-5 text-brand-orange" />
          <div>
            <h3 className="text-base sm:text-lg font-extrabold text-charcoal">
              Configurable Dynamic Fee Engine
            </h3>
            <p className="text-xs text-charcoal-600">
              Adjust rider cost, pool size, Swiggy subsidy, pass status, or minimum guarantee.
            </p>
          </div>
        </div>
        <Badge tone="orange">Demo Assumptions</Badge>
      </div>

      {/* Live Comparison Highlight Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-4 rounded-2xl bg-charcoal text-white">
        <div>
          <p className="text-[11px] uppercase font-bold text-stone-400">Solo Delivery</p>
          <p className="text-2xl font-extrabold text-stone-200 line-through">
            {formatINR(breakdown.soloComparison)}
          </p>
        </div>
        <div>
          <p className="text-[11px] uppercase font-bold text-stone-400">Pooled Delivery</p>
          <p className="text-2xl font-extrabold text-brand-orange">
            {formatINR(breakdown.pooledComparison)}
          </p>
        </div>
        <div>
          <p className="text-[11px] uppercase font-bold text-emerald-300">Potential Saving</p>
          <p className="text-2xl font-extrabold text-emerald-400 flex items-center gap-1.5">
            <TrendingDown className="w-5 h-5" />
            {formatINR(breakdown.potentialSaving)}
          </p>
        </div>
      </div>

      {/* Configurable Inputs */}
      <div className="p-4 rounded-2xl bg-warm-surface border border-warm-border space-y-3">
        <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-charcoal-700">
          <SlidersHorizontal className="w-3.5 h-3.5 text-brand-orange" />
          Configurable Fee Parameters
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Solo Fee (₹)
            </label>
            <input
              type="number"
              min={0}
              value={soloCost}
              onChange={(e) => setSoloCost(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            />
          </div>
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Total Rider Cost (₹)
            </label>
            <input
              type="number"
              min={0}
              value={totalRiderCost}
              onChange={(e) => setTotalRiderCost(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            />
          </div>
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Confirmed Orders
            </label>
            <input
              type="number"
              min={1}
              max={100}
              value={confirmedOrders}
              onChange={(e) => setConfirmedOrders(Math.max(1, Number(e.target.value)))}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            />
          </div>
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Promo Subsidy (₹/ord)
            </label>
            <input
              type="number"
              min={0}
              value={promoSubsidy}
              onChange={(e) => setPromoSubsidy(Math.max(0, Number(e.target.value)))}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Subscription Status
            </label>
            <select
              value={subscription}
              onChange={(e) => setSubscription(e.target.value as FeeSubscriptionStatus)}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            >
              <option value="free">Free User</option>
              <option value="pro_pass">Rescue Pro Pass</option>
              <option value="semester_pass">Semester Squad Pass</option>
            </select>
          </div>
          <div>
            <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
              Min Guarantee ({minGuarantee} orders)
            </label>
            <select
              value={guaranteeMode}
              onChange={(e) => setGuaranteeMode(e.target.value as GuaranteeMode)}
              className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold"
            >
              <option value="fallback_to_solo_on_failure">Fallback to Solo on Failure</option>
              <option value="platform_absorbs_shortfall">Platform Absorbs Shortfall</option>
            </select>
          </div>
          <div className="flex items-end gap-2">
            <button
              type="button"
              onClick={() => setMinGuarantee((m) => (m === 5 ? 8 : 5))}
              className="px-2.5 py-1.5 rounded-lg bg-white border border-warm-border text-xs font-bold cursor-pointer"
            >
              Min: {minGuarantee}
            </button>
            <button
              type="button"
              onClick={() => setFailedFallback((f) => !f)}
              className={`flex-1 px-2.5 py-1.5 rounded-lg border text-xs font-bold cursor-pointer ${
                failedFallback
                  ? 'bg-red-50 text-red-700 border-red-200'
                  : 'bg-white text-charcoal border-warm-border'
              }`}
            >
              {failedFallback ? 'Fallback: ON' : 'Simulate Fallback'}
            </button>
          </div>
        </div>
      </div>

      {/* Transparent 6-Metric Output Table */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
        <div className="p-3 rounded-xl bg-white border border-warm-border">
          <p className="text-charcoal-600">Total Delivery Cost</p>
          <p className="text-base font-extrabold text-charcoal mt-0.5">
            {formatINR(breakdown.totalDeliveryCost)}
          </p>
        </div>
        <div className="p-3 rounded-xl bg-white border border-warm-border">
          <p className="text-charcoal-600">Delivery Cost / Order</p>
          <p className="text-base font-extrabold text-charcoal mt-0.5">
            {formatINR(breakdown.deliveryCostPerOrder)}
          </p>
        </div>
        <div className="p-3 rounded-xl bg-white border border-warm-border">
          <p className="text-charcoal-600">Student Delivery Fee</p>
          <p className="text-base font-extrabold text-brand-orange mt-0.5">
            {formatINR(breakdown.studentDeliveryFee)}
          </p>
        </div>
        <div className="p-3 rounded-xl bg-white border border-warm-border">
          <p className="text-charcoal-600">Swiggy Subsidy / Order</p>
          <p className="text-base font-extrabold text-charcoal mt-0.5">
            {formatINR(breakdown.swiggySubsidy)}
          </p>
        </div>
        <div className="p-3 rounded-xl bg-savings-light/60 border border-savings-border">
          <p className="text-savings font-semibold">Savings / Student</p>
          <p className="text-base font-extrabold text-savings mt-0.5">
            {formatINR(breakdown.savingsPerStudent)}
          </p>
        </div>
        <div className="p-3 rounded-xl bg-white border border-warm-border">
          <p className="text-charcoal-600">Platform Contribution</p>
          <p className="text-base font-extrabold text-charcoal mt-0.5">
            {formatINR(breakdown.platformContributionPerOrder)}/ord ({formatINR(breakdown.batchTotalPlatformContribution)} batch)
          </p>
        </div>
      </div>

      <div className="flex items-start gap-2 text-[11px] text-charcoal-600 bg-warm-surface px-3.5 py-2.5 rounded-xl border border-warm-border">
        <Info className="w-4 h-4 text-brand-orange shrink-0 mt-0.5" />
        <span>
          <strong>Demo Assumptions Notice:</strong> Values shown (e.g., Solo delivery ₹35, Pooled
          delivery ₹10, Potential saving ₹25) are configurable prototype demo assumptions, not actual
          Swiggy commercial pricing.
          {breakdown.minimumGuaranteeApplied && (
            <span className="ml-1 font-bold text-savings inline-flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" /> Minimum guarantee shortfall absorbed by platform.
            </span>
          )}
        </span>
      </div>
    </Card>
  );
};
