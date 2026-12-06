import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  CalendarDays,
  Crown,
  Flame,
  MapPin,
  Sparkles,
  TrendingDown,
  Users,
  X,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { DeliveryFeeMeter, MenuMealCardView } from '../../components/ui/PoolComponents';
import { Badge, Button, Card, SectionHeader, StatCard } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';
import type { MessMealCard } from '../../types';

export const StudentDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    selectedHostel,
    weeklyMenu,
    batches,
    simulateBatchJoin,
    activePassId,
    orders,
  } = useApp();

  const [inspectedMeal, setInspectedMeal] = useState<MessMealCard | null>(null);

  const todayMeals = weeklyMenu.filter((m) => m.isToday);
  const tonightBatch = batches[0];
  const totalSaved = orders.reduce((sum, o) => sum + o.totalSavings, 0);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        {/* Top Greeting & High-Risk Alert Banner */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold text-charcoal-600">
              <MapPin className="w-3.5 h-3.5 text-brand-orange" />
              <span>{selectedHostel.name}</span>
              <span>·</span>
              <span>Wednesday, Dec 2</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-charcoal tracking-tight mt-1">
              Today&apos;s Mess Menu &amp; Backup Pools
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button variant="outline" onClick={() => navigate('/weekly-menu')}>
              <CalendarDays className="w-4 h-4" />
              Weekly Calendar
            </Button>
            <Button variant="outline" onClick={() => navigate('/assistant')}>
              <Bot className="w-4 h-4 text-brand-orange" />
              Ask AI Food Assistant
            </Button>
            <Button onClick={() => navigate('/tonight-batch')}>
              <Flame className="w-4 h-4" />
              Tonight&apos;s Backup Batch
            </Button>
          </div>
        </div>

        {/* Predictive Skip Alert Hero Card */}
        <Card className="p-5 sm:p-6 bg-gradient-to-r from-charcoal via-charcoal-800 to-charcoal text-white border-none shadow-elevated">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-7 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="orange">AI Skip-Risk Alert · Dinner</Badge>
                <span className="text-xs font-semibold text-stone-300">
                  78% predicted skip rate · Recommended batch open: 5:45 PM
                </span>
              </div>
              <h2 className="text-xl sm:text-2xl font-extrabold leading-snug">
                Tonight&apos;s dinner is <span className="text-brand-orange">Lauki Chana Dal &amp; Cabbage Matar</span>. Backup pools are open!
              </h2>
              <p className="text-sm text-stone-300">
                {batches.length} nearby partner restaurants are accepting pooled orders for{' '}
                {selectedHostel.code}. Current lowest pooled delivery fee:{' '}
                <span className="text-emerald-400 font-bold">₹5</span> (vs ₹52 solo).
              </p>
              <div className="flex flex-wrap gap-2.5 pt-1">
                <Button onClick={() => navigate('/tonight-batch')}>
                  Browse Open Batches
                  <ArrowRight className="w-4 h-4" />
                </Button>
                <Button
                  variant="outline"
                  className="bg-charcoal-700 border-stone-600 text-white hover:bg-charcoal-600"
                  onClick={() => navigate('/skip-risk')}
                >
                  Inspect AI Risk Factors
                </Button>
              </div>
            </div>

            <div className="lg:col-span-5 bg-white text-charcoal rounded-2xl p-4">
              <p className="text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-2">
                Hottest Pool Right Now · Deccan Handi
              </p>
              <DeliveryFeeMeter
                batch={tonightBatch}
                onSimulateJoin={simulateBatchJoin}
                showTierSteps={false}
              />
            </div>
          </div>
        </Card>

        {/* Quick KPI Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            label="Your Pooled Savings"
            value={formatINR(totalSaved + 240)}
            sublabel="Saved across 7 hostel pools this month"
            icon={<TrendingDown className="w-5 h-5" />}
            accent="green"
          />
          <StatCard
            label="Open Dinner Batches"
            value={`${batches.filter((b) => b.status === 'open').length}`}
            sublabel="Delivering 8:45 PM – 9:15 PM"
            icon={<Flame className="w-5 h-5" />}
            accent="orange"
          />
          <StatCard
            label="Students Pooling Tonight"
            value={`${batches.reduce((s, b) => s + b.currentOrderCount, 0)}`}
            sublabel={`Across ${selectedHostel.code} drop points`}
            icon={<Users className="w-5 h-5" />}
            accent="charcoal"
          />
          <StatCard
            label="Rescue Pass Status"
            value={activePassId === 'plan-free' ? 'Free Tier' : 'Pro Active'}
            sublabel={activePassId === 'plan-free' ? 'Upgrade for ₹0 fees on 10+ pools' : '₹0 fee unlocked on 10+ pools'}
            icon={<Crown className="w-5 h-5" />}
            accent={activePassId === 'plan-free' ? 'orange' : 'green'}
          />
        </div>

        {/* Today's Mess Menu Grid */}
        <section>
          <SectionHeader
            title="Today's Mess Schedule"
            subtitle="AI skip-risk indicators help you decide ahead of peak ordering slots. Click any card for full signal breakdown."
            action={
              <Button size="sm" variant="outline" onClick={() => navigate('/skip-risk')}>
                <Sparkles className="w-3.5 h-3.5 text-brand-orange" />
                View All Risk Cards
              </Button>
            }
          />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {todayMeals.map((meal) => (
              <MenuMealCardView
                key={meal.id}
                meal={meal}
                onInspectRisk={(m) => setInspectedMeal(m)}
                onOpenBackup={() => navigate('/tonight-batch')}
              />
            ))}
          </div>
        </section>

        {/* Meal Risk Inspection Modal */}
        {inspectedMeal && (
          <div className="fixed inset-0 z-50 bg-charcoal/50 backdrop-blur-xs flex items-center justify-center p-4">
            <Card className="max-w-lg w-full p-6 space-y-4 animate-fade-up">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <Badge tone="orange">AI Skip-Risk Breakdown</Badge>
                  <h3 className="text-xl font-extrabold text-charcoal mt-2">
                    {inspectedMeal.dayLabel} · {inspectedMeal.slot.toUpperCase()}
                  </h3>
                  <p className="text-xs text-charcoal-600">{inspectedMeal.timeWindow}</p>
                </div>
                <button
                  onClick={() => setInspectedMeal(null)}
                  className="p-1.5 rounded-xl hover:bg-warm-surface cursor-pointer"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="p-3.5 rounded-xl bg-warm-surface border border-warm-border">
                <p className="text-xs font-bold uppercase text-charcoal-600 mb-1.5">Extracted Dishes</p>
                <p className="text-sm font-semibold text-charcoal">{inspectedMeal.dishes.join(' · ')}</p>
              </div>

              <div className="space-y-2">
                <p className="text-xs font-bold uppercase text-charcoal-600">
                  Model Feature Contributions ({Math.round(inspectedMeal.skipProbability * 100)}% Skip Risk)
                </p>
                {inspectedMeal.topFactors.map((f) => (
                  <div
                    key={f.label}
                    className="flex items-center justify-between p-2.5 rounded-xl border border-warm-border text-xs font-semibold"
                  >
                    <span className="text-charcoal">{f.label}</span>
                    <span className={f.direction === 'up' ? 'text-red-600' : 'text-savings'}>
                      {f.direction === 'up' ? `+${f.impactPercent}% skip` : `-${f.impactPercent}% skip`}
                    </span>
                  </div>
                ))}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" onClick={() => setInspectedMeal(null)}>
                  Close
                </Button>
                <Button
                  onClick={() => {
                    setInspectedMeal(null);
                    navigate('/tonight-batch');
                  }}
                >
                  View Backup Meal Batches
                </Button>
              </div>
            </Card>
          </div>
        )}
      </AsyncBoundary>
    </div>
  );
};
