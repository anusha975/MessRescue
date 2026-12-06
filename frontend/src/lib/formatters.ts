import type { FeeTierBracket, MealSlot, SkipRiskLevel } from '../types';

export function formatINR(amount: number): string {
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

export function getFeeForCount(count: number, tiers: FeeTierBracket[]): number {
  const effective = Math.max(1, count);
  for (const tier of tiers) {
    if (effective >= tier.minOrders && (tier.maxOrders === null || effective <= tier.maxOrders)) {
      return tier.feePerOrder;
    }
  }
  return tiers[tiers.length - 1]?.feePerOrder ?? 40;
}

export function getNextTierInfo(count: number, tiers: FeeTierBracket[]) {
  const sorted = [...tiers].sort((a, b) => a.minOrders - b.minOrders);
  const currentFee = getFeeForCount(count, sorted);
  const nextTier = sorted.find((t) => t.minOrders > count && t.feePerOrder < currentFee);
  if (!nextTier) {
    return {
      isMaxTier: true,
      ordersNeeded: 0,
      nextFee: currentFee,
      nextLabel: 'Lowest tier unlocked',
    };
  }
  return {
    isMaxTier: false,
    ordersNeeded: nextTier.minOrders - count,
    nextFee: nextTier.feePerOrder,
    nextLabel: nextTier.label,
  };
}

export function getRiskBadgeStyles(risk: SkipRiskLevel): {
  bg: string;
  text: string;
  border: string;
  label: string;
} {
  switch (risk) {
    case 'high':
      return {
        bg: 'bg-red-50',
        text: 'text-red-700',
        border: 'border-red-200',
        label: 'High Skip Risk',
      };
    case 'medium':
      return {
        bg: 'bg-amber-50',
        text: 'text-amber-800',
        border: 'border-amber-200',
        label: 'Moderate Skip Risk',
      };
    case 'low':
      return {
        bg: 'bg-emerald-50',
        text: 'text-emerald-700',
        border: 'border-emerald-200',
        label: 'Low Skip Risk',
      };
  }
}

export function formatMealSlot(slot: MealSlot): string {
  switch (slot) {
    case 'breakfast':
      return 'Breakfast';
    case 'lunch':
      return 'Lunch';
    case 'snacks':
      return 'Evening Snacks';
    case 'dinner':
      return 'Dinner';
  }
}

export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}
