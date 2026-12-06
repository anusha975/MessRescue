# Mess Rescue — REST & WebSocket API Documentation

All endpoints are served under `/api/v1` (with convenience aliases under `/api` for domain engines) and interactive OpenAPI documentation is available at `GET /docs` and `GET /redoc`.

Protected routes require `Authorization: Bearer <supabase_jwt>` and enforce role & tenant/hostel RBAC scoping.

---

## 1. System & Health
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Liveness check returning service name, `APP_ENV`, and Supabase config flag |
| `GET` | `/health/ready` | Public | Readiness check executing `SELECT 1` against async DB session with latency (`503` on failure) |

---

## 2. Authentication & RBAC (`/api/v1/auth`, `/api/v1/rbac`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | Student signup with mandatory `hostel_id` and `room_number` |
| `POST` | `/api/v1/auth/login` | Public | Email/password login returning JWT session and `redirect_path` |
| `POST` | `/api/v1/auth/refresh` | Public | Exchange refresh token for fresh access token |
| `POST` | `/api/v1/auth/password-reset` | Public | Trigger Supabase password recovery email |
| `POST` | `/api/v1/auth/logout` | Authenticated | Revoke current Supabase session |
| `GET` | `/api/v1/auth/me` | All Roles | Current user profile + assigned hostel/restaurant context |
| `PATCH` | `/api/v1/auth/me` | All Roles | Update profile (`full_name`, `phone`, `dietary_preferences`, `room_number`) |
| `GET` | `/api/v1/hostels` | All Roles | List available hostels (scoped for students/reps) |
| `GET` | `/api/v1/restaurants` | All Roles | List partner restaurants |
| `GET` | `/api/v1/rbac/student/orders` | `student`, `ops_admin` | Personal scoped student order feed |
| `GET` | `/api/v1/rbac/hostel-rep/members` | `hostel_rep`, `ops_admin` | Members belonging to assigned hostel |
| `GET` | `/api/v1/rbac/restaurant/orders` | `restaurant_partner`, `ops_admin` | Orders belonging to partner's restaurant |
| `GET` | `/api/v1/rbac/admin/overview` | `ops_admin` | Admin RBAC operational directory overview |

---

## 3. AI Mess Menu Intelligence (`/api/v1/menus`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/menus/extract` | `hostel_rep`, `ops_admin` | Upload JPG/PNG/PDF (`MAX_MENU_UPLOAD_MB` + magic-byte signature validation) into unverified draft JSON |
| `POST` | `/api/v1/menus/{upload_id}/validate` | `hostel_rep`, `ops_admin` | Re-run validator detecting missing days, duplicate dishes, and veg/non-veg mismatches |
| `PUT` | `/api/v1/menus/{upload_id}/verify` | `hostel_rep`, `ops_admin` | Human-in-the-loop edit & publish verified menu (blocked with `422` if validation errors remain) |
| `GET` | `/api/v1/menus/drafts` | `hostel_rep`, `ops_admin` | List extracted/unverified menu drafts for hostel |
| `GET` | `/api/v1/menus` | `student`, `hostel_rep`, `ops_admin` | Read verified published weekly menu slots |

---

## 4. ML Skip-Risk Prediction Engine (`/api/predictions`, `/api/v1/predictions`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/api/predictions/skip-risk` | `student`, `hostel_rep`, `ops_admin` | Predict skip probability, risk tier (`Low`/`Medium`/`High`), expected demand & batch-open timing |
| `GET` | `/api/predictions/evaluation` | `student`, `hostel_rep`, `ops_admin` | Compare Logistic Regression, Random Forest & Gradient Boosting metrics (Precision, Recall, F1, ROC-AUC, Confusion Matrix) |
| `POST` | `/api/predictions/retrain` | `ops_admin` | Retrain & persist baseline classifier artifact |
| `GET` | `/api/predictions/history` | `student`, `hostel_rep`, `ops_admin` | Paginated (`limit`) prediction history scoped to hostel |
| `PATCH` | `/api/predictions/{prediction_id}/actuals` | `hostel_rep`, `ops_admin` | Record observed skip counts for calibration feedback |

---

## 5. Pooled Ordering Engine (`/api/batches`, `/api/v1/batches`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/batches` | All Roles | List scoped batches with `limit`/`offset` pagination and bulk-hydrated counts |
| `POST` | `/api/batches` | `hostel_rep`, `restaurant_partner`, `ops_admin` | Open single-restaurant, single-hostel, single-slot batch |
| `GET` | `/api/batches/{batch_id}` | All Roles | Fetch live participant counter, countdown seconds, and active fee |
| `POST` | `/api/batches/{batch_id}/join` | `student`, `ops_admin` | Concurrency-safe join (row lock + partial unique constraint blocking duplicates and cross-restaurant items) |
| `PUT` | `/api/batches/{batch_id}/order` | `student` | Update quantities/items prior to cutoff |
| `POST` | `/api/batches/{batch_id}/cancel` | All Roles | Cancel personal order before cutoff (recalculates pool) or cancel entire batch (staff roles) |
| `POST` | `/api/batches/{batch_id}/close` | `hostel_rep`, `restaurant_partner`, `ops_admin` | Evaluate minimum threshold -> `Confirmed` or `Failed` regular-delivery fallback |
| `WS` | `/api/batches/{batch_id}/ws?token=<jwt>` | Scoped Roles | Authenticated WebSocket stream pushing live batch counter & fee updates |

