import React, { useState } from 'react';
import { Save, Sliders } from 'lucide-react';
import { useApp, type RetentionConfigState } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../ui/Primitives';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';
const RETENTION_CONFIG_URL = `${API_BASE.replace(/\/api\/v1\/?$/, '/api/retention')}/config`;

export const AdminRetentionConfigCard: React.FC = () => {
  const { retentionConfig, updateRetentionConfig, showToast } = useApp();
  const { accessToken } = useAuth();
  const [form, setForm] = useState<RetentionConfigState>(retentionConfig);
  const [saving, setSaving] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (accessToken) {
        const resp = await fetch(RETENTION_CONFIG_URL, {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({
            weekly_pass_price: form.weeklyPassPrice,
            monthly_pass_price: form.monthlyPassPrice,
            pass_fee_cap: form.passFeeCap,
            pass_free_fee_min_orders: form.passFreeMinOrders,
            student_bundle_discount_pct: form.studentBundleDiscountPct,
            referral_bonus_referrer: form.referralBonusReferrer,
            referral_bonus_referee: form.referralBonusReferee,
            streak_target_orders: form.streakTargetOrders,
            streak_bonus_dinecash: form.streakBonusDineCash,
            dineout_group_discount_pct: form.dineoutGroupDiscountPct,
          }),
        });
        if (!resp.ok) {
          showToast('Saved locally; backend API config update requires Ops Admin JWT.');
        }
      }
      updateRetentionConfig(form);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sliders className="w-5 h-5 text-brand-orange" />
          <div>
            <h3 className="text-base font-extrabold text-charcoal">
              Mess Rescue Pass &amp; Rewards Configurator
            </h3>
            <p className="text-xs text-charcoal-600">
              All pass pricing, DineCash bonuses, bundle discounts, streaks, and Dineout perks are configurable here.
            </p>
          </div>
        </div>
        <Badge tone="orange">Simulated Prototype Economy</Badge>
      </div>

      <form onSubmit={handleSave} className="space-y-4">
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            { key: 'weeklyPassPrice', label: 'Weekly Pass (₹)' },
            { key: 'monthlyPassPrice', label: 'Monthly Pass (₹)' },
            { key: 'passFeeCap', label: 'Pass Fee Cap (₹)' },
            { key: 'passFreeMinOrders', label: '₹0 Fee Min Orders' },
            { key: 'studentBundleDiscountPct', label: 'Bundle Discount (%)' },
            { key: 'referralBonusReferrer', label: 'Referrer Bonus (₹)' },
            { key: 'referralBonusReferee', label: 'Referee Bonus (₹)' },
            { key: 'streakTargetOrders', label: 'Streak Target (Meals)' },
            { key: 'streakBonusDineCash', label: 'Streak Bonus (₹)' },
            { key: 'dineoutGroupDiscountPct', label: 'Dineout Group (%)' },
          ].map((field) => (
            <div key={field.key}>
              <label className="text-[11px] font-bold text-charcoal-600 block mb-1">
                {field.label}
              </label>
              <input
                type="number"
                min={0}
                value={form[field.key as keyof RetentionConfigState]}
                onChange={(e) =>
                  setForm((prev) => ({
                    ...prev,
                    [field.key]: Number(e.target.value),
                  }))
                }
                className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
              />
            </div>
          ))}
        </div>

        <div className="flex justify-end">
          <Button type="submit" disabled={saving}>
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Pass & Rewards Rules'}
          </Button>
        </div>
      </form>
    </Card>
  );
};
