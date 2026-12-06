import React from 'react';
import { Check, XCircle } from 'lucide-react';
import type { OrderLifecycleStatus } from '../../types';

export const LIFECYCLE_STEPS: OrderLifecycleStatus[] = [
  'Cart',
  'Waiting for batch',
  'Batch confirmed',
  'Restaurant accepted',
  'Preparing',
  'Ready for pickup',
  'Dispatched',
  'Delivered',
];

export const OrderProgressTracker: React.FC<{
  status: OrderLifecycleStatus;
}> = ({ status }) => {
  if (status === 'Cancelled') {
    return (
      <div className="p-4 rounded-2xl bg-red-50 border border-red-200 flex items-center gap-3 text-red-700">
        <XCircle className="w-6 h-6 shrink-0" />
        <div>
          <p className="text-sm font-extrabold">Order Cancelled</p>
          <p className="text-xs">
            Cancelled before batch cutoff, removed from pooled batch count, and sandbox payment refunded.
          </p>
        </div>
      </div>
    );
  }

  const activeIdx = LIFECYCLE_STEPS.indexOf(status);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
        {LIFECYCLE_STEPS.map((step, idx) => {
          const isCompleted = idx < activeIdx || status === 'Delivered';
          const isCurrent = idx === activeIdx && status !== 'Delivered';
          return (
            <div
              key={step}
              className={`p-2.5 rounded-xl border text-center flex flex-col items-center gap-1.5 transition-all ${
                isCompleted
                  ? 'bg-savings-light/70 border-savings-border text-savings'
                  : isCurrent
                    ? 'bg-brand-orange-soft border-brand-orange text-brand-orange ring-1 ring-brand-orange'
                    : 'bg-warm-surface/60 border-warm-border text-charcoal-400'
              }`}
            >
              <div
                className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-extrabold ${
                  isCompleted
                    ? 'bg-savings text-white'
                    : isCurrent
                      ? 'bg-brand-orange text-white animate-pulse-soft'
                      : 'bg-white border border-warm-border text-charcoal-500'
                }`}
              >
                {isCompleted ? <Check className="w-3.5 h-3.5" /> : idx + 1}
              </div>
              <span className="text-[11px] font-bold leading-tight">{step}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
