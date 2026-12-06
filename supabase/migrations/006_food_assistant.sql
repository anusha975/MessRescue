-- Mess Rescue — Module 6: Grounded AI Food Recommendation Assistant Schema

ALTER TABLE public.restaurant_menu_items
  ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '',
  ADD COLUMN IF NOT EXISTS category TEXT DEFAULT 'Meals',
  ADD COLUMN IF NOT EXISTS spice_level TEXT NOT NULL DEFAULT 'medium'
    CHECK (spice_level IN ('mild', 'medium', 'spicy')),
  ADD COLUMN IF NOT EXISTS dietary_tags JSONB NOT NULL DEFAULT '[]'::jsonb,
  ADD COLUMN IF NOT EXISTS prep_time_mins INTEGER NOT NULL DEFAULT 15;

CREATE TABLE IF NOT EXISTS public.assistant_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  hostel_id UUID REFERENCES public.hostels(id) ON DELETE SET NULL,
  query_text TEXT NOT NULL,
  extracted_constraints JSONB NOT NULL DEFAULT '{}'::jsonb,
  recommended_dish_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  parser_source TEXT NOT NULL DEFAULT 'deterministic_fallback',
  fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assistant_messages_user
  ON public.assistant_messages(user_id, created_at DESC);

ALTER TABLE public.assistant_messages ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS assistant_messages_own ON public.assistant_messages;
CREATE POLICY assistant_messages_own ON public.assistant_messages
  FOR ALL USING (user_id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (user_id = auth.uid() OR public.is_ops_admin());
