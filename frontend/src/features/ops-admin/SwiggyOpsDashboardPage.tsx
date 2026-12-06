import React, { useEffect, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  Bike,
  Building2,
  ChefHat,
  Clock,
  Download,
  Filter,
  FlaskConical,
  IndianRupee,
  Layers,
  Plus,
  Repeat,
  TrendingDown,
  Users,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { CampusCorridorMap } from '../../components/maps/CampusCorridorMap';
import { SkipRiskEnginePanel } from '../../components/ml/SkipRiskEnginePanel';
import { AdminRetentionConfigCard } from '../../components/retention/AdminRetentionConfigCard';
import { Badge, Button, Card, SectionHeader, StatCard } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';
const ANALYTICS_BASE = API_BASE.replace(/\/api\/v1\/?$/, '/api/analytics');

interface OpsDashboardPayload {
  contains_demo_data: boolean;
  data_source_note: string;
  overview: {
    total_active_hostels: number;
    registered_students: number;
    total_pooled_orders: number;
    active_batches: number;
    avg_batch_fill_rate_pct: number;
    delivery_cost_per_order: number;
  };
  demand_forecasting: {
    is_forecast_label: string;
    by_hostel: { hostel_id: string; hostel_name: string; predicted_demand: number; observed_orders: number }[];
    by_meal: { meal_slot: string; predicted_demand: number; observed_orders: number; avg_skip_probability: number }[];
    peak_ordering_hours: { hour_label: string; order_count: number }[];
    weekly_trends: { day_label: string; predicted_demand: number; actual_orders: number }[];
    high_skip_risk_meals: { meal: string; hostel_id: string; skip_probability: number; predicted_demand: number; recommendation: string }[];
  };
  batch_analytics: {
    open_batches: number;
    completed_batches: number;
    failed_batches: number;
    avg_pool_fill_time_mins: number;
    avg_orders_per_batch: number;
  };
  restaurant_analytics: {
    partners: {
      restaurant_id: string;
      restaurant_name: string;
      avg_prep_time_mins: number;
      order_volume: number;
      cancelled_orders: number;
      cancellation_rate_pct: number;
      batch_completion_rate_pct: number;
    }[];
  };
  financial_analytics: {
    solo_delivery_cost_total: number;
    pooled_delivery_cost_total: number;
    student_savings_total: number;
    subsidy_expenditure_total: number;
    pass_conversion_pct: number;
    repeat_order_rate_pct: number;
  };
  pilot_performance: {
    test_cohort: { cohort: string; hostels_count: number; total_orders: number; cost_per_delivery: number };
    control_cohort: { cohort: string; hostels_count: number; total_orders: number; cost_per_delivery: number };
    incremental_orders: number;
    cost_reduction_per_delivery: number;
    four_week_retention: { week: string; test_retention_pct: number; control_retention_pct: number }[];
  };
}

export const SwiggyOpsDashboardPage: React.FC = () => {
  const {
    uiStateMode,
    setUiStateMode,
    batches,
    restaurants,
    hostels,
    advanceBatchStatus,
    openBackupBatchForMeal,
    showToast,
  } = useApp();
  const { accessToken } = useAuth();

  const [dateFrom, setDateFrom] = useState('2026-11-05');
  const [dateTo, setDateTo] = useState('2026-12-03');
  const [hostelFilter, setHostelFilter] = useState<string>('all');
  const [restaurantFilter, setRestaurantFilter] = useState<string>('all');
  const [activeTab, setActiveTab] = useState<
    'all' | 'overview' | 'demand' | 'batches' | 'restaurants' | 'financial' | 'pilot'
  >('all');
  const [liveApiData, setLiveApiData] = useState<OpsDashboardPayload | null>(null);

  useEffect(() => {
    let active = true;
    if (!accessToken) {
      setLiveApiData(null);
      return;
    }
    const params = new URLSearchParams();
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo) params.set('date_to', dateTo);
    if (hostelFilter !== 'all') params.set('hostel_id', hostelFilter);
    if (restaurantFilter !== 'all') params.set('restaurant_id', restaurantFilter);

    fetch(`${ANALYTICS_BASE}/ops-dashboard?${params.toString()}`, {
      headers: { Authorization: `Bearer ${accessToken}` },
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (active && data) setLiveApiData(data);
      })
      .catch(() => {
        if (active) setLiveApiData(null);
      });

    return () => {
      active = false;
    };
  }, [accessToken, dateFrom, dateTo, hostelFilter, restaurantFilter]);

  // Fallback mirror computed cleanly from demo dataset records (respecting filters!)
  const fallbackData: OpsDashboardPayload = useMemo(() => {
    const filteredHostels = hostels.filter((h) => hostelFilter === 'all' || h.id === hostelFilter);
    const filteredRestaurants = restaurants.filter(
      (r) => restaurantFilter === 'all' || r.id === restaurantFilter
    );
    const filteredBatches = batches.filter(
      (b) =>
        (hostelFilter === 'all' || b.hostelId === hostelFilter) &&
        (restaurantFilter === 'all' || b.restaurantId === restaurantFilter)
    );

    const pooledOrdersCount = filteredBatches.reduce((s, b) => s + b.currentOrderCount, 0) + 218;
    const totalStudents = filteredHostels.reduce((s, h) => s + h.studentCapacity, 0);
    const activeBatchesCount = filteredBatches.filter((b) => b.status === 'open').length;
    const avgFillPct =
      filteredBatches.length > 0
        ? Number(
            (
              filteredBatches.reduce(
                (s, b) => s + Math.min(100, (b.currentOrderCount / 20) * 100),
                0
              ) / filteredBatches.length
            ).toFixed(1)
          )
        : 0;
    const avgFee =
      filteredBatches.length > 0
        ? Number(
            (
              filteredBatches.reduce((s, b) => s + b.currentFeePerOrder, 0) / filteredBatches.length
            ).toFixed(2)
          )
        : 12;

    const soloCostTotal = pooledOrdersCount * 48;
    const pooledCostTotal = Math.round(pooledOrdersCount * avgFee);

    return {
      contains_demo_data: true,
      data_source_note:
        'Demo Analytics Dataset (is_demo=true). Connect PostgreSQL/FastAPI to query live database aggregations.',
      overview: {
        total_active_hostels: filteredHostels.length,
        registered_students: totalStudents,
        total_pooled_orders: pooledOrdersCount,
        active_batches: activeBatchesCount,
        avg_batch_fill_rate_pct: avgFillPct,
        delivery_cost_per_order: avgFee,
      },
      demand_forecasting: {
        is_forecast_label: 'Forecasts (ML predicted) are visually separated from Observed Orders.',
        by_hostel: filteredHostels.map((h, i) => ({
          hostel_id: h.id,
          hostel_name: h.code,
          predicted_demand: 145 - i * 28,
          observed_orders: 122 - i * 24,
        })),
        by_meal: [
          { meal_slot: 'Breakfast', predicted_demand: 48, observed_orders: 41, avg_skip_probability: 0.21 },
          { meal_slot: 'Lunch', predicted_demand: 112, observed_orders: 98, avg_skip_probability: 0.46 },
          { meal_slot: 'Evening Snacks', predicted_demand: 86, observed_orders: 74, avg_skip_probability: 0.52 },
          { meal_slot: 'Dinner', predicted_demand: 194, observed_orders: 169, avg_skip_probability: 0.78 },
        ],
        peak_ordering_hours: [
          { hour_label: '6:00 PM', order_count: 24 },
          { hour_label: '7:00 PM', order_count: 68 },
          { hour_label: '8:00 PM', order_count: 142 },
          { hour_label: '9:00 PM', order_count: 54 },
        ],
        weekly_trends: [
          { day_label: 'Mon', predicted_demand: 152, actual_orders: 138 },
          { day_label: 'Tue', predicted_demand: 96, actual_orders: 88 },
          { day_label: 'Wed', predicted_demand: 194, actual_orders: 176 },
          { day_label: 'Thu', predicted_demand: 124, actual_orders: 115 },
          { day_label: 'Fri', predicted_demand: 178, actual_orders: 164 },
          { day_label: 'Sat', predicted_demand: 136, actual_orders: 121 },
          { day_label: 'Sun', predicted_demand: 60, actual_orders: 52 },
        ],
        high_skip_risk_meals: [
          { meal: 'Wednesday Dinner (Lauki Chana Dal)', hostel_id: 'hostel-nilgiri', skip_probability: 0.78, predicted_demand: 194, recommendation: 'Open backup meal batch' },
          { meal: 'Friday Lunch (Soyabean & Turai)', hostel_id: 'hostel-nilgiri', skip_probability: 0.72, predicted_demand: 178, recommendation: 'Open backup meal batch' },
          { meal: 'Monday Dinner (Tinda Masala)', hostel_id: 'hostel-sahyadri', skip_probability: 0.64, predicted_demand: 152, recommendation: 'Open backup meal batch' },
        ],
      },
      batch_analytics: {
        open_batches: activeBatchesCount,
        completed_batches: 18,
        failed_batches: 2,
        avg_pool_fill_time_mins: 24.5,
        avg_orders_per_batch: 15.8,
      },
      restaurant_analytics: {
        partners: filteredRestaurants.map((r, idx) => ({
          restaurant_id: r.id,
          restaurant_name: r.name,
          avg_prep_time_mins: r.avgPrepMins,
          order_volume: 94 - idx * 18,
          cancelled_orders: 2 + idx,
          cancellation_rate_pct: Number((((2 + idx) / (94 - idx * 18)) * 100).toFixed(1)),
          batch_completion_rate_pct: 94.5 - idx * 1.8,
        })),
      },
      financial_analytics: {
        solo_delivery_cost_total: soloCostTotal,
        pooled_delivery_cost_total: pooledCostTotal,
        student_savings_total: soloCostTotal - pooledCostTotal,
        subsidy_expenditure_total: 1420,
        pass_conversion_pct: 31.4,
        repeat_order_rate_pct: 68.2,
      },
      pilot_performance: {
        test_cohort: { cohort: 'test', hostels_count: 2, total_orders: 269, cost_per_delivery: 12.5 },
        control_cohort: { cohort: 'control', hostels_count: 1, total_orders: 142, cost_per_delivery: 48.0 },
        incremental_orders: 127,
        cost_reduction_per_delivery: 35.5,
        four_week_retention: [
          { week: 'Week 1', test_retention_pct: 74.0, control_retention_pct: 52.0 },
          { week: 'Week 2', test_retention_pct: 68.5, control_retention_pct: 41.0 },
          { week: 'Week 3', test_retention_pct: 64.0, control_retention_pct: 33.5 },
          { week: 'Week 4', test_retention_pct: 61.2, control_retention_pct: 28.0 },
        ],
      },
    };
  }, [hostels, restaurants, batches, hostelFilter, restaurantFilter]);

  const data = liveApiData ?? fallbackData;

  const handleDownloadCsv = async () => {
    if (accessToken && liveApiData) {
      const params = new URLSearchParams();
      if (dateFrom) params.set('date_from', dateFrom);
      if (dateTo) params.set('date_to', dateTo);
      if (hostelFilter !== 'all') params.set('hostel_id', hostelFilter);
      if (restaurantFilter !== 'all') params.set('restaurant_id', restaurantFilter);
      const resp = await fetch(`${ANALYTICS_BASE}/export-csv?${params.toString()}`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      });
      if (resp.ok) {
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'mess_rescue_ops_report.csv';
        a.click();
        URL.revokeObjectURL(url);
        showToast('Downloaded live DB CSV operations report.');
        return;
      }
    }

    const rows = [
      ['Section', 'Metric', 'Type', 'Value'],
      ['Overview', 'Total Active Hostels', 'Actual', String(data.overview.total_active_hostels)],
      ['Overview', 'Registered Students', 'Actual', String(data.overview.registered_students)],
      ['Overview', 'Total Pooled Orders', 'Actual', String(data.overview.total_pooled_orders)],
      ['Overview', 'Active Batches', 'Actual', String(data.overview.active_batches)],
      ['Overview', 'Avg Batch Fill Rate (%)', 'Actual', String(data.overview.avg_batch_fill_rate_pct)],
      ['Overview', 'Delivery Cost Per Order (INR)', 'Actual', String(data.overview.delivery_cost_per_order)],
      ['Batch Analytics', 'Completed / Failed Batches', 'Actual', `${data.batch_analytics.completed_batches} / ${data.batch_analytics.failed_batches}`],
      ['Financial', 'Solo vs Pooled Delivery Total (INR)', 'Actual', `${data.financial_analytics.solo_delivery_cost_total} vs ${data.financial_analytics.pooled_delivery_cost_total}`],
      ['Financial', 'Student Savings (INR)', 'Actual', String(data.financial_analytics.student_savings_total)],
      ['Financial', 'Pass Conversion / Repeat Rate', 'Actual', `${data.financial_analytics.pass_conversion_pct}% / ${data.financial_analytics.repeat_order_rate_pct}%`],
      ['Pilot', 'Test vs Control Cost Per Delivery (INR)', 'Pilot', `${data.pilot_performance.test_cohort.cost_per_delivery} vs ${data.pilot_performance.control_cohort.cost_per_delivery}`],
      ['Pilot', 'Incremental Orders (Test - Control)', 'Pilot', String(data.pilot_performance.incremental_orders)],
    ];
    const csvContent = rows.map((r) => r.map((v) => `"${v}"`).join(',')).join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'mess_rescue_ops_report.csv';
    a.click();
    URL.revokeObjectURL(url);
    showToast('Downloaded Mess Rescue Ops CSV report.');
  };

  const showSection = (key: typeof activeTab) => activeTab === 'all' || activeTab === key;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Swiggy Campus Operations & Business Analytics"
          subtitle={data.data_source_note}
          action={
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" onClick={handleDownloadCsv}>
                <Download className="w-4 h-4" />
                Download CSV Report
              </Button>
              <Button onClick={() => openBackupBatchForMeal(restaurants[1].id, 'dinner')}>
                <Plus className="w-4 h-4" />
                Trigger Emergency Pool
              </Button>
            </div>
          }
        />

        {/* Global Filters & Section Tabs */}
        <Card className="p-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                Date From
              </label>
              <input
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                Date To
              </label>
              <input
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                Hostel Filter
              </label>
              <select
                value={hostelFilter}
                onChange={(e) => setHostelFilter(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
              >
                <option value="all">All Campus Hostels</option>
                {hostels.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                Restaurant Partner Filter
              </label>
              <select
                value={restaurantFilter}
                onChange={(e) => setRestaurantFilter(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
              >
                <option value="all">All Restaurant Partners</option>
                {restaurants.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-1.5 overflow-x-auto pt-1 border-t border-warm-border/70">
            <Filter className="w-3.5 h-3.5 text-brand-orange shrink-0 mr-1" />
            {(
              [
                ['all', 'All 6 Sections'],
                ['overview', '1. Overview'],
                ['demand', '2. Demand Forecasting'],
                ['batches', '3. Batch Analytics'],
                ['restaurants', '4. Restaurants'],
                ['financial', '5. Financial'],
                ['pilot', '6. Pilot vs Control'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold whitespace-nowrap cursor-pointer ${
                  activeTab === key
                    ? 'bg-charcoal text-white'
                    : 'bg-warm-surface text-charcoal-700 hover:bg-warm-border/60'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </Card>

        {/* SECTION 1: OVERVIEW */}
        {showSection('overview') && (
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-charcoal">1. Platform Overview</h2>
              <Badge tone={data.contains_demo_data ? 'orange' : 'green'}>
                {liveApiData ? 'Live DB Aggregation' : 'Demo DB Mirror'}
              </Badge>
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
              <StatCard
                label="Active Hostels"
                value={`${data.overview.total_active_hostels}`}
                icon={<Building2 className="w-5 h-5" />}
                accent="charcoal"
              />
              <StatCard
                label="Registered Students"
                value={`${data.overview.registered_students}`}
                icon={<Users className="w-5 h-5" />}
                accent="charcoal"
              />
              <StatCard
                label="Total Pooled Orders"
                value={`${data.overview.total_pooled_orders}`}
                icon={<Layers className="w-5 h-5" />}
                accent="orange"
              />
              <StatCard
                label="Active Batches"
                value={`${data.overview.active_batches}`}
                icon={<Activity className="w-5 h-5" />}
                accent="orange"
              />
              <StatCard
                label="Avg Batch Fill Rate"
                value={`${data.overview.avg_batch_fill_rate_pct}%`}
                icon={<TrendingDown className="w-5 h-5" />}
                accent="green"
              />
              <StatCard
                label="Delivery Cost / Order"
                value={formatINR(data.overview.delivery_cost_per_order)}
                icon={<Bike className="w-5 h-5" />}
                accent="green"
              />
            </div>
          </section>
        )}

        {/* SECTION 2: DEMAND FORECASTING */}
        {showSection('demand') && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-extrabold text-charcoal">
                2. Demand Forecasting (Forecasts vs. Observed)
              </h2>
              <Badge tone="orange">{data.demand_forecasting.is_forecast_label}</Badge>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="p-5">
                <h3 className="text-sm font-bold text-charcoal mb-3">
                  Predicted Demand vs. Observed Orders by Hostel
                </h3>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.demand_forecasting.by_hostel}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                      <XAxis dataKey="hostel_name" tick={{ fontSize: 11, fill: '#57534E' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#57534E' }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="predicted_demand" name="Predicted Demand (Forecast)" fill="#E85D04" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="observed_orders" name="Observed Orders (Actual)" fill="#1C1917" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="p-5">
                <h3 className="text-sm font-bold text-charcoal mb-3">
                  Weekly Demand Trends &amp; Peak Ordering Hours
                </h3>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.demand_forecasting.weekly_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                      <XAxis dataKey="day_label" tick={{ fontSize: 11, fill: '#57534E' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#57534E' }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Area type="monotone" dataKey="predicted_demand" name="Forecasted Demand" stroke="#E85D04" fill="#FFF3EB" strokeWidth={2} />
                      <Area type="monotone" dataKey="actual_orders" name="Actual Orders" stroke="#15803D" fill="#DCFCE7" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <Card className="lg:col-span-5 p-5">
                <h3 className="text-sm font-bold text-charcoal mb-3">Peak Ordering Hours</h3>
                <div className="h-48 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.demand_forecasting.peak_ordering_hours}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                      <XAxis dataKey="hour_label" tick={{ fontSize: 11, fill: '#57534E' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#57534E' }} />
                      <Tooltip />
                      <Bar dataKey="order_count" name="Orders" fill="#1C1917" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="lg:col-span-7 p-5 space-y-3">
                <h3 className="text-sm font-bold text-charcoal">
                  Predicted Demand by Meal &amp; High Skip-Risk Meals
                </h3>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  {data.demand_forecasting.by_meal.map((m) => (
                    <div key={m.meal_slot} className="p-3 rounded-xl bg-warm-surface border border-warm-border">
                      <p className="text-[11px] font-bold uppercase text-charcoal-600">{m.meal_slot}</p>
                      <p className="text-lg font-extrabold text-brand-orange">{m.predicted_demand} pred</p>
                      <p className="text-[11px] text-charcoal-600">{m.observed_orders} actual</p>
                    </div>
                  ))}
                </div>
                <div className="space-y-1.5 pt-1">
                  {data.demand_forecasting.high_skip_risk_meals.map((hm) => (
                    <div
                      key={hm.meal}
                      className="px-3 py-2 rounded-xl bg-red-50/70 border border-red-200 flex items-center justify-between gap-2 text-xs"
                    >
                      <span className="font-bold text-charcoal">{hm.meal}</span>
                      <Badge tone="red">{Math.round(hm.skip_probability * 100)}% Skip Risk</Badge>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          </section>
        )}

        {/* SECTION 3: BATCH ANALYTICS */}
        {showSection('batches') && (
          <section className="space-y-4">
            <h2 className="text-lg font-extrabold text-charcoal">3. Batch Analytics &amp; Live Monitor</h2>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
              <StatCard label="Open Batches" value={`${data.batch_analytics.open_batches}`} icon={<Activity className="w-5 h-5" />} accent="orange" />
              <StatCard label="Completed Batches" value={`${data.batch_analytics.completed_batches}`} icon={<Layers className="w-5 h-5" />} accent="green" />
              <StatCard label="Failed Batches" value={`${data.batch_analytics.failed_batches}`} icon={<Activity className="w-5 h-5" />} accent="charcoal" />
              <StatCard label="Avg Pool Fill Time" value={`${data.batch_analytics.avg_pool_fill_time_mins}m`} icon={<Clock className="w-5 h-5" />} accent="orange" />
              <StatCard label="Avg Orders / Batch" value={`${data.batch_analytics.avg_orders_per_batch}`} icon={<Users className="w-5 h-5" />} accent="green" />
            </div>

            <CampusCorridorMap />

            <Card className="p-5 sm:p-6 overflow-x-auto">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-base font-bold text-charcoal">Live Campus Batch Monitor</h3>
                <Badge tone="neutral">Ops Intervention Controls</Badge>
              </div>
              <table className="w-full text-left border-collapse min-w-[680px]">
                <thead>
                  <tr className="border-b border-warm-border text-[11px] font-bold uppercase text-charcoal-600">
                    <th className="py-2.5 pr-4">Restaurant</th>
                    <th className="py-2.5 pr-4">Hostel Hub</th>
                    <th className="py-2.5 pr-4">Pool Size</th>
                    <th className="py-2.5 pr-4">Current Fee</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5 text-right">Ops Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-warm-border/70 text-sm">
                  {batches.map((b) => {
                    const r = restaurants.find((rest) => rest.id === b.restaurantId);
                    const h = hostels.find((hs) => hs.id === b.hostelId);
                    return (
                      <tr key={b.id}>
                        <td className="py-3 pr-4 font-bold text-charcoal">{r?.name}</td>
                        <td className="py-3 pr-4 text-xs font-semibold text-charcoal-600">{h?.code}</td>
                        <td className="py-3 pr-4 font-semibold">
                          {b.currentOrderCount} / {b.maxOrdersCapacity}
                        </td>
                        <td className="py-3 pr-4 font-extrabold text-savings">
                          {formatINR(b.currentFeePerOrder)}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge tone={b.status === 'open' ? 'orange' : 'green'}>
                            {b.status.toUpperCase()}
                          </Badge>
                        </td>
                        <td className="py-3 text-right space-x-2">
                          {b.status === 'open' && (
                            <Button size="sm" variant="outline" onClick={() => advanceBatchStatus(b.id, 'locked')}>
                              Force Lock
                            </Button>
                          )}
                          {b.status === 'locked' && (
                            <Button size="sm" onClick={() => advanceBatchStatus(b.id, 'out_for_delivery')}>
                              Dispatch Rider
                            </Button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </Card>
          </section>
        )}

        {/* SECTION 4: RESTAURANT ANALYTICS */}
        {showSection('restaurants') && (
          <section className="space-y-4">
            <h2 className="text-lg font-extrabold text-charcoal">4. Restaurant Partner Performance</h2>
            <Card className="p-5 sm:p-6 overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[660px]">
                <thead>
                  <tr className="border-b border-warm-border text-[11px] font-bold uppercase text-charcoal-600">
                    <th className="py-2.5 pr-4">Partner Restaurant</th>
                    <th className="py-2.5 pr-4">Avg Prep Time</th>
                    <th className="py-2.5 pr-4">Order Volume</th>
                    <th className="py-2.5 pr-4">Cancellation Rate</th>
                    <th className="py-2.5">Batch Completion SLA</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-warm-border/70 text-sm">
                  {data.restaurant_analytics.partners.map((p) => (
                    <tr key={p.restaurant_id}>
                      <td className="py-3 pr-4 font-bold text-charcoal flex items-center gap-2">
                        <ChefHat className="w-4 h-4 text-brand-orange" />
                        {p.restaurant_name}
                      </td>
                      <td className="py-3 pr-4 font-semibold">{p.avg_prep_time_mins} mins</td>
                      <td className="py-3 pr-4 font-extrabold text-charcoal">{p.order_volume} orders</td>
                      <td className="py-3 pr-4">
                        <Badge tone={p.cancellation_rate_pct > 5 ? 'red' : 'green'}>
                          {p.cancellation_rate_pct}% ({p.cancelled_orders})
                        </Badge>
                      </td>
                      <td className="py-3 font-extrabold text-savings">
                        {p.batch_completion_rate_pct}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </section>
        )}

        {/* SECTION 5: FINANCIAL ANALYTICS */}
        {showSection('financial') && (
          <section className="space-y-4">
            <h2 className="text-lg font-extrabold text-charcoal">5. Financial &amp; Unit Economics</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <StatCard
                label="Solo Delivery Cost"
                value={formatINR(data.financial_analytics.solo_delivery_cost_total)}
                sublabel="Equivalent unpooled spend"
                icon={<IndianRupee className="w-5 h-5" />}
                accent="charcoal"
              />
              <StatCard
                label="Pooled Delivery Cost"
                value={formatINR(data.financial_analytics.pooled_delivery_cost_total)}
                sublabel="Actual pooled rider fees"
                icon={<Bike className="w-5 h-5" />}
                accent="orange"
              />
              <StatCard
                label="Student Savings"
                value={formatINR(data.financial_analytics.student_savings_total)}
                sublabel="Net fee savings unlocked"
                icon={<TrendingDown className="w-5 h-5" />}
                accent="green"
              />
              <StatCard
                label="Subsidy Expenditure"
                value={formatINR(data.financial_analytics.subsidy_expenditure_total)}
                sublabel="Pass & referral credits"
                icon={<IndianRupee className="w-5 h-5" />}
                accent="orange"
              />
              <StatCard
                label="Pass Conv. / Repeat"
                value={`${data.financial_analytics.pass_conversion_pct}% / ${data.financial_analytics.repeat_order_rate_pct}%`}
                sublabel="Pass adoption / Repeat rate"
                icon={<Repeat className="w-5 h-5" />}
                accent="green"
              />
            </div>

            <Card className="p-5">
              <h3 className="text-sm font-bold text-charcoal mb-3">
                Solo vs. Pooled Delivery Cost &amp; Student Savings (₹)
              </h3>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={[
                      {
                        metric: 'Campus Delivery Spend',
                        solo: data.financial_analytics.solo_delivery_cost_total,
                        pooled: data.financial_analytics.pooled_delivery_cost_total,
                        savings: data.financial_analytics.student_savings_total,
                      },
                    ]}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                    <XAxis dataKey="metric" tick={{ fontSize: 12, fill: '#57534E' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#57534E' }} unit="₹" />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="solo" name="Solo Delivery Cost" fill="#A8A29E" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="pooled" name="Pooled Delivery Cost" fill="#E85D04" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="savings" name="Student Savings" fill="#15803D" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </section>
        )}

        {/* SECTION 6: PILOT PERFORMANCE (TEST VS CONTROL) */}
        {showSection('pilot') && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-extrabold text-charcoal flex items-center gap-2">
                <FlaskConical className="w-5 h-5 text-brand-orange" />
                6. Pilot Experiment: Test Hostel vs. Control Hostel
              </h2>
              <Badge tone="green">
                +{data.pilot_performance.incremental_orders} Incremental Orders ·{' '}
                {formatINR(data.pilot_performance.cost_reduction_per_delivery)} Lower Cost/Delivery
              </Badge>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-4">
                <Card className="p-5 border-savings-border bg-savings-light/40 space-y-2">
                  <Badge tone="green">Test Cohort (Mess Rescue Enabled)</Badge>
                  <p className="text-2xl font-extrabold text-charcoal">
                    {data.pilot_performance.test_cohort.total_orders} Orders
                  </p>
                  <p className="text-xs font-bold text-savings">
                    Cost per delivery: {formatINR(data.pilot_performance.test_cohort.cost_per_delivery)} across{' '}
                    {data.pilot_performance.test_cohort.hostels_count} test hostels
                  </p>
                </Card>

                <Card className="p-5 space-y-2">
                  <Badge tone="neutral">Control Cohort (Standard Ordering)</Badge>
                  <p className="text-2xl font-extrabold text-charcoal">
                    {data.pilot_performance.control_cohort.total_orders} Orders
                  </p>
                  <p className="text-xs font-bold text-charcoal-600">
                    Cost per delivery: {formatINR(data.pilot_performance.control_cohort.cost_per_delivery)} across{' '}
                    {data.pilot_performance.control_cohort.hostels_count} control hostel
                  </p>
                </Card>
              </div>

              <Card className="lg:col-span-7 p-5">
                <h3 className="text-sm font-bold text-charcoal mb-1">
                  Four-Week Student Retention: Test vs. Control (%)
                </h3>
                <p className="text-xs text-charcoal-600 mb-3">
                  Measures active weekly ordering students across Week 1 through Week 4.
                </p>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.pilot_performance.four_week_retention}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                      <XAxis dataKey="week" tick={{ fontSize: 12, fill: '#57534E' }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: '#57534E' }} unit="%" />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Line type="monotone" dataKey="test_retention_pct" name="Test Hostels (%)" stroke="#15803D" strokeWidth={3} />
                      <Line type="monotone" dataKey="control_retention_pct" name="Control Hostel (%)" stroke="#A8A29E" strokeWidth={2.5} strokeDasharray="4 4" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            </div>
          </section>
        )}

        {/* ML Skip-Risk Model Evaluation & Admin Rewards Configurator */}
        <SkipRiskEnginePanel isAdmin />
        <AdminRetentionConfigCard />
      </AsyncBoundary>
    </div>
  );
};
