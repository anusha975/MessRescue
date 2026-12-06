-- Mess Rescue — Module 10: Production Performance Indexes & Integrity Hardening
-- Idempotent PostgreSQL indexes for high-concurrency meal windows.

CREATE INDEX IF NOT EXISTS idx_meal_batches_hostel_status_date
  ON public.meal_batches (hostel_id, status, meal_date);

CREATE INDEX IF NOT EXISTS idx_meal_batches_restaurant_status
  ON public.meal_batches (restaurant_id, status);

CREATE INDEX IF NOT EXISTS idx_lifecycle_orders_student_created
  ON public.lifecycle_orders (student_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_lifecycle_orders_restaurant_status
  ON public.lifecycle_orders (restaurant_id, status);

CREATE INDEX IF NOT EXISTS idx_order_notifications_user_unread
  ON public.order_notifications (user_id, is_read, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_skip_predictions_hostel_date_slot
  ON public.skip_predictions (hostel_id, meal_date, meal_slot);
