-- Mess Rescue — Demo Seed Data for Hostels & Partner Restaurants (is_demo = TRUE)
-- Run after 001_auth_rbac_schema.sql

INSERT INTO public.hostels (id, name, code, campus_name, student_capacity, latitude, longitude, is_demo)
VALUES
  ('11111111-1111-1111-1111-111111111101', 'Nilgiri Hostel (Block A & B)', 'NLG-AB', 'IIT Crest Campus', 480, 12.9916, 80.2336, TRUE),
  ('11111111-1111-1111-1111-111111111102', 'Sahyadri Residency', 'SHY-02', 'IIT Crest Campus', 360, 12.9930, 80.2361, TRUE),
  ('11111111-1111-1111-1111-111111111103', 'Vindhya Towers (PG & Senior)', 'VND-PG', 'IIT Crest Campus', 320, 12.9898, 80.2380, TRUE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO public.restaurants (id, name, cuisines, distance_km, avg_prep_mins, base_solo_delivery_fee, min_batch_size, max_batch_capacity, is_active, is_demo)
VALUES
  ('22222222-2222-2222-2222-222222222201', 'Deccan Handi & Biryani', ARRAY['Hyderabadi', 'North Indian', 'Kebabs'], 2.1, 18, 49.00, 5, 40, TRUE, TRUE),
  ('22222222-2222-2222-2222-222222222202', 'Wok & Roll Express', ARRAY['Pan-Asian', 'Bowls', 'Momos'], 1.7, 14, 45.00, 5, 35, TRUE, TRUE),
  ('22222222-2222-2222-2222-222222222203', 'Dilli Tandoor & Thali Co.', ARRAY['North Indian', 'Thalis', 'Rolls'], 2.6, 20, 52.00, 6, 45, TRUE, TRUE),
  ('22222222-2222-2222-2222-222222222204', 'BowlCraft Macro Kitchen', ARRAY['Healthy', 'Salads', 'High-Protein'], 1.9, 15, 45.00, 4, 30, TRUE, TRUE)
ON CONFLICT (id) DO NOTHING;

-- Note on Demo Role Accounts:
-- Create the 4 role users in Supabase Auth (Authentication -> Users -> Add User) or via backend/seed_demo_auth.py:
--   1. student@messrescue.demo    -> role 'student', hostel NLG-AB
--   2. rep@messrescue.demo        -> role 'hostel_rep', hostel NLG-AB
--   3. partner@messrescue.demo    -> role 'restaurant_partner', restaurant Deccan Handi
--   4. admin@messrescue.demo      -> role 'ops_admin'
-- Then promote elevated roles using SQL (or service-role script):
--   UPDATE public.users SET active_role = 'hostel_rep' WHERE email = 'rep@messrescue.demo';
--   INSERT INTO public.user_roles (user_id, role, hostel_id, is_primary) ...
