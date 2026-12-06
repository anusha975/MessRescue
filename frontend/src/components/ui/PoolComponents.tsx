import React from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Flame,
  Plus,
  Sparkles,
  TrendingDown,
  Users,
} from 'lucide-react';
import {
  cn,
  formatINR,
  formatMealSlot,
  getNextTierInfo,
  getRiskBadgeStyles,
} from '../../lib/formatters';
import type { MessMealCard, PooledBatch } from '../../types';
import { Badge, Button, Card, VegIndicator } from './Primitives';

export const MenuMealCardView: React.FC<{
  meal: MessMealCard;
  onOpenBackup?: (meal: MessMealCard) => void;
  onInspectRisk?: (meal: MessMealCard) => void;
  compact?: boolean;
}> = ({ meal, onOpenBackup, onInspectRisk, compact }) => {
  const risk = getRiskBadgeStyles(meal.riskLevel);
  const pct = Math.round(meal.skipProbability * 100);

  return (
    <Card
      hoverable={Boolean(onInspectRisk)}
      onClick={() => onInspectRisk?.(meal)}
      className={cn('p-4 sm:p-5 flex flex-col justify-between gap-3.5', meal.riskLevel === 'high' && 'ring-1 ring-red-200/80')}
    >
      <div>
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-charcoal-600">
              {formatMealSlot(meal.slot)}
            </span>
            <span className="text-xs text-charcoal-400">·</span>
            <span className="text-xs font-medium text-charcoal-600">{meal.timeWindow}</span>
          </div>
          <span
            className={cn(
              'inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold border',
              risk.bg,
              risk.text,
              risk.border
            )}
          >
            <Sparkles className="w-3 h-3" />
            {pct}% Skip Risk
          </span>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {meal.dishes.map((dish) => (
            <span
              key={dish}
              className="text-xs sm:text-sm font-semibold text-charcoal bg-warm-surface px-2.5 py-1 rounded-lg border border-warm-border/70"
            >
              {dish}
            </span>
          ))}
        </div>

        {!compact && (
          <div className="mt-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs text-charcoal-600">
              <span>AI Prediction: ~{meal.predictedSkipCount} students likely to skip</span>
              <span className="font-semibold text-charcoal-700">
                Confidence {Math.round(meal.aiConfidence * 100)}%
              </span>
            </div>
            <div className="w-full h-1.5 bg-warm-surface rounded-full overflow-hidden">
              <div
                className={cn(
                  'h-full rounded-full transition-all duration-500',
                  meal.riskLevel === 'high'
                    ? 'bg-red-500'
                    : meal.riskLevel === 'medium'
                      ? 'bg-amber-500'
                      : 'bg-savings'
                )}
                style={{ width: `${pct}%` }}
              />
            </div>
            {meal.topFactors[0] && (
              <p className="text-xs text-charcoal-600 pt-0.5">
                Top signal: <span className="font-semibold text-charcoal">{meal.topFactors[0].label}</span>
              </p>
            )}
          </div>
        )}
      </div>

      <div className="flex items-center justify-between pt-2 border-t border-warm-border/70 gap-2">
        <div className="flex items-center gap-2.5 text-xs font-medium text-charcoal-600">
          <span className="inline-flex items-center gap-1 font-semibold text-charcoal-700">
            <VegIndicator isVeg={meal.vegOnly} />
            {meal.vegOnly ? 'Veg' : 'Non-Veg'}
          </span>
          {meal.verifiedByRep && (
            <span className="inline-flex items-center gap-1 text-savings font-semibold">
              <CheckCircle2 className="w-3.5 h-3.5" /> Rep Verified
            </span>
          )}
        </div>
        {onOpenBackup && meal.riskLevel !== 'low' && (
          <Button
            size="sm"
            variant={meal.riskLevel === 'high' ? 'primary' : 'outline'}
            onClick={(e) => {
              e.stopPropagation();
              onOpenBackup(meal);
            }}
          >
            {meal.linkedBatchId ? 'Join Backup Batch' : 'View Backup Pools'}
            <ArrowRight className="w-3.5 h-3.5" />
          </Button>
        )}
      </div>
    </Card>
  );
};

