import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Bike,
  CheckCircle2,
  Clock,
  MapPin,
  ShieldCheck,
  Store,
  TrendingDown,
  Users,
  XCircle,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import {
  LIFECYCLE_STEPS,
  OrderProgressTracker,
} from '../../components/orders/OrderProgressTracker';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { EmptyState } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';
import type { OrderLifecycleStatus } from '../../types';

export const OrderDetailsPage: React.FC = () => {
  const { orderId } = useParams<{ orderId: string }>();
  const navigate = useNavigate();
  const {
    orders,
    batches,
    cancelStudentOrder,
    advanceStudentOrderStatus,
    setActiveBatchId,
  } = useApp();

  const order = orders.find((o) => o.id === orderId) ?? orders[0];

  if (!order) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12">
        <EmptyState
          title="Order not found"
          description="We could not locate that order in your history."
          actionLabel="View Order Tracking"
          onAction={() => navigate('/tracking')}
        />
      </div>
    );
  }

  const linkedBatch = batches.find((b) => b.id === order.batchId);
  const canCancel = order.lifecycleStatus === 'Waiting for batch' || order.lifecycleStatus === 'Cart';
  const currentStepIdx = LIFECYCLE_STEPS.indexOf(order.lifecycleStatus);
  const nextStep: OrderLifecycleStatus | null =
    currentStepIdx >= 0 && currentStepIdx < LIFECYCLE_STEPS.length - 1
      ? LIFECYCLE_STEPS[currentStepIdx + 1]
      : null;

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <Button variant="outline" size="sm" onClick={() => navigate('/tracking')}>
          <ArrowLeft className="w-4 h-4" />
          Back to Order Tracking
        </Button>
        <div className="flex items-center gap-2">
          <Badge tone="neutral">Sandbox TXN: {order.sandboxTxnId}</Badge>
          <Badge tone={order.lifecycleStatus === 'Cancelled' ? 'red' : 'green'}>
            {order.lifecycleStatus}
          </Badge>
        </div>
      </div>

      <SectionHeader
        title={`Order #${order.orderCode} · ${order.restaurantName}`}
        subtitle={`Placed ${order.createdAtLabel} · Drop point: ${order.hostelName} (${order.dropPointLabel})`}
        action={
          nextStep &&
          order.lifecycleStatus !== 'Cancelled' && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => advanceStudentOrderStatus(order.id, nextStep)}
            >
              Simulate Next Status: {nextStep}
              <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          )
        }
      />

      {/* Visual 9-Status Progress Tracker */}
      <Card className="p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-extrabold text-charcoal">
            Live Order Lifecycle Progress
          </h3>
          <span className="text-xs font-semibold text-charcoal-600">
            Backend-Validated State Machine
          </span>
        </div>
        <OrderProgressTracker status={order.lifecycleStatus} />
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: Items, Drop Point & Cancellation Rules */}
        <div className="lg:col-span-7 space-y-5">
          <Card className="p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Store className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">Items &amp; Summary</h3>
              </div>
              <Badge tone="orange">{order.mealSlot.toUpperCase()}</Badge>
            </div>

            <div className="space-y-2.5">
              {order.items.map((item) => (
                <div
                  key={item.dishName}
                  className="p-3 rounded-xl bg-warm-surface border border-warm-border flex items-center justify-between text-sm"
                >
                  <span className="font-bold text-charcoal">
                    {item.quantity}x {item.dishName}
                  </span>
                  <span className="font-extrabold text-charcoal">
                    {formatINR(item.unitPrice * item.quantity)}
                  </span>
                </div>
              ))}
            </div>

            <div className="border-t border-warm-border pt-3 space-y-2 text-sm">
              <div className="flex justify-between text-charcoal-600">
                <span>Subtotal</span>
                <span className="font-bold text-charcoal">{formatINR(order.subtotal)}</span>
              </div>
              <div className="flex justify-between text-charcoal-600">
                <span>Solo Delivery Fee</span>
                <span className="line-through text-charcoal-400">
                  {formatINR(order.soloDeliveryFee)}
                </span>
              </div>
              <div className="flex justify-between text-savings font-semibold">
                <span>Pooled Delivery Fee</span>
                <span>{formatINR(order.deliveryFeePaid)}</span>
              </div>
              <div className="flex justify-between text-base font-extrabold text-charcoal pt-2 border-t border-warm-border">
                <span>Total Paid ({order.paymentMethod})</span>
                <span>{formatINR(order.totalPaid)}</span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-savings-light border border-savings-border flex items-center gap-2 text-xs font-bold text-savings">
              <TrendingDown className="w-4 h-4 shrink-0" />
              Saved {formatINR(order.totalSavings)} via pooled hostel delivery.
            </div>
          </Card>

          {/* Cancellation Rules Card */}
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h4 className="text-sm font-bold text-charcoal">Cancellation Policy</h4>
              <Badge tone={canCancel ? 'green' : 'neutral'}>
                {canCancel ? 'Free Cancel Available' : 'Locked for Kitchen Prep'}
              </Badge>
            </div>
            <p className="text-xs text-charcoal-600 leading-relaxed">
              Orders can be cancelled before batch cutoff while in{' '}
              <strong>Waiting for batch</strong> status. Cancelled orders are removed from pooled
              batch fee calculations immediately. Once <strong>Batch confirmed</strong>, kitchen
              bulk prep begins and student cancellation locks.
            </p>
            {canCancel && (
              <Button
                variant="outline"
                className="border-red-200 text-red-700 hover:bg-red-50"
                onClick={() => cancelStudentOrder(order.id)}
              >
                <XCircle className="w-4 h-4" />
                Cancel Order Before Cutoff
              </Button>
            )}
          </Card>
        </div>

        {/* Right: Connected Pooled Batch Engine + Drop Hub */}
        <div className="lg:col-span-5 space-y-4">
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-extrabold text-charcoal">Connected Pooled Batch</h4>
              <Badge tone="orange">Live Engine Link</Badge>
            </div>

            {linkedBatch ? (
              <div className="space-y-3">
                <div className="p-3.5 rounded-xl bg-warm-surface border border-warm-border space-y-1.5 text-xs">
                  <div className="flex justify-between font-bold text-charcoal">
                    <span>Batch ID</span>
                    <span>{linkedBatch.id}</span>
                  </div>
                  <div className="flex justify-between text-charcoal-600">
                    <span>Pool Participants</span>
                    <span className="font-bold text-charcoal inline-flex items-center gap-1">
                      <Users className="w-3.5 h-3.5 text-brand-orange" />
                      {linkedBatch.currentOrderCount} / {linkedBatch.maxOrdersCapacity}
                    </span>
                  </div>
                  <div className="flex justify-between text-charcoal-600">
                    <span>Cutoff Window</span>
                    <span className="font-bold text-charcoal inline-flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" /> {linkedBatch.cutoffTimeLabel}
                    </span>
                  </div>
                </div>
                <Button
                  variant="outline"
                  className="w-full"
                  onClick={() => {
                    setActiveBatchId(linkedBatch.id);
                    navigate('/pool-meter');
                  }}
                >
                  Open Live Pool Counter
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            ) : (
              <p className="text-xs text-charcoal-600">
                Historical batch completed ({order.dateLabel}).
              </p>
            )}
          </Card>

          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2">
              <MapPin className="w-4 h-4 text-brand-orange" />
              <h4 className="text-sm font-bold text-charcoal">Hostel Drop Hub &amp; Rider</h4>
            </div>
            <p className="text-sm font-bold text-charcoal">
              {order.hostelName} · {order.dropPointLabel}
            </p>
            <div className="flex items-center gap-2 text-xs text-charcoal-600">
              <Bike className="w-4 h-4 text-brand-orange" />
              <span>{order.riderName ?? 'Single-restaurant rider assigned at batch confirmation'}</span>
            </div>
            <div className="p-3 rounded-xl bg-warm-surface border border-warm-border flex items-center gap-2 text-xs font-semibold text-charcoal">
              <ShieldCheck className="w-4 h-4 text-savings shrink-0" />
              <span>Sandbox Payment Verified ({order.sandboxTxnId})</span>
              <CheckCircle2 className="w-4 h-4 text-savings ml-auto" />
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};
