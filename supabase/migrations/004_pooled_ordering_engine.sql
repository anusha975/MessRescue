-- Mess Rescue — Module 4: Pooled Ordering Engine & Realtime Schema

ALTER TABLE public.meal_batches
  ADD COLUMN IF NOT EXISTS delivery_slot TEXT NOT NULL DEFAULT '8:00 PM',
  ADD COLUMN IF NOT EXISTS drop_point_label TEXT NOT NULL DEFAULT 'Main Security Porch',
  ADD COLUMN IF NOT EXISTS min_orders_threshold INTEGER NOT NULL DEFAULT 5,
  ADD COLUMN IF NOT EXISTS target_orders INTEGER NOT NULL DEFAULT 20,
  ADD COLUMN IF NOT EXISTS max_capacity INTEGER NOT NULL DEFAULT 35,
  ADD COLUMN IF NOT EXISTS base_solo_fee NUMERIC(8,2) NOT NULL DEFAULT 49.00,
  ADD COLUMN IF NOT EXISTS rider_trip_id TEXT,
  ADD COLUMN IF NOT EXISTS failure_reason TEXT,
  ADD COLUMN IF NOT EXISTS created_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

-- Drop legacy status check if present and allow Filling / Confirmed / Failed / Cancelled
ALTER TABLE public.meal_batches DROP CONSTRAINT IF EXISTS meal_batches_status_check;
ALTER TABLE public.meal_batches
  ADD CONSTRAINT meal_batches_status_check
  CHECK (status IN ('Filling', 'Confirmed', 'Failed', 'Cancelled', 'predicted', 'open', 'locked', 'confirmed', 'preparing', 'out_for_delivery', 'delivered', 'cancelled'));

CREATE TABLE IF NOT EXISTS public.batch_orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  batch_id UUID NOT NULL REFERENCES public.meal_batches(id) ON DELETE CASCADE,
  student_id UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  restaurant_id UUID NOT NULL REFERENCES public.restaurants(id) ON DELETE RESTRICT,
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE RESTRICT,
  items JSONB NOT NULL DEFAULT '[]'::jsonb,
  subtotal NUMERIC(10,2) NOT NULL CHECK (subtotal >= 0),
  delivery_fee NUMERIC(8,2) NOT NULL CHECK (delivery_fee >= 0),
  fulfillment_mode TEXT NOT NULL DEFAULT 'pooled_batch' CHECK (fulfillment_mode IN ('pooled_batch', 'regular_delivery_fallback', 'cancelled')),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'confirmed', 'fallback_regular', 'cancelled')),
  special_instructions TEXT,
  cancelled_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Prevent duplicate active orders by the same student in the same batch under race conditions
CREATE UNIQUE INDEX IF NOT EXISTS uq_batch_orders_active_student
  ON public.batch_orders(batch_id, student_id)
  WHERE status IN ('active', 'confirmed');

CREATE INDEX IF NOT EXISTS idx_batch_orders_batch_status ON public.batch_orders(batch_id, status);
CREATE INDEX IF NOT EXISTS idx_batch_orders_student ON public.batch_orders(student_id);

ALTER TABLE public.batch_orders ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS batch_orders_select ON public.batch_orders;
CREATE POLICY batch_orders_select ON public.batch_orders
  FOR SELECT USING (
    student_id = auth.uid()
    OR public.is_ops_admin()
    OR public.is_restaurant_partner_for(restaurant_id)
  );

DROP POLICY IF EXISTS batch_orders_student_insert ON public.batch_orders;
CREATE POLICY batch_orders_student_insert ON public.batch_orders
  FOR INSERT WITH CHECK (
    student_id = auth.uid()
    AND public.is_hostel_member_of(hostel_id)
  );

DROP POLICY IF EXISTS batch_orders_student_update ON public.batch_orders;
CREATE POLICY batch_orders_student_update ON public.batch_orders
  FOR UPDATE USING (
    student_id = auth.uid() OR public.is_ops_admin()
  )
  WITH CHECK (
    student_id = auth.uid() OR public.is_ops_admin()
  );

-- Enable Supabase Realtime replication for live pool counter & order status updates
DO $$
BEGIN
  ALTER PUBLICATION supabase_realtime ADD TABLE public.meal_batches;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$
BEGIN
  ALTER PUBLICATION supabase_realtime ADD TABLE public.batch_orders;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
