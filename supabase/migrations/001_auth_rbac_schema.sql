-- Mess Rescue — Module 1: Authentication, RBAC & Row Level Security Schema
-- Target: PostgreSQL 15+ / Supabase

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Enumerated Role & Status Types
DO $$ BEGIN
  CREATE TYPE public.app_role AS ENUM ('student', 'hostel_rep', 'restaurant_partner', 'ops_admin');
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

-- 2. Hostels
CREATE TABLE IF NOT EXISTS public.hostels (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  code TEXT NOT NULL UNIQUE,
  campus_name TEXT NOT NULL DEFAULT 'IIT Crest Campus',
  student_capacity INTEGER NOT NULL DEFAULT 300 CHECK (student_capacity > 0),
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Restaurants
CREATE TABLE IF NOT EXISTS public.restaurants (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  cuisines TEXT[] NOT NULL DEFAULT '{}',
  distance_km NUMERIC(4,2) NOT NULL DEFAULT 2.0,
  avg_prep_mins INTEGER NOT NULL DEFAULT 15,
  base_solo_delivery_fee NUMERIC(8,2) NOT NULL DEFAULT 49.00,
  min_batch_size INTEGER NOT NULL DEFAULT 5,
  max_batch_capacity INTEGER NOT NULL DEFAULT 40,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Users (1:1 with Supabase auth.users)
CREATE TABLE IF NOT EXISTS public.users (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL,
  phone TEXT,
  active_role public.app_role NOT NULL DEFAULT 'student',
  dietary_preferences JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. User Roles (Role assignments + scoped hostel/restaurant binding)
CREATE TABLE IF NOT EXISTS public.user_roles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  role public.app_role NOT NULL,
  hostel_id UUID REFERENCES public.hostels(id) ON DELETE SET NULL,
  restaurant_id UUID REFERENCES public.restaurants(id) ON DELETE SET NULL,
  is_primary BOOLEAN NOT NULL DEFAULT TRUE,
  assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (user_id, role),
  CONSTRAINT chk_hostel_rep_scope CHECK (
    role <> 'hostel_rep' OR hostel_id IS NOT NULL
  ),
  CONSTRAINT chk_restaurant_partner_scope CHECK (
    role <> 'restaurant_partner' OR restaurant_id IS NOT NULL
  )
);

-- 6. Hostel Members (Students & Reps linked to Hostels)
CREATE TABLE IF NOT EXISTS public.hostel_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  room_number TEXT,
  member_role TEXT NOT NULL DEFAULT 'student' CHECK (member_role IN ('student', 'hostel_rep')),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'pending', 'inactive')),
  joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (hostel_id, user_id)
);

