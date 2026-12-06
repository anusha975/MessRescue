import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarDays, Filter, Sparkles } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { MenuMealCardView } from '../../components/ui/PoolComponents';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import { AsyncBoundary, EmptyState } from '../../components/ui/StateViews';
import type { SkipRiskLevel } from '../../types';

const DAYS = ['All Week', 'Mon', 'Tue', 'Wed (Today)', 'Thu', 'Fri', 'Sat', 'Sun'];

export const WeeklyMenuCalendarPage: React.FC = () => {
  const navigate = useNavigate();
  const { uiStateMode, setUiStateMode, weeklyMenu, selectedHostel } = useApp();

  const [selectedDayIdx, setSelectedDayIdx] = useState<number>(-1); // -1 = all week
  const [riskFilter, setRiskFilter] = useState<'all' | SkipRiskLevel>('all');

  const filteredMeals = weeklyMenu.filter((m) => {
    const dayOk = selectedDayIdx === -1 || m.dayIndex === selectedDayIdx;
    const riskOk = riskFilter === 'all' || m.riskLevel === riskFilter;
    return dayOk && riskOk;
  });

  const highRiskCount = weeklyMenu.filter((m) => m.riskLevel === 'high').length;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Weekly Mess Menu Calendar"
          subtitle={`AI-extracted & Hostel Rep verified schedule for ${selectedHostel.name}.`}
          action={
            <div className="flex items-center gap-2">
              <Badge tone="red">{highRiskCount} High-Skip Meals This Week</Badge>
              <Button size="sm" variant="outline" onClick={() => navigate('/skip-risk')}>
                <Sparkles className="w-3.5 h-3.5 text-brand-orange" />
                Skip-Risk Analytics
              </Button>
            </div>
          }
        />

        {/* Day Pills & Risk Filter */}
        <Card className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0">
            <CalendarDays className="w-4 h-4 text-brand-orange shrink-0 mr-1" />
            {DAYS.map((day, i) => {
              const idx = i - 1;
              const active = selectedDayIdx === idx;
              return (
                <button
                  key={day}
                  onClick={() => setSelectedDayIdx(idx)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold whitespace-nowrap transition-colors cursor-pointer ${
                    active
                      ? 'bg-charcoal text-white'
                      : 'bg-warm-surface text-charcoal-700 hover:bg-warm-border/60'
                  }`}
                >
                  {day}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <Filter className="w-3.5 h-3.5 text-charcoal-600" />
            {(['all', 'high', 'medium', 'low'] as const).map((r) => (
              <button
                key={r}
                onClick={() => setRiskFilter(r)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold capitalize border cursor-pointer ${
                  riskFilter === r
                    ? 'bg-brand-orange text-white border-brand-orange'
                    : 'bg-white text-charcoal-700 border-warm-border hover:bg-warm-surface'
                }`}
              >
                {r === 'all' ? 'All Risk' : `${r} Risk`}
              </button>
            ))}
          </div>
        </Card>

        {filteredMeals.length === 0 ? (
          <EmptyState
            title="No meals match this filter"
            description="No mess slots match your selected day and skip-risk threshold."
            actionLabel="Show Full Week"
            onAction={() => {
              setSelectedDayIdx(-1);
              setRiskFilter('all');
            }}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredMeals.map((meal) => (
              <div key={meal.id} className="space-y-1.5">
                <div className="flex items-center justify-between px-1">
                  <span className="text-xs font-extrabold text-charcoal">
                    {meal.dayLabel}, {meal.dateLabel}
                  </span>
                  {meal.isToday && <Badge tone="orange">Today</Badge>}
                </div>
                <MenuMealCardView
                  meal={meal}
                  onOpenBackup={() => navigate('/tonight-batch')}
                  onInspectRisk={() => navigate('/skip-risk')}
                />
              </div>
            ))}
          </div>
        )}
      </AsyncBoundary>
    </div>
  );
};
