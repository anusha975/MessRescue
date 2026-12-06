-- Mess Rescue — Module 3: Skip-Risk Prediction Engine & History Schema

CREATE TABLE IF NOT EXISTS public.skip_predictions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE CASCADE,
  meal_label TEXT NOT NULL,
  day_of_week TEXT NOT NULL,
  meal_slot TEXT NOT NULL CHECK (meal_slot IN ('breakfast', 'lunch', 'evening_snacks', 'dinner')),
  menu_items JSONB NOT NULL DEFAULT '[]'::jsonb,
  skip_probability NUMERIC(5,4) NOT NULL,
  risk_level TEXT NOT NULL CHECK (risk_level IN ('Low', 'Medium', 'High')),
  predicted_demand INTEGER NOT NULL CHECK (predicted_demand >= 0),
  recommended_batch_opening_time TEXT NOT NULL,
  recommendation TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  is_demo_baseline BOOLEAN NOT NULL DEFAULT TRUE,
  input_features JSONB NOT NULL DEFAULT '{}'::jsonb,
  actual_skip_count INTEGER,
  actual_backup_orders INTEGER,
  created_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_skip_predictions_hostel_created
  ON public.skip_predictions(hostel_id, created_at DESC);

ALTER TABLE public.skip_predictions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS skip_predictions_select ON public.skip_predictions;
CREATE POLICY skip_predictions_select ON public.skip_predictions
  FOR SELECT USING (
    public.is_hostel_member_of(hostel_id)
    OR public.is_hostel_rep_for(hostel_id)
    OR public.is_ops_admin()
  );

DROP POLICY IF EXISTS skip_predictions_write ON public.skip_predictions;
CREATE POLICY skip_predictions_write ON public.skip_predictions
  FOR ALL USING (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  );
