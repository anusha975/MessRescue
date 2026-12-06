import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  CalendarPlus,
  CheckCircle2,
  FileUp,
  Flame,
  Sparkles,
  Users,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader, StatCard } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { DEMO_SKIP_TREND_SERIES } from '../../lib/demoData';

export const HostelRepDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    selectedHostel,
    menuDrafts,
    verifyAndSaveMenuDraft,
    campusEvents,
    addCampusEvent,
    restaurants,
    openBackupBatchForMeal,
  } = useApp();

  const draft = menuDrafts[0];
  const [editableRows, setEditableRows] = useState(draft.rows);
  const [eventTitle, setEventTitle] = useState('');
  const [eventDate, setEventDate] = useState('Dec 6 (Sun)');
  const [eventType, setEventType] = useState<'exam' | 'holiday' | 'fest'>('fest');
  const [selectedRestId, setSelectedRestId] = useState(restaurants[0].id);

  const handleDishChange = (rowId: string, nextVal: string) => {
    setEditableRows((prev) =>
      prev.map((r) => (r.id === rowId ? { ...r, dishesText: nextVal, edited: true } : r))
    );
  };

  const handleAddEvent = (e: React.FormEvent) => {
    e.preventDefault();
    if (!eventTitle.trim()) return;
    addCampusEvent({
      title: eventTitle.trim(),
      dateLabel: eventDate,
      type: eventType,
      impactPercent: eventType === 'exam' ? 25 : 18,
    });
    setEventTitle('');
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Hostel Representative Console"
          subtitle={`Manage Vision AI menu extraction, campus events, and backup batch approvals for ${selectedHostel.name}.`}
          action={
            <Button onClick={() => navigate('/menu-verification')}>
              <FileUp className="w-4 h-4" />
              Upload &amp; Verify Menu (JPG/PNG/PDF)
            </Button>
          }
        />

        {/* KPI Row */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <StatCard
            label="Hostel Capacity"
            value={`${selectedHostel.studentCapacity}`}
            sublabel="Registered mess diners"
            icon={<Users className="w-5 h-5" />}
            accent="charcoal"
          />
          <StatCard
            label="Tonight Predicted Skips"
            value={`${Math.round(selectedHostel.studentCapacity * 0.78)}`}
            sublabel={`78% risk on Lauki Chana Dal dinner (${selectedHostel.studentCapacity} students)`}
            icon={<Flame className="w-5 h-5" />}
            accent="orange"
          />
          <StatCard
            label="AI Extraction Confidence"
            value={`${Math.round(draft.avgConfidence * 100)}%`}
            sublabel={draft.status === 'verified' ? 'Verified & published' : 'Awaiting Rep review'}
            icon={<Sparkles className="w-5 h-5" />}
            accent="green"
          />
        </div>

        {/* AI Menu Verification + Quick Batch Trigger */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <Card className="lg:col-span-8 p-5 sm:p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <Badge tone={draft.status === 'verified' ? 'green' : 'amber'}>
                    {draft.status === 'verified' ? 'Verified & Published' : 'Draft · Review Required'}
                  </Badge>
                  <span className="text-xs font-semibold text-charcoal-600">{draft.fileName}</span>
                </div>
                <h3 className="text-lg font-extrabold text-charcoal mt-1.5">
                  Vision AI Weekly Menu Verification
                </h3>
              </div>
              <Button
                variant="savings"
                onClick={() => verifyAndSaveMenuDraft(draft.id, editableRows)}
              >
                <CheckCircle2 className="w-4 h-4" />
                Verify &amp; Publish Menu
              </Button>
            </div>

            <div className="space-y-3">
              {editableRows.map((row) => (
                <div
                  key={row.id}
                  className="p-3.5 rounded-xl bg-warm-surface border border-warm-border space-y-2"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-extrabold text-charcoal">
                      {row.dayLabel} · {row.slot.toUpperCase()}
                    </span>
                    <div className="flex items-center gap-2">
                      {row.edited && <Badge tone="orange">Edited</Badge>}
                      <span className="font-semibold text-charcoal-600">
                        AI Confidence {Math.round(row.confidence * 100)}%
                      </span>
                    </div>
                  </div>
                  <input
                    type="text"
                    value={row.dishesText}
                    onChange={(e) => handleDishChange(row.id, e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-white border border-warm-border text-sm font-medium text-charcoal focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
                  />
                </div>
              ))}
            </div>
          </Card>

          {/* Right Column: Launch Backup Batch + Campus Events */}
          <div className="lg:col-span-4 space-y-5">
            <Card className="p-5 space-y-4">
              <h3 className="text-base font-bold text-charcoal">Open Backup Batch Manually</h3>
              <p className="text-xs text-charcoal-600">
                Pre-open a restaurant pool for your hostel if you expect high mess skips.
              </p>
              <select
                value={selectedRestId}
                onChange={(e) => setSelectedRestId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-semibold"
              >
                {restaurants.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} (Min {r.minBatchSize})
                  </option>
                ))}
              </select>
              <Button
                className="w-full"
                onClick={() => openBackupBatchForMeal(selectedRestId, 'dinner')}
              >
                <Flame className="w-4 h-4" />
                Launch Tonight Dinner Pool
              </Button>
            </Card>

            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-2">
                <CalendarPlus className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">Campus Calendar Events</h3>
              </div>
              <form onSubmit={handleAddEvent} className="space-y-2.5">
                <input
                  type="text"
                  value={eventTitle}
                  onChange={(e) => setEventTitle(e.target.value)}
                  placeholder="e.g., Cultural Fest Night 1"
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
                />
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={eventDate}
                    onChange={(e) => setEventDate(e.target.value)}
                    className="flex-1 px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
                  />
                  <select
                    value={eventType}
                    onChange={(e) => setEventType(e.target.value as 'exam' | 'holiday' | 'fest')}
                    className="px-2.5 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-semibold"
                  >
                    <option value="exam">Exam</option>
                    <option value="fest">Fest</option>
                    <option value="holiday">Holiday</option>
                  </select>
                </div>
                <Button size="sm" variant="secondary" className="w-full" type="submit">
                  Add Event Signal
                </Button>
              </form>

              <div className="space-y-2 pt-1">
                {campusEvents.map((ev) => (
                  <div
                    key={ev.id}
                    className="p-2.5 rounded-xl bg-warm-surface border border-warm-border flex items-center justify-between gap-2 text-xs"
                  >
                    <div>
                      <p className="font-bold text-charcoal">{ev.title}</p>
                      <p className="text-charcoal-600">{ev.dateLabel}</p>
                    </div>
                    <Badge tone="orange">+{ev.impactPercent}% skip</Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>

        {/* Skip Forecast Chart */}
        <Card className="p-5 sm:p-6">
          <h3 className="text-base font-bold text-charcoal mb-1">
            Weekly Mess Skip Forecast vs. Pooled Backup Capture
          </h3>
          <p className="text-xs text-charcoal-600 mb-4">
            Helps hostel mess contractors plan food quantities and prevent kitchen waste.
          </p>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={DEMO_SKIP_TREND_SERIES}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#57534E' }} />
                <YAxis tick={{ fontSize: 12, fill: '#57534E' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="predictedSkips"
                  name="Predicted Skips"
                  stroke="#E85D04"
                  fill="#FFF3EB"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="pooledOrders"
                  name="Captured in Pooled Batches"
                  stroke="#15803D"
                  fill="#DCFCE7"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </AsyncBoundary>
    </div>
  );
};
