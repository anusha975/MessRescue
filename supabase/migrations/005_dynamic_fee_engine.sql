-- Mess Rescue — Module 5: Configurable Dynamic Delivery Fee Engine Schema

CREATE TABLE IF NOT EXISTS public.fee_policies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  restaurant_id UUID REFERENCES public.restaurants(id) ON DELETE CASCADE,
  hostel_id UUID REFERENCES public.hostels(id) ON DELETE CASCADE,
  delivery_slot TEXT,
  solo_delivery_cost NUMERIC(8,2) NOT NULL DEFAULT 35.00 CHECK (solo_delivery_cost >= 0),
  total_batch_rider_cost NUMERIC(8,2) NOT NULL DEFAULT 100.00 CHECK (total_batch_rider_cost >= 0),
  min_guaranteed_batch_size INTEGER NOT NULL DEFAULT 5 CHECK (min_guaranteed_batch_size >= 1),
  swiggy_promo_subsidy_per_order NUMERIC(8,2) NOT NULL DEFAULT 0.00 CHECK (swiggy_promo_subsidy_per_order >= 0),
  pro_pass_free_threshold INTEGER NOT NULL DEFAULT 10 CHECK (pro_pass_free_threshold >= 1),
  pro_pass_fee_cap NUMERIC(8,2) NOT NULL DEFAULT 9.00 CHECK (pro_pass_fee_cap >= 0),
  semester_pass_free_threshold INTEGER NOT NULL DEFAULT 5 CHECK (semester_pass_free_threshold >= 1),
  semester_pass_fee_cap NUMERIC(8,2) NOT NULL DEFAULT 5.00 CHECK (semester_pass_fee_cap >= 0),
  minimum_guarantee_mode TEXT NOT NULL DEFAULT 'fallback_to_solo_on_failure'
    CHECK (minimum_guarantee_mode IN ('fallback_to_solo_on_failure', 'platform_absorbs_shortfall')),
  is_default BOOLEAN NOT NULL DEFAULT FALSE,
  is_demo_assumption BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fee_policies_scope
  ON public.fee_policies(restaurant_id, hostel_id, delivery_slot);

ALTER TABLE public.fee_policies ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS fee_policies_select ON public.fee_policies;
CREATE POLICY fee_policies_select ON public.fee_policies
  FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS fee_policies_admin_write ON public.fee_policies;
CREATE POLICY fee_policies_admin_write ON public.fee_policies
  FOR ALL USING (public.is_ops_admin()) WITH CHECK (public.is_ops_admin());

INSERT INTO public.fee_policies (
  name,
  solo_delivery_cost,
  total_batch_rider_cost,
  min_guaranteed_batch_size,
  swiggy_promo_subsidy_per_order,
  pro_pass_free_threshold,
  pro_pass_fee_cap,
  semester_pass_free_threshold,
  semester_pass_fee_cap,
  minimum_guarantee_mode,
  is_default,
  is_demo_assumption
)
SELECT
  'Campus Demo Default Policy',
  35.00,
  100.00,
  5,
  0.00,
  10,
  9.00,
  5,
  5.00,
  'fallback_to_solo_on_failure',
  TRUE,
  TRUE
WHERE NOT EXISTS (SELECT 1 FROM public.fee_policies WHERE is_default = TRUE);
