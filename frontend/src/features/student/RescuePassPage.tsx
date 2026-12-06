import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Check,
  Copy,
  Crown,
  Flame,
  Gift,
  Plus,
  RefreshCw,
  Share2,
  Sparkles,
  Trash2,
  Users,
  UtensilsCrossed,
  Wallet,
  XCircle,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader, StatCard } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

interface DineoutFriend {
  id: string;
  name: string;
  weight: number;
}

export const RescuePassPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    retentionConfig,
    passSubscription,
    subscribePassPlan,
    renewPassSubscription,
    cancelPassSubscription,
    referralCode,
    referralRedeemed,
    dineCashBalance,
    streakCount,
    rewardHistory,
    applyFriendReferral,
    recordMealStreak,
    spendDineCash,
    restaurants,
    addToCart,
    showToast,
  } = useApp();

  const [friendCodeInput, setFriendCodeInput] = useState('');

  // Weekend Dineout Extension State (4–6 friends)
  const [dineoutRestId, setDineoutRestId] = useState(restaurants[0].id);
  const [dineoutTitle, setDineoutTitle] = useState('Saturday Night Post-Exam Feast');
  const [outingSlot, setOutingSlot] = useState('Saturday · 8:00 PM');
  const [estimatedBill, setEstimatedBill] = useState(2000);
  const [useDineCashAmt, setUseDineCashAmt] = useState(0);
  const [friends, setFriends] = useState<DineoutFriend[]>([
    { id: 'f1', name: 'Aarav (You)', weight: 1 },
    { id: 'f2', name: 'Rohan', weight: 1 },
    { id: 'f3', name: 'Kabir', weight: 1 },
    { id: 'f4', name: 'Meera', weight: 1 },
  ]);
  const [sharedInviteCode, setSharedInviteCode] = useState<string | null>(null);

  const selectedDineoutRest =
    restaurants.find((r) => r.id === dineoutRestId) ?? restaurants[0];

  const dineoutCalc = useMemo(() => {
    const groupDiscount = Number(
      ((estimatedBill * retentionConfig.dineoutGroupDiscountPct) / 100).toFixed(2)
    );
    const afterGroup = Math.max(0, estimatedBill - groupDiscount);
    const appliedDineCash = Math.min(useDineCashAmt, dineCashBalance, afterGroup);
    const netPayable = Math.max(0, Number((afterGroup - appliedDineCash).toFixed(2)));
    const totalWeight = friends.reduce((s, f) => s + f.weight, 0) || 1;
    const perPersonAvg = Number((netPayable / Math.max(1, friends.length)).toFixed(2));
    const splits = friends.map((f) => ({
      ...f,
      due: Number(((netPayable * f.weight) / totalWeight).toFixed(2)),
    }));
    return { groupDiscount, appliedDineCash, netPayable, perPersonAvg, splits };
  }, [estimatedBill, retentionConfig.dineoutGroupDiscountPct, useDineCashAmt, dineCashBalance, friends]);

  const studentBundles = useMemo(() => {
    const disc = retentionConfig.studentBundleDiscountPct / 100;
    return [
      {
        id: 'bnd-1',
        title: 'Midnight Study Biryani Combo',
        restName: restaurants[0].name,
        dish: restaurants[0].dishes[0],
        regularPrice: 265,
        bundlePrice: 219,
        passPrice: Math.round(219 * (1 - disc)),
      },
      {
        id: 'bnd-2',
        title: 'Hostel Budget Power Thali',
        restName: restaurants[2].name,
        dish: restaurants[2].dishes[0],
        regularPrice: 185,
        bundlePrice: 149,
        passPrice: Math.round(149 * (1 - disc)),
      },
      {
        id: 'bnd-3',
        title: 'Gym Macro Recovery Box',
        restName: restaurants[3].name,
        dish: restaurants[3].dishes[0],
        regularPrice: 340,
        bundlePrice: 279,
        passPrice: Math.round(279 * (1 - disc)),
      },
    ];
  }, [retentionConfig.studentBundleDiscountPct, restaurants]);

  const streakMod = streakCount % retentionConfig.streakTargetOrders;
  const streakProgressPct = Math.round(
    ((streakMod === 0 && streakCount > 0 ? retentionConfig.streakTargetOrders : streakMod) /
      retentionConfig.streakTargetOrders) *
      100
  );

  const handleAddFriend = () => {
    if (friends.length >= 6) {
      showToast('Weekend Dineout groups support up to 6 friends.');
      return;
    }
    setFriends((prev) => [
      ...prev,
      { id: `f-${Date.now()}`, name: `Friend ${prev.length + 1}`, weight: 1 },
    ]);
  };

  const handleRemoveFriend = (id: string) => {
    if (friends.length <= 4) {
      showToast('Weekend Dineout requires at least 4 friends.');
      return;
    }
    setFriends((prev) => prev.filter((f) => f.id !== id));
  };

  const handleCreateOutingInvite = () => {
    if (dineoutCalc.appliedDineCash > 0) {
      const ok = spendDineCash(
        dineoutCalc.appliedDineCash,
        `Applied DineCash to Weekend Dineout '${dineoutTitle}' (Simulated)`
      );
      if (!ok) return;
      setUseDineCashAmt(0);
    }
    const code = `DINE-${Math.random().toString(36).slice(2, 8).toUpperCase()}`;
    setSharedInviteCode(code);
    showToast(`Weekend Dineout invite ${code} created for ${friends.length} friends!`);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-8 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Mess Rescue Pass, DineCash & Weekend Dineout"
          subtitle="Configurable campus subscriptions, meal streaks, referral rewards, student bundles, and 4–6 friend group split-bills."
          action={<Badge tone="orange">Simulated Payments &amp; Rewards</Badge>}
        />

        {/* Top Retention KPI Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            label="Subscription Status"
            value={
              passSubscription.status === 'active'
                ? `${passSubscription.planType?.toUpperCase()} ACTIVE`
                : passSubscription.status === 'cancelled'
                  ? 'CANCELLED'
                  : 'NO PASS'
            }
            sublabel={
              passSubscription.discountEligible
                ? `Expires ${passSubscription.expiresAtLabel} (${passSubscription.daysRemaining}d left)`
                : 'Subscribe below for reduced pool fees'
            }
            icon={<Crown className="w-5 h-5" />}
            accent={passSubscription.discountEligible ? 'green' : 'orange'}
          />
          <StatCard
            label="DineCash Wallet"
            value={formatINR(dineCashBalance)}
            sublabel="Simulated reward wallet balance"
            icon={<Wallet className="w-5 h-5" />}
            accent="green"
          />
          <StatCard
            label="Meal-Order Streak"
            value={`${streakCount} Meals`}
            sublabel={`${retentionConfig.streakTargetOrders}-meal milestone earns ${formatINR(retentionConfig.streakBonusDineCash)}`}
            icon={<Flame className="w-5 h-5" />}
            accent="orange"
          />
          <StatCard
            label="Discount Eligibility"
            value={passSubscription.discountEligible ? 'ELIGIBLE' : 'STANDARD'}
            sublabel={
              passSubscription.discountEligible
                ? `₹0 on ${retentionConfig.passFreeMinOrders}+ pools · ${retentionConfig.studentBundleDiscountPct}% off bundles`
                : 'Standard pooled tier pricing'
            }
            icon={<Sparkles className="w-5 h-5" />}
            accent="charcoal"
          />
        </div>

        {/* Subscription Plans + Management (Weekly ₹29 / Monthly ₹99) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-4 p-6 flex flex-col justify-between gap-5">
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Badge tone="orange">Exam &amp; Short Week</Badge>
                <span className="text-xs font-semibold text-charcoal-500">7 Days</span>
              </div>
              <h3 className="text-xl font-extrabold text-charcoal">Weekly Mess Rescue Pass</h3>
              <p className="text-3xl font-extrabold text-charcoal">
                {formatINR(retentionConfig.weeklyPassPrice)}{' '}
                <span className="text-xs font-semibold text-charcoal-500">/ week (configurable)</span>
              </p>
              <ul className="space-y-2 text-xs text-charcoal-700 font-medium pt-1">
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  ₹0 delivery fee on {retentionConfig.passFreeMinOrders}+ student pools
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  Flat {formatINR(retentionConfig.passFeeCap)} delivery cap on small pools
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  {retentionConfig.studentBundleDiscountPct}% off Student Meal Bundles
                </li>
              </ul>
            </div>
            <Button
              variant={passSubscription.planType === 'weekly' && passSubscription.status === 'active' ? 'savings' : 'outline'}
              className="w-full"
              onClick={() => subscribePassPlan('weekly')}
            >
              {passSubscription.planType === 'weekly' && passSubscription.status === 'active'
                ? 'Active Weekly Pass'
                : `Subscribe Weekly (${formatINR(retentionConfig.weeklyPassPrice)} Sim)`}
            </Button>
          </Card>

          <Card className="lg:col-span-4 p-6 flex flex-col justify-between gap-5 ring-2 ring-brand-orange shadow-elevated">
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Badge tone="green">Best Value · 30 Days</Badge>
                <span className="text-xs font-semibold text-charcoal-500">Monthly</span>
              </div>
              <h3 className="text-xl font-extrabold text-charcoal">Monthly Mess Rescue Pass</h3>
              <p className="text-3xl font-extrabold text-charcoal">
                {formatINR(retentionConfig.monthlyPassPrice)}{' '}
                <span className="text-xs font-semibold text-charcoal-500">/ month (configurable)</span>
              </p>
              <ul className="space-y-2 text-xs text-charcoal-700 font-medium pt-1">
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  All Weekly Pass delivery fee waivers &amp; caps
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  {retentionConfig.studentBundleDiscountPct}% extra pass-holder bundle savings
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-savings shrink-0" />
                  {retentionConfig.dineoutGroupDiscountPct}% group perk on Weekend Dineout
                </li>
              </ul>
            </div>
            <Button
              variant={passSubscription.planType === 'monthly' && passSubscription.status === 'active' ? 'savings' : 'primary'}
              className="w-full"
              onClick={() => subscribePassPlan('monthly')}
            >
              {passSubscription.planType === 'monthly' && passSubscription.status === 'active'
                ? 'Active Monthly Pass'
                : `Subscribe Monthly (${formatINR(retentionConfig.monthlyPassPrice)} Sim)`}
            </Button>
          </Card>

          {/* Subscription Lifecycle Controls (Renew / Cancel / Expiry) */}
          <Card className="lg:col-span-4 p-6 bg-charcoal text-white border-none flex flex-col justify-between gap-4">
            <div className="space-y-3">
              <Badge tone="orange">Subscription Management</Badge>
              <h3 className="text-lg font-extrabold">Pass Lifecycle &amp; Renewal</h3>
              <div className="p-3.5 rounded-xl bg-charcoal-800 border border-stone-700 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-stone-400">Status</span>
                  <span className="font-bold uppercase text-white">{passSubscription.status}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-stone-400">Plan</span>
                  <span className="font-bold text-white">
                    {passSubscription.planType ? `${passSubscription.planType.toUpperCase()} PASS` : 'None'}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-stone-400">Pass Expiry</span>
                  <span className="font-bold text-emerald-400">{passSubscription.expiresAtLabel}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-stone-400">Discount Eligible</span>
                  <span className="font-bold">{passSubscription.discountEligible ? 'Yes' : 'No'}</span>
                </div>
              </div>
            </div>

            <div className="flex gap-2">
              <Button
                className="flex-1"
                disabled={!passSubscription.planType}
                onClick={renewPassSubscription}
              >
                <RefreshCw className="w-4 h-4" />
                Renew
              </Button>
              <Button
                variant="outline"
                className="flex-1 bg-charcoal-800 border-stone-600 text-white hover:bg-charcoal-700"
                disabled={passSubscription.status !== 'active'}
                onClick={cancelPassSubscription}
              >
                <XCircle className="w-4 h-4 text-red-400" />
                Cancel
              </Button>
            </div>
          </Card>
        </div>

        {/* Student-Priced Meal Bundles */}
        <section className="space-y-4">
          <div className="flex items-center gap-2">
            <UtensilsCrossed className="w-5 h-5 text-brand-orange" />
            <h2 className="text-xl font-extrabold text-charcoal">Student-Priced Meal Bundles</h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {studentBundles.map((b) => (
              <Card key={b.id} className="p-5 flex flex-col justify-between gap-4">
                <div className="space-y-2">
                  <Badge tone="green">
                    Save {formatINR(b.regularPrice - (passSubscription.discountEligible ? b.passPrice : b.bundlePrice))}
                  </Badge>
                  <h3 className="text-base font-extrabold text-charcoal">{b.title}</h3>
                  <p className="text-xs font-semibold text-brand-orange">{b.restName}</p>
                  <div className="flex items-baseline gap-2 pt-1">
                    <span className="text-2xl font-extrabold text-charcoal">
                      {formatINR(passSubscription.discountEligible ? b.passPrice : b.bundlePrice)}
                    </span>
                    <span className="text-xs line-through text-charcoal-400">
                      {formatINR(b.regularPrice)}
                    </span>
                    {passSubscription.discountEligible && (
                      <Badge tone="orange">Pass Price</Badge>
                    )}
                  </div>
                </div>
                <Button
                  size="sm"
                  onClick={() => {
                    addToCart(b.dish);
                    navigate('/checkout');
                  }}
                >
                  Order Bundle in Pool
                </Button>
              </Card>
            ))}
          </div>
        </section>

        {/* Streaks, Referrals & DineCash Reward History */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Meal Streak + Referral */}
          <div className="lg:col-span-5 space-y-5">
            <Card className="p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Flame className="w-5 h-5 text-brand-orange" />
                  <h3 className="text-base font-extrabold text-charcoal">Meal-Order Streak</h3>
                </div>
                <Button size="sm" variant="outline" onClick={recordMealStreak}>
                  <Plus className="w-3.5 h-3.5" /> +1 Order Streak
                </Button>
              </div>
              <div className="space-y-2">
                <div className="flex justify-between text-xs font-bold">
                  <span>Current streak: {streakCount} meals</span>
                  <span className="text-savings">
                    Every {retentionConfig.streakTargetOrders} meals = +{formatINR(retentionConfig.streakBonusDineCash)} DineCash
                  </span>
                </div>
                <div className="w-full h-3 bg-warm-surface rounded-full overflow-hidden border border-warm-border">
                  <div
                    className="h-full bg-gradient-to-r from-brand-orange to-savings rounded-full transition-all"
                    style={{ width: `${streakProgressPct}%` }}
                  />
                </div>
              </div>
            </Card>

            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-2">
                <Gift className="w-5 h-5 text-brand-orange" />
                <h3 className="text-base font-extrabold text-charcoal">Referral System (Simulated)</h3>
              </div>
              <div className="p-3 rounded-xl bg-warm-surface border border-warm-border flex items-center justify-between gap-2">
                <div>
                  <p className="text-[11px] font-bold uppercase text-charcoal-600">Your Referral Code</p>
                  <p className="text-base font-mono font-extrabold text-charcoal">{referralCode}</p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    navigator.clipboard?.writeText(referralCode);
                    showToast(`Copied referral code ${referralCode}`);
                  }}
                >
                  <Copy className="w-3.5 h-3.5" /> Copy
                </Button>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={friendCodeInput}
                  onChange={(e) => setFriendCodeInput(e.target.value)}
                  placeholder="Enter friend code (e.g. RESCUE-ROHAN9)"
                  disabled={referralRedeemed}
                  className="flex-1 px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
                />
                <Button
                  size="sm"
                  disabled={referralRedeemed || !friendCodeInput.trim()}
                  onClick={() => {
                    applyFriendReferral(friendCodeInput);
                    setFriendCodeInput('');
                  }}
                >
                  {referralRedeemed ? 'Redeemed' : 'Apply'}
                </Button>
              </div>
              <p className="text-[11px] text-charcoal-600">
                You earn {formatINR(retentionConfig.referralBonusReferee)} and your friend earns{' '}
                {formatINR(retentionConfig.referralBonusReferrer)} DineCash.
              </p>
            </Card>
          </div>

          {/* Reward History Ledger */}
          <Card className="lg:col-span-7 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-charcoal">
                DineCash Reward History (Simulated)
              </h3>
              <Badge tone="green">Balance: {formatINR(dineCashBalance)}</Badge>
            </div>
            <div className="space-y-2.5 max-h-[340px] overflow-y-auto pr-1">
              {rewardHistory.map((tx) => (
                <div
                  key={tx.id}
                  className="p-3 rounded-xl bg-warm-surface border border-warm-border flex items-center justify-between gap-3 text-xs"
                >
                  <div>
                    <p className="font-bold text-charcoal">{tx.description}</p>
                    <p className="text-charcoal-500">
                      {tx.source.replace('_', ' ').toUpperCase()} · {tx.createdAtLabel}
                    </p>
                  </div>
                  <span
                    className={`text-sm font-extrabold ${
                      tx.txType === 'credit' ? 'text-savings' : 'text-red-600'
                    }`}
                  >
                    {tx.txType === 'credit' ? '+' : '-'}
                    {formatINR(tx.amount)}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>

        {/* Weekend Dineout Extension (4–6 Friends + Split-Bill Calculator) */}
        <Card className="p-5 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Users className="w-5 h-5 text-brand-orange" />
              <div>
                <h3 className="text-lg font-extrabold text-charcoal">
                  Weekend Dineout Group &amp; Split-Bill Planner
                </h3>
                <p className="text-xs text-charcoal-600">
                  Create a group of 4–6 friends, pick a restaurant, apply DineCash, and split the bill cleanly.
                </p>
              </div>
            </div>
            <Badge tone="green">
              {retentionConfig.dineoutGroupDiscountPct}% Group Perk Active
            </Badge>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-6 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                    Select Restaurant
                  </label>
                  <select
                    value={dineoutRestId}
                    onChange={(e) => setDineoutRestId(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                  >
                    {restaurants.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                    Outing Time
                  </label>
                  <input
                    type="text"
                    value={outingSlot}
                    onChange={(e) => setOutingSlot(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="sm:col-span-1">
                  <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                    Outing Title
                  </label>
                  <input
                    type="text"
                    value={dineoutTitle}
                    onChange={(e) => setDineoutTitle(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-medium"
                  />
                </div>
                <div>
                  <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                    Estimated Bill (₹)
                  </label>
                  <input
                    type="number"
                    min={200}
                    value={estimatedBill}
                    onChange={(e) => setEstimatedBill(Math.max(100, Number(e.target.value)))}
                    className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                  />
                </div>
                <div>
                  <label className="text-[11px] font-bold uppercase text-charcoal-600 block mb-1">
                    Apply DineCash (Max ₹{dineCashBalance})
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={dineCashBalance}
                    value={useDineCashAmt}
                    onChange={(e) => setUseDineCashAmt(Math.max(0, Number(e.target.value)))}
                    className="w-full px-3 py-2 rounded-xl bg-warm-surface border border-warm-border text-xs font-bold"
                  />
                </div>
              </div>

              {/* Friends List (4–6) */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-charcoal">
                    Friends ({friends.length} / 6 · Min 4 required)
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={friends.length >= 6}
                    onClick={handleAddFriend}
                  >
                    <Plus className="w-3.5 h-3.5" /> Add Friend
                  </Button>
                </div>
                <div className="space-y-2">
                  {friends.map((f, i) => (
                    <div key={f.id} className="flex items-center gap-2">
                      <input
                        type="text"
                        value={f.name}
                        onChange={(e) =>
                          setFriends((prev) =>
                            prev.map((x) => (x.id === f.id ? { ...x, name: e.target.value } : x))
                          )
                        }
                        className="flex-1 px-3 py-1.5 rounded-lg bg-warm-surface border border-warm-border text-xs font-semibold"
                      />
                      <select
                        aria-label={`Share weight for ${f.name}`}
                        value={f.weight}
                        onChange={(e) =>
                          setFriends((prev) =>
                            prev.map((x) =>
                              x.id === f.id ? { ...x, weight: Number(e.target.value) } : x
                            )
                          )
                        }
                        className="px-2 py-1.5 rounded-lg bg-warm-surface border border-warm-border text-xs font-bold"
                      >
                        <option value={1}>1x Share</option>
                        <option value={1.5}>1.5x Share</option>
                        <option value={2}>2x Share</option>
                      </select>
                      {i >= 4 && (
                        <button
                          type="button"
                          onClick={() => handleRemoveFriend(f.id)}
                          className="p-1.5 text-red-600 hover:bg-red-50 rounded-lg cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Split-Bill Summary & Share Invitation */}
            <div className="lg:col-span-6 bg-warm-surface rounded-2xl border border-warm-border p-5 space-y-4 flex flex-col justify-between">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-bold uppercase text-charcoal-600">
                      Estimated Per-Person Cost
                    </p>
                    <p className="text-3xl font-extrabold text-savings">
                      {formatINR(dineoutCalc.perPersonAvg)}{' '}
                      <span className="text-xs font-semibold text-charcoal-600">/ friend avg</span>
                    </p>
                  </div>
                  <div className="text-right text-xs">
                    <p className="text-charcoal-600">Net Bill: {formatINR(dineoutCalc.netPayable)}</p>
                    <p className="font-bold text-savings">
                      Group Discount: -{formatINR(dineoutCalc.groupDiscount)}
                    </p>
                  </div>
                </div>

                <div className="space-y-1.5 pt-1">
                  <p className="text-xs font-bold uppercase text-charcoal-600">
                    Split-Bill Breakdown ({selectedDineoutRest.name})
                  </p>
                  {dineoutCalc.splits.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between px-3 py-2 rounded-xl bg-white border border-warm-border text-xs font-semibold"
                    >
                      <span>
                        {s.name} ({s.weight}x)
                      </span>
                      <span className="font-extrabold text-charcoal">{formatINR(s.due)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-2.5 pt-2">
                <Button className="w-full" onClick={handleCreateOutingInvite}>
                  <Share2 className="w-4 h-4" />
                  Create &amp; Share Outing Invitation
                </Button>
                {sharedInviteCode && (
                  <div className="p-3 rounded-xl bg-savings-light border border-savings-border text-xs text-savings font-semibold">
                    Invite Code <strong>{sharedInviteCode}</strong> ready! Share: &ldquo;Weekend Dineout at{' '}
                    {selectedDineoutRest.name} ({outingSlot}) — Est.{' '}
                    {formatINR(dineoutCalc.perPersonAvg)}/person.&rdquo;
                  </div>
                )}
              </div>
            </div>
          </div>
        </Card>
      </AsyncBoundary>
    </div>
  );
};
