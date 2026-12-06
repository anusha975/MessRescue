import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowRight, BrainCircuit, Sparkles } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { SkipRiskEnginePanel } from '../../components/ml/SkipRiskEnginePanel';
import { MenuMealCardView } from '../../components/ui/PoolComponents';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { DEMO_SKIP_TREND_SERIES } from '../../lib/demoData';

export const SkipRiskCardsPage: React.FC = () => {
  const navigate = useNavigate();
  const { uiStateMode, setUiStateMode, weeklyMenu } = useApp();

  const sortedByRisk = [...weeklyMenu].sort((a, b) => b.skipProbability - a.skipProbability);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="AI Skip-Risk Menu Cards & Signals"
          subtitle="Explainable ML predictions ranking meals most likely to trigger solo food-delivery spikes."
          action={
            <Button onClick={() => navigate('/tonight-batch')}>
              Open Rescue Batches
              <ArrowRight className="w-4 h-4" />
            </Button>
          }
        />

        {/* Prediction Trend Chart */}
        <Card className="p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <div className="flex items-center gap-2">
                <BrainCircuit className="w-5 h-5 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">
                  Predicted Skips vs. Actual Skips &amp; Pooled Capture (Demo Week)
                </h3>
              </div>
              <p className="text-xs text-charcoal-600 mt-0.5">
                Model calibration tracks predicted skips against mess headcount + captured backup batch orders.
              </p>
            </div>
            <Badge tone="green">91.4% Weekly Calibration</Badge>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={DEMO_SKIP_TREND_SERIES}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#57534E' }} />
                <YAxis tick={{ fontSize: 12, fill: '#57534E' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="predictedSkips" name="Predicted Skips" fill="#E85D04" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actualSkips" name="Actual Skips" fill="#1C1917" radius={[6, 6, 0, 0]} />
                <Bar dataKey="pooledOrders" name="Pooled Batch Orders" fill="#15803D" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* Ranked Risk Cards with Full Factor Chips */}
        <section className="space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-brand-orange" />
            <h3 className="text-lg font-extrabold text-charcoal">
              Meals Ranked by Skip Probability
            </h3>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sortedByRisk.slice(0, 9).map((meal) => (
              <div key={meal.id} className="space-y-2">
                <MenuMealCardView
                  meal={meal}
                  onOpenBackup={() => navigate('/tonight-batch')}
                />
                <div className="px-2 flex flex-wrap gap-1.5">
                  {meal.topFactors.map((f) => (
                    <span
                      key={f.label}
                      className="text-[11px] font-semibold px-2 py-0.5 rounded-md bg-white border border-warm-border text-charcoal-700"
                    >
                      {f.label} ({f.direction === 'up' ? `+${f.impactPercent}%` : `-${f.impactPercent}%`})
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Live Predictor & Prediction History */}
        <SkipRiskEnginePanel isAdmin={false} />
      </AsyncBoundary>
    </div>
  );
};