---

## 6. Dynamic Delivery Fee Engine (`/api/fees`, `/api/v1/fees`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/fees/policies` | All Roles | Inspect configured delivery fee policies |
| `POST` | `/api/fees/policies` | `ops_admin` | Create configurable restaurant/hostel/slot fee policy |
| `POST` | `/api/fees/calculate` | All Roles | Compute transparent fee breakdown (`solo_delivery_cost`, `student_delivery_fee`, `swiggy_subsidy`, `savings_per_student`) |

---

## 7. AI Food Recommendation Assistant (`/api/assistant`, `/api/v1/assistant`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/assistant/recommend` | `student`, `hostel_rep`, `ops_admin` | Natural-language query extraction + grounded DB menu & open-pool matching |
| `GET` | `/api/v1/assistant/history` | `student`, `hostel_rep`, `ops_admin` | User recommendation history |

---

## 8. Order Lifecycle & Sandbox Checkout (`/api/orders`, `/api/v1/orders`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/api/orders/cart` | `student` | Create/update restaurant-specific Cart |
| `GET` | `/api/orders/cart` | `student` | Fetch active student Cart |
| `POST` | `/api/orders/checkout` | `student` | Sandbox payment authorization (`sandbox_upi_sim` etc.) + atomic batch join (`Waiting for batch`) |
| `GET` | `/api/orders` | All Roles | Paginated (`limit`/`offset`) role-scoped order history |
| `GET` | `/api/orders/{order_id}` | All Roles | Detailed order status timeline & cancellation eligibility |
| `PATCH` | `/api/orders/{order_id}/status` | Staff/Partner Roles | Validated state transitions (`Batch confirmed -> Restaurant accepted -> Preparing -> Ready for pickup -> Dispatched -> Delivered`) |
| `POST` | `/api/orders/{order_id}/cancel` | Scoped Owners/Staff | Role-scoped pre-cutoff cancellation with sandbox refund and pool recalculation |
| `GET` | `/api/orders/notifications/me` | All Roles | Personal order/pool notifications |
| `PATCH` | `/api/orders/notifications/{notif_id}/read` | All Roles | Mark notification read |

---

## 9. Mess Rescue Pass, Retention & Dineout (`/api/retention`, `/api/v1/retention`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/retention/config` | All Roles | Read configurable pass pricing, referral bonuses & streak rules |
| `PUT` | `/api/retention/config` | `ops_admin` | Update retention & rewards parameters |
| `GET` | `/api/retention/me` | `student`, `ops_admin` | Subscription status, expiry, referral code, DineCash balance & streak progress |
| `POST` | `/api/retention/pass/subscribe` | `student`, `ops_admin` | Simulated weekly/monthly pass checkout |
| `POST` | `/api/retention/pass/renew` | `student`, `ops_admin` | Renew subscription |
| `POST` | `/api/retention/pass/cancel` | `student`, `ops_admin` | Cancel auto-renewal |
| `POST` | `/api/retention/referrals/apply` | `student`, `ops_admin` | Redeem friend referral code for simulated DineCash |
| `POST` | `/api/retention/streaks/record` | `student`, `ops_admin` | Record streak progress & reward payout |
| `POST` | `/api/retention/dineout/groups` | `student`, `ops_admin` | Create 4–6 friend Weekend Dineout split-bill outing |
| `GET` | `/api/retention/dineout/groups` | `student`, `ops_admin` | List Dineout outings |

---

## 10. Swiggy Operations Analytics (`/api/analytics`, `/api/v1/analytics`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/analytics/ops-dashboard` | `ops_admin` | Full 6-section operational metrics with date/hostel/restaurant filters |
| `GET` | `/api/v1/analytics/export-csv` | `ops_admin` | Download filtered analytics CSV report |
| `POST` | `/api/v1/analytics/seed-demo` | `ops_admin` | Populate idempotent `is_demo=true` evaluation records |

---

## 11. Swiggy MCP Integration Proxy (`/api/mcp`, `/api/v1/mcp`)
| Method | Path | Allowed Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/mcp/status` | All Roles | Report `live_swiggy_mcp` vs `mock_swiggy_mcp_adapter`, v1 cap (`INR 1000`), and boundaries |
| `GET` | `/api/v1/mcp/tools` | All Roles | Inspect live or documented Swiggy MCP tools (`/food`, `/dineout`) |
| `GET` | `/api/v1/mcp/addresses` | `student`, `hostel_rep`, `ops_admin` | Saved address lookup (`get_addresses`) |
| `GET` | `/api/v1/mcp/restaurants` | All Roles | Restaurant discovery (`search_restaurants`) |
| `GET` | `/api/v1/mcp/restaurants/{restaurant_id}/menu` | All Roles | Category-paginated menu browse (`get_restaurant_menu`) |
| `GET` | `/api/v1/mcp/menu/search` | All Roles | Dish search (`search_menu`) |
| `POST` / `GET` / `DELETE` | `/api/v1/mcp/cart` | `student`, `hostel_rep`, `ops_admin` | Single-user cart updates (`update_food_cart -> get_food_cart`) and flush |
| `POST` | `/api/v1/mcp/order` | `student`, `hostel_rep`, `ops_admin` | Confirmation-gated (`userConfirmed=true`), cap-checked (`<= INR 1000`) order execution |
