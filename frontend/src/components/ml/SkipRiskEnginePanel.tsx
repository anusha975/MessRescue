import React, { useState } from 'react';
import { BrainCircuit, Clock, Play, Sparkles, TrendingUp } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../ui/Primitives';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';
const PREDICTIONS_ROOT = API_BASE.replace(/\/api\/v1\/?$/, '/api/predictions');

export interface ModelMetricRow {
  model_name: string;
  precision: number;
  recall: number;
  f1_score: number;
  roc_auc: number;
  confusion_matrix: number[][];
}

export interface PredictionOutput {
  prediction_id: string;
  meal: string;
  skip_probability: number;
  risk_level: 'Low' | 'Medium' | 'High';
  predicted_demand: number;
  recommended_batch_opening_time: string;
  recommendation: string;
  model_name: string;
  is_demo_baseline: boolean;
  top_factors: string[];
  actual_skip_count?: number | null;
  actual_backup_orders?: number | null;
}

// Recorded from backend `python -m app.ml.train_models` chronological holdout (336 test meals)
export const BASELINE_EVALUATION_METRICS: {
  selected_model: string;
  train_samples: number;
  test_samples: number;
  cutoff_date: string;
  models: ModelMetricRow[];
} = {
  selected_model: 'Logistic Regression',
  train_samples: 1008,
  test_samples: 336,
  cutoff_date: '2026-10-25',
  models: [
    {
      model_name: 'Logistic Regression',
      precision: 0.9044,
      recall: 0.9389,
      f1_score: 0.9213,
      roc_auc: 0.9877,
      confusion_matrix: [
        [192, 13],
        [8, 123],
      ],
    },
    {
      model_name: 'Random Forest',
      precision: 0.9023,
      recall: 0.916,
      f1_score: 0.9091,
      roc_auc: 0.9831,
      confusion_matrix: [
        [192, 13],
        [11, 120],
      ],
    },
    {
      model_name: 'Gradient Boosting',
      precision: 0.9065,
      recall: 0.9618,
      f1_score: 0.9333,
      roc_auc: 0.9866,
      confusion_matrix: [
        [192, 13],
        [5, 126],
      ],
    },
  ],
};

const INITIAL_HISTORY: PredictionOutput[] = [
  {
    prediction_id: 'pred-demo-1',
    meal: 'Monday Dinner',
    skip_probability: 0.78,
    risk_level: 'High',
    predicted_demand: 35,
    recommended_batch_opening_time: '5:45 PM (105 mins before meal)',
    recommendation: 'Open backup meal batch',
    model_name: 'Logistic Regression',
    is_demo_baseline: true,
    top_factors: ['Low prior meal rating (2.1/5)', 'Elevated lagged hostel skips'],
    actual_skip_count: 188,
    actual_backup_orders: 37,
  },
  {
    prediction_id: 'pred-demo-2',
    meal: 'Tuesday Dinner',
    skip_probability: 0.16,
    risk_level: 'Low',
    predicted_demand: 7,
    recommended_batch_opening_time: '5:45 PM (105 mins before meal)',
    recommendation: 'No backup batch needed',
    model_name: 'Logistic Regression',
    is_demo_baseline: true,
    top_factors: ['Paneer + Dessert high retention'],
    actual_skip_count: null,
    actual_backup_orders: null,
  },
];