-- 7. Scoped Operational Tables for RLS Enforcement
CREATE TABLE IF NOT EXISTS public.mess_menus (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE CASCADE,
  week_start_date DATE NOT NULL,
  meal_date DATE NOT NULL,
  meal_slot TEXT NOT NULL CHECK (meal_slot IN ('breakfast', 'lunch', 'snacks', 'dinner')),
  dishes JSONB NOT NULL DEFAULT '[]'::jsonb,
  extraction_status TEXT NOT NULL DEFAULT 'extracted' CHECK (extraction_status IN ('extracted', 'verified', 'failed')),
  verified_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.restaurant_menu_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  restaurant_id UUID NOT NULL REFERENCES public.restaurants(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  price NUMERIC(8,2) NOT NULL CHECK (price >= 0),
  is_veg BOOLEAN NOT NULL DEFAULT TRUE,
  is_available BOOLEAN NOT NULL DEFAULT TRUE,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.meal_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE CASCADE,
  restaurant_id UUID NOT NULL REFERENCES public.restaurants(id) ON DELETE CASCADE,
  meal_date DATE NOT NULL,
  meal_slot TEXT NOT NULL CHECK (meal_slot IN ('breakfast', 'lunch', 'snacks', 'dinner')),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('predicted', 'open', 'locked', 'confirmed', 'preparing', 'out_for_delivery', 'delivered', 'cancelled')),
  current_order_count INTEGER NOT NULL DEFAULT 0,
  current_fee_per_order NUMERIC(8,2) NOT NULL DEFAULT 40.00,
  cutoff_at TIMESTAMPTZ NOT NULL,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  batch_id UUID NOT NULL REFERENCES public.meal_batches(id) ON DELETE RESTRICT,
  student_id UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  hostel_id UUID NOT NULL REFERENCES public.hostels(id) ON DELETE RESTRICT,
  subtotal NUMERIC(10,2) NOT NULL CHECK (subtotal >= 0),
  delivery_fee NUMERIC(8,2) NOT NULL CHECK (delivery_fee >= 0),
  status TEXT NOT NULL DEFAULT 'placed' CHECK (status IN ('placed', 'confirmed', 'cancelled', 'delivered')),
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_user_roles_user ON public.user_roles(user_id);
CREATE INDEX IF NOT EXISTS idx_hostel_members_hostel ON public.hostel_members(hostel_id);
CREATE INDEX IF NOT EXISTS idx_hostel_members_user ON public.hostel_members(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_student ON public.orders(student_id);
CREATE INDEX IF NOT EXISTS idx_orders_batch ON public.orders(batch_id);
CREATE INDEX IF NOT EXISTS idx_batches_hostel ON public.meal_batches(hostel_id);
CREATE INDEX IF NOT EXISTS idx_batches_restaurant ON public.meal_batches(restaurant_id);

-- ============================================================================
-- SECURITY DEFINER HELPER FUNCTIONS (Prevent RLS Recursion)
-- ============================================================================

CREATE OR REPLACE FUNCTION public.get_my_role()
RETURNS public.app_role
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT role
  FROM public.user_roles
  WHERE user_id = auth.uid()
    AND is_primary = TRUE
  LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION public.is_ops_admin()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles
    WHERE user_id = auth.uid()
      AND role = 'ops_admin'
  );
$$;

CREATE OR REPLACE FUNCTION public.is_hostel_rep_for(target_hostel_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles
    WHERE user_id = auth.uid()
      AND role = 'hostel_rep'
      AND hostel_id = target_hostel_id
  );
$$;

CREATE OR REPLACE FUNCTION public.is_hostel_member_of(target_hostel_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.hostel_members
    WHERE user_id = auth.uid()
      AND hostel_id = target_hostel_id
      AND status = 'active'
  );
$$;

CREATE OR REPLACE FUNCTION public.is_restaurant_partner_for(target_restaurant_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles
    WHERE user_id = auth.uid()
      AND role = 'restaurant_partner'
      AND restaurant_id = target_restaurant_id
  );
$$;

-- ============================================================================
-- AUTO-PROVISION TRIGGER ON SUPABASE AUTH SIGNUP
-- ============================================================================

CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_hostel_id UUID;
  v_full_name TEXT;
  v_room TEXT;
BEGIN
  v_full_name := COALESCE(NEW.raw_user_meta_data ->> 'full_name', split_part(NEW.email, '@', 1));
  v_room := NEW.raw_user_meta_data ->> 'room_number';

  INSERT INTO public.users (id, email, full_name, active_role)
  VALUES (NEW.id, NEW.email, v_full_name, 'student')
  ON CONFLICT (id) DO NOTHING;

  -- Never trust client-supplied elevated roles on public signup; always start as student
  INSERT INTO public.user_roles (user_id, role, is_primary)
  VALUES (NEW.id, 'student', TRUE)
  ON CONFLICT (user_id, role) DO NOTHING;

  IF (NEW.raw_user_meta_data ? 'hostel_id') AND (NEW.raw_user_meta_data ->> 'hostel_id') <> '' THEN
    BEGIN
      v_hostel_id := (NEW.raw_user_meta_data ->> 'hostel_id')::UUID;
      IF EXISTS (SELECT 1 FROM public.hostels WHERE id = v_hostel_id) THEN
        INSERT INTO public.hostel_members (hostel_id, user_id, room_number, member_role, status)
        VALUES (v_hostel_id, NEW.id, v_room, 'student', 'active')
        ON CONFLICT (hostel_id, user_id) DO NOTHING;

        UPDATE public.user_roles
        SET hostel_id = v_hostel_id
        WHERE user_id = NEW.id AND role = 'student';
      END IF;
    EXCEPTION
      WHEN invalid_text_representation THEN
        NULL;
    END;
  END IF;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW
  EXECUTE FUNCTION public.handle_new_auth_user();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ============================================================================

ALTER TABLE public.hostels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.restaurants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.hostel_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mess_menus ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.restaurant_menu_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.meal_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;

-- HOSTELS: Publicly selectable for registration dropdown; Admin-only mutations
DROP POLICY IF EXISTS hostels_select_all ON public.hostels;
CREATE POLICY hostels_select_all ON public.hostels
  FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS hostels_admin_write ON public.hostels;
CREATE POLICY hostels_admin_write ON public.hostels
  FOR ALL USING (public.is_ops_admin()) WITH CHECK (public.is_ops_admin());

-- USERS: Own profile read/update (excluding role escalation); Ops Admin full; Rep reads own hostel students
DROP POLICY IF EXISTS users_select_policy ON public.users;
CREATE POLICY users_select_policy ON public.users
  FOR SELECT USING (
    id = auth.uid()
    OR public.is_ops_admin()
    OR EXISTS (
      SELECT 1 FROM public.hostel_members hm
      WHERE hm.user_id = public.users.id
        AND public.is_hostel_rep_for(hm.hostel_id)
    )
  );

DROP POLICY IF EXISTS users_update_own ON public.users;
CREATE POLICY users_update_own ON public.users
  FOR UPDATE USING (id = auth.uid() OR public.is_ops_admin())
  WITH CHECK (
    (id = auth.uid() AND active_role = (SELECT active_role FROM public.users u WHERE u.id = auth.uid()))
    OR public.is_ops_admin()
  );

-- USER_ROLES: Read own roles; ONLY Ops Admin can assign or modify roles
DROP POLICY IF EXISTS user_roles_select_own ON public.user_roles;
CREATE POLICY user_roles_select_own ON public.user_roles
  FOR SELECT USING (user_id = auth.uid() OR public.is_ops_admin());

DROP POLICY IF EXISTS user_roles_admin_manage ON public.user_roles;
CREATE POLICY user_roles_admin_manage ON public.user_roles
  FOR ALL USING (public.is_ops_admin()) WITH CHECK (public.is_ops_admin());

-- HOSTEL_MEMBERS: Student reads own membership; Hostel Rep manages ONLY assigned hostel; Admin all
DROP POLICY IF EXISTS hostel_members_select ON public.hostel_members;
CREATE POLICY hostel_members_select ON public.hostel_members
  FOR SELECT USING (
    user_id = auth.uid()
    OR public.is_hostel_rep_for(hostel_id)
    OR public.is_ops_admin()
  );

DROP POLICY IF EXISTS hostel_members_student_join ON public.hostel_members;
CREATE POLICY hostel_members_student_join ON public.hostel_members
  FOR INSERT WITH CHECK (
    (user_id = auth.uid() AND member_role = 'student')
    OR public.is_hostel_rep_for(hostel_id)
    OR public.is_ops_admin()
  );

DROP POLICY IF EXISTS hostel_members_rep_manage ON public.hostel_members;
CREATE POLICY hostel_members_rep_manage ON public.hostel_members
  FOR UPDATE USING (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  );

-- MESS_MENUS: Students read verified menus for their hostel; Rep manages assigned hostel; Admin all
DROP POLICY IF EXISTS mess_menus_select ON public.mess_menus;
CREATE POLICY mess_menus_select ON public.mess_menus
  FOR SELECT USING (
    (public.is_hostel_member_of(hostel_id) AND extraction_status = 'verified')
    OR public.is_hostel_rep_for(hostel_id)
    OR public.is_ops_admin()
  );

DROP POLICY IF EXISTS mess_menus_rep_manage ON public.mess_menus;
CREATE POLICY mess_menus_rep_manage ON public.mess_menus
  FOR ALL USING (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_hostel_rep_for(hostel_id) OR public.is_ops_admin()
  );

-- RESTAURANTS & MENU ITEMS: Authenticated users browse active items; Partner manages ONLY own restaurant
DROP POLICY IF EXISTS restaurants_select ON public.restaurants;
CREATE POLICY restaurants_select ON public.restaurants
  FOR SELECT USING (is_active = TRUE OR public.is_restaurant_partner_for(id) OR public.is_ops_admin());

DROP POLICY IF EXISTS restaurants_partner_update ON public.restaurants;
CREATE POLICY restaurants_partner_update ON public.restaurants
  FOR UPDATE USING (public.is_restaurant_partner_for(id) OR public.is_ops_admin())
  WITH CHECK (public.is_restaurant_partner_for(id) OR public.is_ops_admin());

DROP POLICY IF EXISTS restaurant_menu_select ON public.restaurant_menu_items;
CREATE POLICY restaurant_menu_select ON public.restaurant_menu_items
  FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS restaurant_menu_partner_manage ON public.restaurant_menu_items;
CREATE POLICY restaurant_menu_partner_manage ON public.restaurant_menu_items
  FOR ALL USING (
    public.is_restaurant_partner_for(restaurant_id) OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_restaurant_partner_for(restaurant_id) OR public.is_ops_admin()
  );

-- MEAL_BATCHES: Student sees batches for own hostel; Rep sees/opens for own hostel; Partner sees/updates own restaurant
DROP POLICY IF EXISTS meal_batches_select ON public.meal_batches;
CREATE POLICY meal_batches_select ON public.meal_batches
  FOR SELECT USING (
    public.is_hostel_member_of(hostel_id)
    OR public.is_hostel_rep_for(hostel_id)
    OR public.is_restaurant_partner_for(restaurant_id)
    OR public.is_ops_admin()
  );

DROP POLICY IF EXISTS meal_batches_manage ON public.meal_batches;
CREATE POLICY meal_batches_manage ON public.meal_batches
  FOR ALL USING (
    public.is_hostel_rep_for(hostel_id)
    OR public.is_restaurant_partner_for(restaurant_id)
    OR public.is_ops_admin()
  )
  WITH CHECK (
    public.is_hostel_rep_for(hostel_id)
    OR public.is_restaurant_partner_for(restaurant_id)
    OR public.is_ops_admin()
  );

-- ORDERS: Student accesses ONLY personal orders in permitted hostel; Restaurant reads ONLY orders in its batches; Admin all
DROP POLICY IF EXISTS orders_select ON public.orders;
CREATE POLICY orders_select ON public.orders
  FOR SELECT USING (
    student_id = auth.uid()
    OR public.is_ops_admin()
    OR EXISTS (
      SELECT 1 FROM public.meal_batches mb
      WHERE mb.id = public.orders.batch_id
        AND public.is_restaurant_partner_for(mb.restaurant_id)
    )
  );

DROP POLICY IF EXISTS orders_student_insert ON public.orders;
CREATE POLICY orders_student_insert ON public.orders
  FOR INSERT WITH CHECK (
    student_id = auth.uid()
    AND public.is_hostel_member_of(hostel_id)
  );

DROP POLICY IF EXISTS orders_student_cancel ON public.orders;
CREATE POLICY orders_student_cancel ON public.orders
  FOR UPDATE USING (
    student_id = auth.uid() OR public.is_ops_admin()
  )
  WITH CHECK (
    student_id = auth.uid() OR public.is_ops_admin()
  );
