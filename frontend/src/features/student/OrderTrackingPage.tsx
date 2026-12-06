import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bike,
  CheckCircle2,
  Clock,
  MapPin,
  PackageCheck,
  Phone,
  ShieldCheck,
  TrendingDown,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { OrderProgressTracker } from '../../components/orders/OrderProgressTracker';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { AsyncBoundary, EmptyState } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

export const OrderTrackingPage: React.FC = () => {
  const navigate = useNavigate();
  const { uiStateMode, setUiStateMode, orders, activeOrderId, setActiveOrderId } = useApp();

  const activeOrder = orders.find((o) => o.id === activeOrderId) ?? orders[0];

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Live Pooled Order Tracking"
          subtitle="Follow the 9-stage order lifecycle from Cart and batch confirmation through kitchen prep and delivery."
          action={
            <div className="flex items-center gap-2">
              {activeOrder && (
                <Button onClick={() => navigate(`/orders/${activeOrder.id}`)}>
                  Open Order Details
                </Button>
              )}
              <Button variant="outline" onClick={() => navigate('/restaurants')}>
                Order Another Meal
              </Button>
            </div>
          }
        />

        {activeOrder && (
          <Card className="p-4 sm:p-5">
            <OrderProgressTracker status={activeOrder.lifecycleStatus} />
          </Card>
        )}

        {!activeOrder ? (
          <EmptyState
            title="No active pooled orders"
            description="Join a backup meal batch to track live kitchen prep and hostel delivery."
            actionLabel="View Tonight's Batches"
            onAction={() => navigate('/tonight-batch')}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Timeline Column */}
            <div className="lg:col-span-7 space-y-4">
              {orders.length > 1 && (
                <div className="flex flex-wrap gap-2">
                  {orders.map((o) => (
                    <button
                      key={o.id}
                      onClick={() => setActiveOrderId(o.id)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-bold border cursor-pointer ${
                        o.id === activeOrder.id
                          ? 'bg-charcoal text-white border-charcoal'
                          : 'bg-white text-charcoal border-warm-border'
                      }`}
                    >
                      #{o.orderCode} · {o.restaurantName}
                    </button>
                  ))}
                </div>
              )}

              <Card className="p-5 sm:p-6 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-warm-border pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge tone="orange">Order #{activeOrder.orderCode}</Badge>
                      <Badge tone="green">{activeOrder.status.replace(/_/g, ' ').toUpperCase()}</Badge>
                    </div>
                    <h3 className="text-xl font-extrabold text-charcoal mt-2">
                      {activeOrder.restaurantName}
                    </h3>
                    <p className="text-xs text-charcoal-600">{activeOrder.dateLabel}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-charcoal-600 inline-flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-brand-orange" />
                      {activeOrder.status === 'delivered'
                        ? 'Delivered'
                        : `ETA ~${activeOrder.etaMins ?? 25} mins`}
                    </p>
                    <p className="text-sm font-extrabold text-savings mt-0.5">
                      Saved {formatINR(activeOrder.totalSavings)}
                    </p>
                  </div>
                </div>

                {/* 6-Stage Stepper */}
                <div className="space-y-4">
                  {activeOrder.timeline.map((step, index) => (
                    <div key={step.key} className="flex gap-3.5">
                      <div className="flex flex-col items-center">
                        <div
                          className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 border-2 ${
                            step.completed
                              ? 'bg-savings border-savings text-white'
                              : step.active
                                ? 'bg-brand-orange border-brand-orange text-white animate-pulse-soft'
                                : 'bg-white border-warm-border text-charcoal-400'
                          }`}
                        >
                          {step.completed ? (
                            <CheckCircle2 className="w-4 h-4" />
                          ) : (
                            <span className="text-xs font-bold">{index + 1}</span>
                          )}
                        </div>
                        {index < activeOrder.timeline.length - 1 && (
                          <div
                            className={`w-0.5 flex-1 min-h-[24px] mt-1 ${
                              step.completed ? 'bg-savings' : 'bg-warm-border'
                            }`}
                          />
                        )}
                      </div>
                      <div className="pb-3">
                        <div className="flex items-center gap-2">
                          <p
                            className={`text-sm font-bold ${
                              step.active ? 'text-brand-orange' : 'text-charcoal'
                            }`}
                          >
                            {step.label}
                          </p>
                          {step.timestampLabel && (
                            <span className="text-[11px] font-semibold text-charcoal-500">
                              {step.timestampLabel}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-charcoal-600 mt-0.5">{step.description}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>

            {/* Right: Rider, Drop PIN & Receipt */}
            <div className="lg:col-span-5 space-y-4">
              <Card className="p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="w-10 h-10 rounded-xl bg-brand-orange-soft text-brand-orange flex items-center justify-center">
                      <Bike className="w-5 h-5" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-charcoal-600">Pooled Delivery Partner</p>
                      <p className="text-sm font-extrabold text-charcoal">
                        {activeOrder.riderName ?? 'Assigning at Cutoff'}
                      </p>
                    </div>
                  </div>
                  {activeOrder.riderPhone && (
                    <Badge tone="neutral">
                      <Phone className="w-3 h-3" /> {activeOrder.riderPhone}
                    </Badge>
                  )}
                </div>

                <div className="p-3.5 rounded-xl bg-warm-surface border border-warm-border space-y-1.5">
                  <p className="text-xs font-bold text-charcoal-600 uppercase">Hostel Drop Hub</p>
                  <p className="text-sm font-bold text-charcoal flex items-center gap-1.5">
                    <MapPin className="w-4 h-4 text-brand-orange" />
                    {activeOrder.hostelName} · {activeOrder.dropPointLabel}
                  </p>
                  <p className="text-xs font-semibold text-charcoal-700 inline-flex items-center gap-1.5 pt-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-savings" />
                    Collection PIN: <span className="font-extrabold text-charcoal">4819</span>
                  </p>
                </div>
              </Card>

              <Card className="p-5 space-y-3">
                <div className="flex items-center gap-2">
                  <PackageCheck className="w-4 h-4 text-brand-orange" />
                  <h4 className="text-sm font-bold text-charcoal">Order Receipt</h4>
                </div>
                <div className="space-y-1.5 text-xs">
                  {activeOrder.items.map((item) => (
                    <div key={item.dishName} className="flex justify-between">
                      <span className="text-charcoal-700 font-medium">
                        {item.quantity}x {item.dishName}
                      </span>
                      <span className="font-bold text-charcoal">
                        {formatINR(item.unitPrice * item.quantity)}
                      </span>
                    </div>
                  ))}
                  <div className="border-t border-warm-border pt-2 flex justify-between">
                    <span className="text-charcoal-600">Pooled Delivery Fee</span>
                    <span className="font-bold text-savings">
                      {formatINR(activeOrder.deliveryFeePaid)}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm font-extrabold text-charcoal pt-1">
                    <span>Total Paid ({activeOrder.paymentMethod})</span>
                    <span>{formatINR(activeOrder.totalPaid)}</span>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-savings-light border border-savings-border flex items-center gap-2 text-xs font-bold text-savings">
                  <TrendingDown className="w-4 h-4 shrink-0" />
                  Saved {formatINR(activeOrder.totalSavings)} compared to solo ordering.
                </div>
              </Card>
            </div>
          </div>
        )}
      </AsyncBoundary>
    </div>
  );
};