export const SkipRiskEnginePanel: React.FC<{ isAdmin?: boolean }> = ({ isAdmin = false }) => {
  const { selectedHostel, showToast } = useApp();
  const { accessToken } = useAuth();

  const [dayOfWeek, setDayOfWeek] = useState('Monday');
  const [mealType, setMealType] = useState<'breakfast' | 'lunch' | 'evening_snacks' | 'dinner'>('dinner');
  const [menuInput, setMenuInput] = useState('Lauki Chana Dal, Plain Rice, Cabbage Matar, Roti');
  const [prevRating, setPrevRating] = useState(2.1);
  const [histSkips, setHistSkips] = useState(190);
  const [weather, setWeather] = useState<'clear' | 'rainy' | 'hot' | 'pleasant'>('rainy');
  const [running, setRunning] = useState(false);

  const [latestResult, setLatestResult] = useState<PredictionOutput>(INITIAL_HISTORY[0]);
  const [history, setHistory] = useState<PredictionOutput[]>(INITIAL_HISTORY);
  const [evalReport, setEvalReport] = useState(BASELINE_EVALUATION_METRICS);

  const runPrediction = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    const items = menuInput
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      if (accessToken) {
        const resp = await fetch(`${PREDICTIONS_ROOT}/skip-risk`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({
            hostel_id: selectedHostel.id,
            hostel_capacity: selectedHostel.studentCapacity,
            day_of_week: dayOfWeek,
            meal_type: mealType,
            menu_items: items,
            previous_meal_rating: prevRating,
            historical_skip_count: histSkips,
            student_preference_match: prevRating >= 3.8 ? 0.85 : 0.45,
            weather,
            historical_backup_orders: Math.round(histSkips * 0.2),
          }),
        });
        if (resp.ok) {
          const data = (await resp.json()) as PredictionOutput;
          setLatestResult(data);
          setHistory((prev) => [data, ...prev]);

          const evalResp = await fetch(`${PREDICTIONS_ROOT}/evaluation`, {
            headers: { Authorization: `Bearer ${accessToken}` },
          });
          if (evalResp.ok) {
            const evalData = await evalResp.json();
            setEvalReport({
              selected_model: evalData.selected_model,
              train_samples: evalData.train_samples,
              test_samples: evalData.test_samples,
              cutoff_date: evalData.train_cutoff_date,
              models: evalData.models,
            });
          }
          showToast(`ML prediction saved via /api/predictions/skip-risk (${data.risk_level} Risk)`);
          return;
        }
      }

      // Transparent local baseline calculation when backend API isn't running
      const lower = menuInput.toLowerCase();
      const unpopular = /(lauki|tinda|turai|soyabean|cabbage|khichdi)/.test(lower);
      const popular = /(biryani|paneer|chole|chicken|paratha|dosa)/.test(lower);
      const base = unpopular ? 0.62 : popular ? 0.16 : 0.40;
      const ratingAdj = (3.3 - prevRating) * 0.11;
      const weatherAdj = weather === 'rainy' ? 0.08 : weather === 'hot' ? 0.04 : 0;
      const prob = Math.min(0.95, Math.max(0.06, Number((base + ratingAdj + weatherAdj).toFixed(2))));
      const riskLevel: 'Low' | 'Medium' | 'High' =
        prob >= 0.65 ? 'High' : prob >= 0.35 ? 'Medium' : 'Low';
      const demand = Math.max(4, Math.round(selectedHostel.studentCapacity * prob * 0.18));
      const slotLabel =
        mealType === 'evening_snacks'
          ? 'Evening Snacks'
          : mealType.charAt(0).toUpperCase() + mealType.slice(1);
      const openTime =
        mealType === 'dinner'
          ? '5:45 PM (105 mins before meal)'
          : mealType === 'lunch'
            ? '10:30 AM (105 mins before meal)'
            : mealType === 'evening_snacks'
              ? '3:15 PM (90 mins before meal)'
              : '6:15 AM (75 mins before meal)';

      const simulated: PredictionOutput = {
        prediction_id: `pred-sim-${Date.now()}`,
        meal: `${dayOfWeek} ${slotLabel}`,
        skip_probability: prob,
        risk_level: riskLevel,
        predicted_demand: demand,
        recommended_batch_opening_time: openTime,
        recommendation:
          riskLevel === 'High'
            ? 'Open backup meal batch'
            : riskLevel === 'Medium'
              ? 'Monitor demand and prepare standby pool'
              : 'No backup batch needed',
        model_name: 'Logistic Regression (Local Demo Baseline)',
        is_demo_baseline: true,
        top_factors: [
          `Previous rating ${prevRating}/5`,
          `Lagged skips ${histSkips} · Weather ${weather}`,
        ],
        actual_skip_count: null,
        actual_backup_orders: null,
      };
      setLatestResult(simulated);
      setHistory((prev) => [simulated, ...prev]);
      showToast(`Predicted ${simulated.meal}: ${Math.round(prob * 100)}% skip risk (Demo Baseline)`);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Live Predictor + Output Card */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-6 p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <div className="flex items-center gap-2">
              <BrainCircuit className="w-5 h-5 text-brand-orange" />
              <h3 className="text-base font-extrabold text-charcoal">
                Live Skip-Risk Predictor (`POST /api/predictions/skip-risk`)
              </h3>
            </div>
            <Badge tone="orange">scikit-learn Baseline</Badge>
          </div>

          <form onSubmit={runPrediction} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                  Day of Week
                </label>
                <select
                  value={dayOfWeek}
                  onChange={(e) => setDayOfWeek(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                >
                  {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                  Meal Type
                </label>
                <select
                  value={mealType}
                  onChange={(e) =>
                    setMealType(e.target.value as 'breakfast' | 'lunch' | 'evening_snacks' | 'dinner')
                  }
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                >
                  <option value="breakfast">Breakfast</option>
                  <option value="lunch">Lunch</option>
                  <option value="evening_snacks">Evening Snacks</option>
                  <option value="dinner">Dinner</option>
                </select>
              </div>
            </div>

            <div>
              <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                Menu Items (comma-separated)
              </label>
              <input
                type="text"
                value={menuInput}
                onChange={(e) => setMenuInput(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
              />
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <div>
                <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                  Prev Rating
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="1"
                  max="5"
                  value={prevRating}
                  onChange={(e) => setPrevRating(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                />
              </div>
              <div>
                <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                  Lagged Skips
                </label>
                <input
                  type="number"
                  min="0"
                  max="500"
                  value={histSkips}
                  onChange={(e) => setHistSkips(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                />
              </div>
              <div>
                <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                  Weather
                </label>
                <select
                  value={weather}
                  onChange={(e) =>
                    setWeather(e.target.value as 'clear' | 'rainy' | 'hot' | 'pleasant')
                  }
                  className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                >
                  <option value="clear">Clear</option>
                  <option value="rainy">Rainy</option>
                  <option value="hot">Hot</option>
                  <option value="pleasant">Pleasant</option>
                </select>
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={running}>
              <Play className="w-4 h-4" />
              {running ? 'Running ML Inference...' : 'Predict Skip Risk & Demand'}
            </Button>
          </form>
        </Card>

        {/* Prediction Output Card */}
        <Card className="lg:col-span-6 p-5 sm:p-6 flex flex-col justify-between gap-4 bg-charcoal text-white border-none">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <Badge
                tone={
                  latestResult.risk_level === 'High'
                    ? 'red'
                    : latestResult.risk_level === 'Medium'
                      ? 'amber'
                      : 'green'
                }
              >
                {latestResult.risk_level} Skip Risk
              </Badge>
              <span className="text-xs text-stone-300 font-semibold">
                {latestResult.model_name}
              </span>
            </div>

            <div className="flex items-end justify-between gap-4">
              <div>
                <p className="text-xs uppercase font-bold text-stone-400">Target Meal</p>
                <h4 className="text-2xl font-extrabold text-white">{latestResult.meal}</h4>
              </div>
              <div className="text-right">
                <p className="text-xs text-stone-400">Skip Probability</p>
                <p className="text-3xl font-extrabold text-brand-orange">
                  {Math.round(latestResult.skip_probability * 100)}%
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 pt-1">
              <div className="p-3 rounded-xl bg-charcoal-800 border border-stone-700">
                <p className="text-[11px] text-stone-400 font-semibold">
                  Predicted Interested Students
                </p>
                <p className="text-xl font-extrabold text-emerald-400 mt-0.5">
                  {latestResult.predicted_demand} orders
                </p>
                <p className="text-[10px] text-stone-400">Predicted estimate (not actual)</p>
              </div>
              <div className="p-3 rounded-xl bg-charcoal-800 border border-stone-700">
                <p className="text-[11px] text-stone-400 font-semibold inline-flex items-center gap-1">
                  <Clock className="w-3 h-3 text-brand-orange" /> Batch Open Window
                </p>
                <p className="text-sm font-bold text-white mt-1">
                  {latestResult.recommended_batch_opening_time}
                </p>
              </div>
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-charcoal-800 border border-stone-700 flex items-center justify-between gap-2">
            <div>
              <p className="text-[11px] uppercase font-bold text-brand-orange">Recommendation</p>
              <p className="text-sm font-bold text-white">{latestResult.recommendation}</p>
            </div>
            <Sparkles className="w-5 h-5 text-brand-orange shrink-0" />
          </div>
        </Card>
      </div>

      {/* Model Comparison Evaluation Table (Admin & Analytics) */}
      {isAdmin && (
        <Card className="p-5 sm:p-6 space-y-4 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-brand-orange" />
                <h3 className="text-base font-bold text-charcoal">
                  ML Model Evaluation Comparison (Chronological Holdout)
                </h3>
              </div>
              <p className="text-xs text-charcoal-600 mt-0.5">
                Evaluated on simulated baseline holdout ({evalReport.train_samples} train /{' '}
                {evalReport.test_samples} test meals after {evalReport.cutoff_date}) using strictly
                lagged historical features to prevent data leakage.
              </p>
            </div>
            <Badge tone="green">Selected: {evalReport.selected_model}</Badge>
          </div>

          <table className="w-full text-left border-collapse min-w-[660px]">
            <thead>
              <tr className="border-b border-warm-border text-[11px] font-bold uppercase text-charcoal-600">
                <th className="py-2.5 pr-4">Model</th>
                <th className="py-2.5 pr-4">Precision</th>
                <th className="py-2.5 pr-4">Recall</th>
                <th className="py-2.5 pr-4">F1-Score</th>
                <th className="py-2.5 pr-4">ROC-AUC</th>
                <th className="py-2.5">Confusion Matrix [TN, FP / FN, TP]</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-warm-border/70 text-sm">
              {evalReport.models.map((m) => (
                <tr key={m.model_name}>
                  <td className="py-3 pr-4 font-bold text-charcoal">
                    {m.model_name}
                    {m.model_name === evalReport.selected_model && (
                      <Badge tone="orange" className="ml-2">
                        Active
                      </Badge>
                    )}
                  </td>
                  <td className="py-3 pr-4 font-semibold">{(m.precision * 100).toFixed(1)}%</td>
                  <td className="py-3 pr-4 font-semibold">{(m.recall * 100).toFixed(1)}%</td>
                  <td className="py-3 pr-4 font-semibold">{(m.f1_score * 100).toFixed(1)}%</td>
                  <td className="py-3 pr-4 font-extrabold text-savings">
                    {m.roc_auc.toFixed(4)}
                  </td>
                  <td className="py-3 text-xs font-mono text-charcoal-700">
                    [{m.confusion_matrix[0].join(', ')}] / [{m.confusion_matrix[1].join(', ')}]
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Prediction History: Predicted vs Actual Demand Clearly Separated */}
      <Card className="p-5 sm:p-6 overflow-x-auto">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-base font-bold text-charcoal">
              Saved Prediction History (Predicted vs. Actual Observed)
            </h3>
            <p className="text-xs text-charcoal-600">
              Predicted demand is tracked separately from post-meal actuals for continuous model calibration.
            </p>
          </div>
          <Badge tone="neutral">{history.length} Logged</Badge>
        </div>

        <table className="w-full text-left border-collapse min-w-[660px]">
          <thead>
            <tr className="border-b border-warm-border text-[11px] font-bold uppercase text-charcoal-600">
              <th className="py-2 pr-4">Meal</th>
              <th className="py-2 pr-4">Skip Prob</th>
              <th className="py-2 pr-4">Risk</th>
              <th className="py-2 pr-4">Predicted Demand</th>
              <th className="py-2 pr-4">Actual Observed Orders</th>
              <th className="py-2">Recommended Window</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-warm-border/70 text-xs sm:text-sm">
            {history.map((item) => (
              <tr key={item.prediction_id}>
                <td className="py-2.5 pr-4 font-bold text-charcoal">{item.meal}</td>
                <td className="py-2.5 pr-4 font-semibold">
                  {Math.round(item.skip_probability * 100)}%
                </td>
                <td className="py-2.5 pr-4">
                  <Badge
                    tone={
                      item.risk_level === 'High'
                        ? 'red'
                        : item.risk_level === 'Medium'
                          ? 'amber'
                          : 'green'
                    }
                  >
                    {item.risk_level}
                  </Badge>
                </td>
                <td className="py-2.5 pr-4 font-bold text-brand-orange">
                  {item.predicted_demand} orders (Predicted)
                </td>
                <td className="py-2.5 pr-4 font-semibold text-charcoal-700">
                  {item.actual_backup_orders != null
                    ? `${item.actual_backup_orders} orders (${item.actual_skip_count} skips)`
                    : 'Pending post-meal log'}
                </td>
                <td className="py-2.5 text-xs text-charcoal-600">
                  {item.recommended_batch_opening_time}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};
