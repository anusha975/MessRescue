export type FeeSubscriptionStatus = 'free' | 'pro_pass' | 'semester_pass';
export type GuaranteeMode = 'fallback_to_solo_on_failure' | 'platform_absorbs_shortfall';

export interface FeeEngineInputs {
  soloDeliveryCost: number;
  totalRiderBatchCost: number;
  confirmedOrders: number;
  minGuaranteedBatchSize: number;
  swiggyPromoSubsidyPerOrder: number;
  subscriptionStatus: FeeSubscriptionStatus;
  minimumGuaranteeMode: GuaranteeMode;
  batchFailedFallback: boolean;
  proPassFreeThreshold?: number;
  proPassFeeCap?: number;
  semesterPassFreeThreshold?: number;
  semesterPassFeeCap?: number;
}

export interface FeeEngineBreakdown {
  totalDeliveryCost: number;
  deliveryCostPerOrder: number;
  studentDeliveryFee: number;
  swiggySubsidy: number;
  passDiscount: number;
  savingsPerStudent: number;
  platformContributionPerOrder: number;
  batchTotalPlatformContribution: number;
  minimumGuaranteeApplied: boolean;
  batchFailedFallback: boolean;
  soloComparison: number;
  pooledComparison: number;
  potentialSaving: number;
}

export function computeDynamicFeeBreakdown(inputs: FeeEngineInputs): FeeEngineBreakdown {
  const solo = Math.max(0, inputs.soloDeliveryCost);
  const totalBatchCost = Math.max(0, inputs.totalRiderBatchCost);
  const confirmed = Math.max(0, inputs.confirmedOrders);
  const minGuarantee = Math.max(1, inputs.minGuaranteedBatchSize);
  const promoPerOrder = Math.max(0, inputs.swiggyPromoSubsidyPerOrder);

  const proThreshold = inputs.proPassFreeThreshold ?? 10;
  const proCap = inputs.proPassFeeCap ?? 9;
  const semThreshold = inputs.semesterPassFreeThreshold ?? 5;
  const semCap = inputs.semesterPassFeeCap ?? 5;

  if (inputs.batchFailedFallback) {
    return {
      totalDeliveryCost: Number((solo * Math.max(1, confirmed)).toFixed(2)),
      deliveryCostPerOrder: solo,
      studentDeliveryFee: solo,
      swiggySubsidy: 0,
      passDiscount: 0,
      savingsPerStudent: 0,
      platformContributionPerOrder: 0,
      batchTotalPlatformContribution: 0,
      minimumGuaranteeApplied: false,
      batchFailedFallback: true,
      soloComparison: solo,
      pooledComparison: solo,
      potentialSaving: 0,
    };
  }

  let minimumGuaranteeApplied = false;
  let guaranteeShortfallPerOrder = 0;
  let divisor = Math.max(1, confirmed);

  if (confirmed < minGuarantee && inputs.minimumGuaranteeMode === 'platform_absorbs_shortfall') {
    minimumGuaranteeApplied = true;
    divisor = minGuarantee;
    const guaranteedPerOrder = totalBatchCost / divisor;
    if (confirmed > 0) {
      guaranteeShortfallPerOrder = Math.max(0, totalBatchCost / confirmed - guaranteedPerOrder);
    }
  }

  const rawCostPerOrder = Number((totalBatchCost / divisor).toFixed(2));
  const cappedBase = Math.min(solo, rawCostPerOrder);
  const promoApplied = Math.min(cappedBase, promoPerOrder);
  const afterPromo = Math.max(0, cappedBase - promoApplied);

  let passDiscount = 0;
  if (inputs.subscriptionStatus === 'pro_pass') {
    if (confirmed >= proThreshold) {
      passDiscount = afterPromo;
    } else if (afterPromo > proCap) {
      passDiscount = afterPromo - proCap;
    }
  } else if (inputs.subscriptionStatus === 'semester_pass') {
    if (confirmed >= semThreshold) {
      passDiscount = afterPromo;
    } else if (afterPromo > semCap) {
      passDiscount = afterPromo - semCap;
    }
  }

  passDiscount = Number(Math.max(0, passDiscount).toFixed(2));
  const studentFee = Number(Math.max(0, afterPromo - passDiscount).toFixed(2));
  const savings = Number(Math.max(0, solo - studentFee).toFixed(2));
  const swiggySubsidy = Number((promoApplied + guaranteeShortfallPerOrder).toFixed(2));
  const platformContributionPerOrder = Number((swiggySubsidy + passDiscount).toFixed(2));
  const batchTotalPlatformContribution = Number(
    (confirmed > 0 ? Math.max(0, totalBatchCost - studentFee * confirmed) : platformContributionPerOrder).toFixed(2)
  );

  return {
    totalDeliveryCost: Number(totalBatchCost.toFixed(2)),
    deliveryCostPerOrder: rawCostPerOrder,
    studentDeliveryFee: studentFee,
    swiggySubsidy,
    passDiscount,
    savingsPerStudent: savings,
    platformContributionPerOrder,
    batchTotalPlatformContribution,
    minimumGuaranteeApplied,
    batchFailedFallback: false,
    soloComparison: solo,
    pooledComparison: studentFee,
    potentialSaving: savings,
  };
}