export const DeliveryFeeMeter: React.FC<{
  batch: PooledBatch;
  onSimulateJoin?: (batchId: string) => void;
  showTierSteps?: boolean;
}> = ({ batch, onSimulateJoin, showTierSteps = true }) => {
  const nextInfo = getNextTierInfo(batch.currentOrderCount, batch.feeTiers);
  const maxTierTarget = batch.feeTiers[batch.feeTiers.length - 1]?.minOrders ?? 20;
  const progressPct = Math.min(100, Math.round((batch.currentOrderCount / maxTierTarget) * 100));
  const savingsVsSolo = batch.baseSoloFee - batch.currentFeePerOrder;

  return (
    <div className="bg-warm-surface/80 border border-warm-border rounded-2xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-brand-orange-soft text-brand-orange flex items-center justify-center">
            <Users className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-semibold text-charcoal-600 uppercase tracking-wide">
              Live Pool Counter
            </p>
            <p className="text-sm font-extrabold text-charcoal">
              {batch.currentOrderCount} / {batch.maxOrdersCapacity} students joined
            </p>
          </div>
        </div>

        <div className="text-right">
          <div className="flex items-center justify-end gap-2">
            <span className="text-xs line-through text-charcoal-400">
              {formatINR(batch.baseSoloFee)} solo
            </span>
            <Badge tone="green">
              <TrendingDown className="w-3 h-3" />
              {formatINR(batch.currentFeePerOrder)} fee now
            </Badge>
          </div>
          <p className="text-[11px] font-semibold text-savings mt-0.5">
            Saving {formatINR(savingsVsSolo)} per student
          </p>
        </div>
      </div>

      {/* Progress Meter */}
      <div>
        <div className="h-3 w-full bg-white rounded-full border border-warm-border overflow-hidden p-0.5">
          <div
            className="h-full rounded-full bg-gradient-to-r from-brand-orange to-savings transition-all duration-500"
            style={{ width: `${progressPct}%` }}
          />
        </div>
        <div className="flex items-center justify-between mt-1.5 text-xs">
          <span className="font-semibold text-charcoal-700">
            {nextInfo.isMaxTier ? (
              <span className="text-savings inline-flex items-center gap-1">
                <Flame className="w-3.5 h-3.5" /> Mega Rescue ₹5 floor unlocked!
              </span>
            ) : (
              <>
                <span className="text-brand-orange font-bold">{nextInfo.ordersNeeded} more</span>{' '}
                {nextInfo.ordersNeeded === 1 ? 'order' : 'orders'} drops fee to{' '}
                <span className="text-savings font-bold">{formatINR(nextInfo.nextFee)}</span>
              </>
            )}
          </span>
          <span className="text-charcoal-600 inline-flex items-center gap-1 font-medium">
            <Clock className="w-3.5 h-3.5" /> {batch.minutesToCutoff}m to cutoff
          </span>
        </div>
      </div>

      {showTierSteps && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
          {batch.feeTiers.map((tier) => {
            const unlocked = batch.currentOrderCount >= tier.minOrders;
            const isCurrent = batch.currentFeePerOrder === tier.feePerOrder;
            return (
              <div
                key={tier.label}
                className={cn(
                  'rounded-xl px-2.5 py-2 border text-xs transition-colors',
                  isCurrent
                    ? 'bg-savings-light border-savings text-savings font-bold'
                    : unlocked
                      ? 'bg-white border-warm-border text-charcoal font-semibold'
                      : 'bg-white/60 border-warm-border/60 text-charcoal-400'
                )}
              >
                <div className="flex items-center justify-between">
                  <span>{tier.minOrders}{tier.maxOrders ? `–${tier.maxOrders}` : '+'}</span>
                  <span className="font-extrabold">{formatINR(tier.feePerOrder)}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {onSimulateJoin && batch.status === 'open' && (
        <div className="flex justify-end">
          <Button
            size="sm"
            variant="outline"
            onClick={() => onSimulateJoin(batch.id)}
          >
            <Plus className="w-3.5 h-3.5" />
            Simulate +1 Student Joining
          </Button>
        </div>
      )}
    </div>
  );
};
