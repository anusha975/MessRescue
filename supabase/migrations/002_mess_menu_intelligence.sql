-- Mess Rescue — Module 2: AI-Powered Mess Menu Intelligence Schema & RLS
-- Extends 001_auth_rbac_schema.sql

CREATE TABLE IF NOT EXISTS public.mess_menu_uploads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE CASCADE,
  uploaded_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  file_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  week_start_date DATE NOT NULL,
  extraction_status TEXT NOT NULL DEFAULT 'extracted' CHECK (extraction_status IN ('extracted', 'verified', 'failed')),
  extractor_provider TEXT NOT NULL DEFAULT 'gemini_vision',
  avg_confidence NUMERIC(4,3) NOT NULL DEFAULT 0.0,
  validation_report JSONB NOT NULL DEFAULT '{}'::jsonb,
  raw_ai_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  verified_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  verified_at TIMESTAMPTZ,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.mess_menus
  ADD COLUMN IF NOT EXISTS upload_id UUID REFERENCES public.mess_menu_uploads(id) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS day_of_week TEXT,
  ADD COLUMN IF NOT EXISTS day_index INTEGER,
  ADD COLUMN IF NOT EXISTS category TEXT DEFAULT 'vegetarian' CHECK (category IN ('vegetarian', 'non_vegetarian')),
  ADD COLUMN IF NOT EXISTS ai_confidence NUMERIC(4,3) DEFAULT 0.90,
  ADD COLUMN IF NOT EXISTS is_edited BOOLEAN NOT NULL DEFAULT FALSE,
  ADD COLUMN IF NOT EXISTS verified_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_mess_menu_uploads_hostel ON public.mess_menu_uploads(hostel_id, week_start_date DESC);
CREATE INDEX IF NOT EXISTS idx_mess_menus_upload ON public.mess_menus(upload_id);
CREATE INDEX IF NOT EXISTS idx_mess_menus_hostel_status ON public.mess_menus(hostel_id, extraction_status);

ALTER TABLE public.mess_menu_uploads ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS mess_menu_uploads_select ON public.mess_menu_uploads;
CREATE POLICY mess_menu_uploads_select ON public.mess_menu_uploads
  FOR SELECT USING (
    public.is_hostel_rep_for(hostel_id)
    OR public.is_ops_admin()
    OR (public.is_hostel_member_of(hostel_id) AND extraction_status = 'verified')
  );

DROP POLICY IF EXISTS mess_menu_uploads_rep_manage ON public.mess_menu_uploads;
CREATE POLICY mess_menu_uploads_rep_manage ON public.mess_menu_uploads
  FOR ALL USING (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  );
