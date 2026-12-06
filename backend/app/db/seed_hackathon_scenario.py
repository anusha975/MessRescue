from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assistant_models import RestaurantMenuItemRecord
from app.models.auth_models import Hostel, HostelMember, Restaurant, User, UserRoleAssignment


async def seed_hackathon_100_student_scenario(db: AsyncSession) -> dict:
    """Seed 1 hostel, 100 registered students, and 3 partner restaurants for hackathon evaluation."""
    existing = (
        await db.execute(select(Hostel.id).where(Hostel.id == "h-hack-nilgiri"))
    ).scalar_one_or_none()
    if existing is not None:
        return {"seeded": False, "students": 100, "hostels": 1, "restaurants": 3}

    hostel = Hostel(
        id="h-hack-nilgiri",
        name="Nilgiri Hostel (Block A & B)",
        code="NLG-AB",
        campus_name="IIT Crest Campus",
        student_capacity=100,
        pilot_cohort="test",
        is_demo=True,
    )
    db.add(hostel)

    restaurants = [
        Restaurant(
            id="r-hack-deccan",
            name="Deccan Handi & Biryani",
            cuisines=["Hyderabadi", "North Indian"],
            avg_prep_mins=17,
            base_solo_delivery_fee=49.0,
            is_active=True,
            is_demo=True,
        ),
        Restaurant(
            id="r-hack-wok",
            name="Wok & Roll Express",
            cuisines=["Pan-Asian", "Bowls"],
            avg_prep_mins=14,
            base_solo_delivery_fee=45.0,
            is_active=True,
            is_demo=True,
        ),
        Restaurant(
            id="r-hack-tandoor",
            name="Dilli Tandoor & Thali Co.",
            cuisines=["North Indian", "Thalis"],
            avg_prep_mins=19,
            base_solo_delivery_fee=52.0,
            is_active=True,
            is_demo=True,
        ),
    ]
    db.add_all(restaurants)

    menu_items = [
        RestaurantMenuItemRecord(
            id="dish-hack-biryani",
            restaurant_id="r-hack-deccan",
            name="Boneless Chicken Dum Biryani",
            description="Saffron basmati dum biryani with salan & raita",
            price=229.0,
            is_veg=False,
            spice_level="medium",
            dietary_tags=["popular", "filling"],
            is_available=True,
            is_demo=True,
        ),
        RestaurantMenuItemRecord(
            id="dish-hack-noodles",
            restaurant_id="r-hack-wok",
            name="Chilli Garlic Hakka Noodles + Manchurian",
            description="Wok tossed noodles & crispy veg manchurian",
            price=165.0,
            is_veg=True,
            spice_level="medium",
            dietary_tags=["budget", "veg"],
            is_available=True,
            is_demo=True,
        ),
        RestaurantMenuItemRecord(
            id="dish-hack-veg-meals",
            restaurant_id="r-hack-tandoor",
            name="Veg Meals",
            description="Homestyle dal, sabzi, 2 rotis, rice & curd",
            price=90.0,
            is_veg=True,
            spice_level="mild",
            dietary_tags=["budget", "comfort"],
            is_available=True,
            is_demo=True,
        ),
        RestaurantMenuItemRecord(
            id="dish-hack-paneer-rice",
            restaurant_id="r-hack-tandoor",
            name="Paneer Rice",
            description="Mild spiced cottage cheese pulao bowl",
            price=105.0,
            is_veg=True,
            spice_level="mild",
            dietary_tags=["high_protein", "budget"],
            is_available=True,
            is_demo=True,
        ),
    ]
    db.add_all(menu_items)

    # Staff accounts
    staff = [
        ("u-hack-rep", "rep@nilgiri.demo", "Kabir Sharma (Hostel Rep)", "hostel_rep", "h-hack-nilgiri", None),
        ("u-hack-partner-deccan", "partner.deccan@nilgiri.demo", "Deccan Handi Kitchen", "restaurant_partner", None, "r-hack-deccan"),
        ("u-hack-partner-wok", "partner.wok@nilgiri.demo", "Wok Express Kitchen", "restaurant_partner", None, "r-hack-wok"),
        ("u-hack-partner-tandoor", "partner.tandoor@nilgiri.demo", "Dilli Tandoor Kitchen", "restaurant_partner", None, "r-hack-tandoor"),
        ("u-hack-admin", "admin@swiggy.demo", "Priya Menon (Swiggy Ops)", "ops_admin", None, None),
    ]
    for uid, email, name, role, hid, rid in staff:
        db.add(User(id=uid, email=email, full_name=name, active_role=role, is_demo=True))
        db.add(UserRoleAssignment(user_id=uid, role=role, hostel_id=hid, restaurant_id=rid, is_primary=True))
        if hid:
            db.add(HostelMember(hostel_id=hid, user_id=uid, member_role="hostel_rep"))

    # 100 Registered Students in Nilgiri Hostel
    for idx in range(1, 101):
        uid = f"u-hack-stu-{idx:03d}"
        db.add(User(id=uid, email=f"student{idx:03d}@nilgiri.demo", full_name=f"Nilgiri Student {idx:03d}", active_role="student", is_demo=True))
        db.add(UserRoleAssignment(user_id=uid, role="student", hostel_id="h-hack-nilgiri", is_primary=True))
        db.add(HostelMember(hostel_id="h-hack-nilgiri", user_id=uid, room_number=f"A-{100 + idx}", member_role="student"))

    await db.commit()
    return {"seeded": True, "students": 100, "hostels": 1, "restaurants": 3}
