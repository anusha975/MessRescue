-- Mess Rescue — Module 9: Swiggy Operations Dashboard & Pilot Cohort Tracking

ALTER TABLE public.hostels
  ADD COLUMN IF NOT EXISTS pilot_cohort TEXT NOT NULL DEFAULT 'test'
    CHECK (pilot_cohort IN ('test', 'control', 'unassigned'));

ALTER TABLE public.meal_batches
  ADD COLUMN IF NOT EXISTS fill_duration_mins INTEGER,
  ADD COLUMN IF NOT EXISTS actual_prep_mins INTEGER;

CREATE INDEX IF NOT EXISTS idx_hostels_pilot_cohort ON public.hostels(pilot_cohort);
CREATE INDEX IF NOT EXISTS idx_meal_batches_date ON public.meal_batches(meal_date);
