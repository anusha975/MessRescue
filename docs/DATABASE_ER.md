# Mess Rescue — Database Entity-Relationship (ER) Diagram

All entities, primary/foreign keys, and constraints below correspond directly to the PostgreSQL schema across [`supabase/migrations/001`–`010`](../supabase/migrations/) and backend SQLAlchemy models (`backend/app/models/`).

```mermaid
erDiagram
    HOSTELS {
        uuid id PK
        text name
        text code UK
        text campus_name
        int student_capacity
        float latitude
        float longitude
        bool is_demo
    }

    USERS {
        uuid id PK
        text email UK
        text full_name
        text phone
        app_role active_role
        jsonb dietary_preferences
        bool is_active
        bool is_demo
    }

    USER_ROLES {
        uuid id PK
        uuid user_id FK
        app_role role
        uuid hostel_id FK
        uuid restaurant_id FK
        bool is_primary
    }

    HOSTEL_MEMBERS {
        uuid id PK
        uuid hostel_id FK
        uuid user_id FK
        text room_number
        text member_role
        text status
    }

    RESTAURANTS {
        uuid id PK
        text name
        text_arr cuisines
        numeric distance_km
        int avg_prep_mins
        numeric base_solo_delivery_fee
        int min_batch_size
        int max_batch_capacity
        bool is_active
        bool is_demo
    }

    RESTAURANT_MENU_ITEMS {
        uuid id PK
        uuid restaurant_id FK
        text name
        numeric price
        bool is_veg
        text spice_level
        jsonb dietary_tags
        bool is_available
    }

    MESS_MENU_UPLOADS {
        uuid id PK
        uuid hostel_id FK
        uuid uploaded_by FK
        date week_start_date
        text extraction_status
        text extractor_provider
        float avg_confidence
        jsonb validation_report
        uuid verified_by FK
    }

    MESS_MENU_SLOTS {
        uuid id PK
        uuid upload_id FK
        uuid hostel_id FK
        date week_start_date
        text day_of_week
        text meal_slot
        jsonb items
        text category
        bool is_verified
    }

    SKIP_PREDICTIONS {
        uuid id PK
        uuid hostel_id FK
        text meal_label
        text day_of_week
        text meal_slot
        float skip_probability
        text risk_level
        int predicted_demand
        text model_name
        int actual_skips
        uuid created_by FK
    }

    MEAL_BATCHES {
        uuid id PK
        uuid hostel_id FK
        uuid restaurant_id FK
        date meal_date
        text meal_slot
        text delivery_slot
        text drop_point_label
        text status
        int min_orders_threshold
        int target_orders
        int max_capacity
        int current_order_count
        numeric base_solo_fee
        numeric current_fee_per_order
        timestamptz cutoff_at
    }

    BATCH_ORDERS {
        uuid id PK
        uuid batch_id FK
        uuid student_id FK
        uuid restaurant_id FK
        uuid hostel_id FK
        jsonb items
        numeric subtotal
        numeric delivery_fee
        text fulfillment_mode
        text status
    }

    LIFECYCLE_ORDERS {
        uuid id PK
        text order_code UK
        uuid student_id FK
        uuid hostel_id FK
        uuid restaurant_id FK
        uuid batch_id FK
        text drop_point_label
        text delivery_slot
        numeric subtotal
        numeric delivery_fee
        numeric savings
        numeric total_amount
        text status
        text sandbox_txn_id
    }

    ORDER_NOTIFICATIONS {
        uuid id PK
        uuid user_id FK
        uuid order_id FK
        text title
        text event_type
        bool is_read
    }

    FEE_POLICIES {
        uuid id PK
        text name
        uuid restaurant_id FK
        uuid hostel_id FK
        text delivery_slot
        numeric total_batch_delivery_cost
        numeric pass_fee_discount_pct
        numeric swiggy_promo_subsidy
        bool is_default
    }

    PASS_SUBSCRIPTIONS {
        uuid id PK
        uuid user_id FK
        text plan_type
        numeric price_paid
        text status
        timestamptz expires_at
    }

    STUDENT_RETENTION_PROFILES {
        uuid user_id PK
        text referral_code UK
        uuid referred_by_user_id FK
        numeric dinecash_balance
        int current_streak
        int longest_streak
    }

    REWARD_TRANSACTIONS {
        uuid id PK
        uuid user_id FK
        numeric amount
        text tx_type
        text source
        bool is_simulated
    }

    WEEKEND_DINEOUT_GROUPS {
        uuid id PK
        uuid creator_user_id FK
        uuid restaurant_id FK
        int group_size
        numeric estimated_bill
        numeric per_person_cost
        text invite_code UK
        text status
    }

    ASSISTANT_MESSAGES {
        uuid id PK
        uuid user_id FK
        uuid hostel_id FK
        text query
        jsonb recommendations
        text provider
    }

    HOSTELS ||--o{ HOSTEL_MEMBERS : "enrolls"
    USERS ||--o{ HOSTEL_MEMBERS : "joins"
    USERS ||--o{ USER_ROLES : "assigned"
    HOSTELS ||--o{ USER_ROLES : "scopes"
    RESTAURANTS ||--o{ USER_ROLES : "scopes"
    RESTAURANTS ||--o{ RESTAURANT_MENU_ITEMS : "offers"
    HOSTELS ||--o{ MESS_MENU_UPLOADS : "receives"
    MESS_MENU_UPLOADS ||--o{ MESS_MENU_SLOTS : "publishes"
    HOSTELS ||--o{ SKIP_PREDICTIONS : "forecasts"
    HOSTELS ||--o{ MEAL_BATCHES : "receives"
    RESTAURANTS ||--o{ MEAL_BATCHES : "fulfills"
    MEAL_BATCHES ||--o{ BATCH_ORDERS : "pools"
    USERS ||--o{ BATCH_ORDERS : "places"
    USERS ||--o{ LIFECYCLE_ORDERS : "owns"
    MEAL_BATCHES ||--o{ LIFECYCLE_ORDERS : "groups"
    LIFECYCLE_ORDERS ||--o{ ORDER_NOTIFICATIONS : "emits"
    USERS ||--o{ PASS_SUBSCRIPTIONS : "subscribes"
    USERS ||--|| STUDENT_RETENTION_PROFILES : "tracks"
    USERS ||--o{ REWARD_TRANSACTIONS : "earns"
    USERS ||--o{ WEEKEND_DINEOUT_GROUPS : "organizes"
    RESTAURANTS ||--o{ WEEKEND_DINEOUT_GROUPS : "hosts"
    USERS ||--o{ ASSISTANT_MESSAGES : "queries"
```

## Key Database Integrity & RLS Enforcement
1. **Partial Unique Concurrency Index**: `uq_batch_orders_active_student` on `batch_orders(batch_id, student_id) WHERE status IN ('active', 'confirmed')` prevents duplicate active participation under concurrent joins while permitting re-joining after cancellation.
2. **Role Scope Constraints**: `chk_hostel_rep_scope` and `chk_restaurant_partner_scope` ensure every hostel rep maps to a valid `hostel_id` and every restaurant partner maps to a valid `restaurant_id`.
3. **Row Level Security**: Enabled across user-facing Supabase tables (`hostel_members`, `mess_menus`, `batch_orders`, `lifecycle_orders`, `order_notifications`, `pass_subscriptions`, `reward_transactions`, `retention_configs`).
4. **Hot-Path Performance Indexes (`010_production_indexes_and_hardening.sql`)**: Composite indexes cover `(hostel_id, status, meal_date)`, `(student_id, created_at DESC)`, `(restaurant_id, status)`, `(user_id, is_read, created_at DESC)`, and `(hostel_id, meal_date, meal_slot)`.
