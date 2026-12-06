-- Mess Rescue — Module 7: Complete Order Lifecycle & Notifications Schema

CREATE TABLE IF NOT EXISTS public.lifecycle_orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_code TEXT NOT NULL UNIQUE,
  student_id UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE RESTRICT,
  restaurant_id UUID NOT NULL REFERENCES public.restaurants(id) ON DELETE RESTRICT,
  batch_id UUID REFERENCES public.meal_batches(id) ON DELETE SET NULL,
  drop_point_label TEXT NOT NULL DEFAULT 'Main Security Porch',
  delivery_slot TEXT NOT NULL DEFAULT '8:00 PM',
  items JSONB NOT NULL DEFAULT '[]'::jsonb,
  subtotal NUMERIC(10,2) NOT NULL DEFAULT 0.00 CHECK (subtotal >= 0),
  delivery_fee NUMERIC(8,2) NOT NULL DEFAULT 0.00 CHECK (delivery_fee >= 0),
  solo_delivery_fee NUMERIC(8,2) NOT NULL DEFAULT 40.00 CHECK (solo_delivery_fee >= 0),
  savings NUMERIC(8,2) NOT NULL DEFAULT 0.00 CHECK (savings >= 0),
  total_amount NUMERIC(10,2) NOT NULL DEFAULT 0.00 CHECK (total_amount >= 0),
  status TEXT NOT NULL DEFAULT 'Cart' CHECK (
    status IN (
      'Cart',
      'Waiting for batch',
      'Batch confirmed',
      'Restaurant accepted',
      'Preparing',
      'Ready for pickup',
      'Dispatched',
      'Delivered',
      'Cancelled'
    )
  ),
  payment_method TEXT NOT NULL DEFAULT 'sandbox_upi_sim',
  sandbox_txn_id TEXT,
  payment_status TEXT NOT NULL DEFAULT 'pending',
  special_instructions TEXT,
  status_history JSONB NOT NULL DEFAULT '[]'::jsonb,
  cancelled_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.order_notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  order_id UUID REFERENCES public.lifecycle_orders(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  message TEXT NOT NULL,
  event_type TEXT NOT NULL DEFAULT 'order_update',
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lifecycle_orders_student ON public.lifecycle_orders(student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_lifecycle_orders_batch ON public.lifecycle_orders(batch_id);
CREATE INDEX IF NOT EXISTS idx_order_notifications_user ON public.order_notifications(user_id, created_at DESC);

ALTER TABLE public.lifecycle_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_notifications ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS lifecycle_orders_select ON public.lifecycle_orders;
CREATE POLICY lifecycle_orders_select ON public.lifecycle_orders
  FOR SELECT USING (
    student_id = auth.uid()
    OR public.is_ops_admin()
    OR public.is_restaurant_partner_for(restaurant_id)
  );

DROP POLICY IF EXISTS lifecycle_orders_student_write ON public.lifecycle_orders;
CREATE POLICY lifecycle_orders_student_write ON public.lifecycle_orders
  FOR ALL USING (
    student_id = auth.uid()
    OR public.is_ops_admin()
    OR public.is_restaurant_partner_for(restaurant_id)
  )
  WITH CHECK (
    student_id = auth.uid()
    OR public.is_ops_admin()
    OR public.is_restaurant_partner_for(restaurant_id)
  );

DROP POLICY IF EXISTS order_notifications_own ON public.order_notifications;
CREATE POLICY order_notifications_own ON public.order_notifications
  FOR ALL USING (user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (user_id = auth.uid() OR public.is_ops_admin());
