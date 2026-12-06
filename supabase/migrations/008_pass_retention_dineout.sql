-- Mess Rescue — Module 8: Pass Subscription, Retention Rewards & Weekend Dineout Schema

CREATE TABLE IF NOT EXISTS public.retention_configs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL DEFAULT 'Campus Prototype Rewards Policy',
  weekly_pass_price NUMERIC(8,2) NOT NULL DEFAULT 29.00 CHECK (weekly_pass_price >= 0),
  monthly_pass_price NUMERIC(8,2) NOT NULL DEFAULT 99.00 CHECK (monthly_pass_price >= 0),
  pass_fee_cap NUMERIC(8,2) NOT NULL DEFAULT 9.00 CHECK (pass_fee_cap >= 0),
  pass_free_fee_min_orders INTEGER NOT NULL DEFAULT 10 CHECK (pass_free_fee_min_orders >= 1),
  student_bundle_discount_pct NUMERIC(5,2) NOT NULL DEFAULT 15.00 CHECK (student_bundle_discount_pct >= 0 AND student_bundle_discount_pct <= 80),
  referral_bonus_referrer NUMERIC(8,2) NOT NULL DEFAULT 30.00 CHECK (referral_bonus_referrer >= 0),
  referral_bonus_referee NUMERIC(8,2) NOT NULL DEFAULT 25.00 CHECK (referral_bonus_referee >= 0),
  streak_target_orders INTEGER NOT NULL DEFAULT 5 CHECK (streak_target_orders >= 1),
  streak_bonus_dinecash NUMERIC(8,2) NOT NULL DEFAULT 40.00 CHECK (streak_bonus_dinecash >= 0),
  dineout_group_discount_pct NUMERIC(5,2) NOT NULL DEFAULT 12.00 CHECK (dineout_group_discount_pct >= 0 AND dineout_group_discount_pct <= 60),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.pass_subscriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  plan_type TEXT NOT NULL CHECK (plan_type IN ('weekly', 'monthly')),
  price_paid NUMERIC(8,2) NOT NULL CHECK (price_paid >= 0),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled', 'expired')),
  auto_renew BOOLEAN NOT NULL DEFAULT TRUE,
  sandbox_txn_id TEXT,
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  expires_at TIMESTAMPTZ NOT NULL,
  cancelled_at TIMESTAMPTZ,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.student_retention_profiles (
  user_id UUID PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
  referral_code TEXT NOT NULL UNIQUE,
  referred_by_user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
  dinecash_balance NUMERIC(10,2) NOT NULL DEFAULT 0.00 CHECK (dinecash_balance >= 0),
  current_streak INTEGER NOT NULL DEFAULT 0 CHECK (current_streak >= 0),
  longest_streak INTEGER NOT NULL DEFAULT 0 CHECK (longest_streak >= 0),
  total_streak_claims INTEGER NOT NULL DEFAULT 0,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.reward_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  amount NUMERIC(10,2) NOT NULL,
  tx_type TEXT NOT NULL CHECK (tx_type IN ('credit', 'debit')),
  source TEXT NOT NULL CHECK (source IN ('referral', 'streak_bonus', 'order_cashback', 'dineout_split', 'pass_perks', 'admin_grant')),
  description TEXT NOT NULL,
  is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.weekend_dineout_groups (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  creator_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  restaurant_id UUID NOT NULL REFERENCES public.restaurants(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  outing_time_label TEXT NOT NULL,
  group_size INTEGER NOT NULL CHECK (group_size >= 4 AND group_size <= 6),
  friends JSONB NOT NULL DEFAULT '[]'::jsonb,
  estimated_bill NUMERIC(10,2) NOT NULL CHECK (estimated_bill > 0),
  dinecash_applied NUMERIC(10,2) NOT NULL DEFAULT 0.00,
  net_payable_bill NUMERIC(10,2) NOT NULL,
  per_person_cost NUMERIC(10,2) NOT NULL,
  invite_code TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'confirmed', 'cancelled')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.retention_configs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pass_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_retention_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reward_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.weekend_dineout_groups ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS retention_configs_read ON public.retention_configs;
CREATE POLICY retention_configs_read ON public.retention_configs FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS retention_configs_admin ON public.retention_configs;
CREATE POLICY retention_configs_admin ON public.retention_configs
  FOR ALL USING (public.is_ops_admin()) WITH CHECK (public.is_ops_admin());

DROP POLICY IF EXISTS pass_subs_own ON public.pass_subscriptions;
CREATE POLICY pass_subs_own ON public.pass_subscriptions
  FOR ALL USING (user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (user_id = auth.uid() OR public.is_ops_admin());

DROP POLICY IF EXISTS retention_profile_own ON public.student_retention_profiles;
CREATE POLICY retention_profile_own ON public.student_retention_profiles
  FOR ALL USING (user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (user_id = auth.uid() OR public.is_ops_admin());

DROP POLICY IF EXISTS reward_tx_own ON public.reward_transactions;
CREATE POLICY reward_tx_own ON public.reward_transactions
  FOR ALL USING (user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (user_id = auth.uid() OR public.is_ops_admin());

DROP POLICY IF EXISTS dineout_own ON public.weekend_dineout_groups;
CREATE POLICY dineout_own ON public.weekend_dineout_groups
  FOR ALL USING (creator_user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (creator_user_id = auth.uid() OR public.is_ops_admin());
