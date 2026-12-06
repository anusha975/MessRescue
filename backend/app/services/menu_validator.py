import re
from typing import Dict, List, Set, Tuple
from app.schemas.menu_schemas import (
    CANONICAL_DAYS,
    CANONICAL_SLOTS,
    DayMenuStructured,
    MealSlotEntry,
    ValidationIssueOut,
    ValidationReportOut,
)

NON_VEG_KEYWORDS = {
    "chicken",
    "mutton",
    "egg",
    "eggs",
    "omelette",
    "omlette",
    "fish",
    "prawn",
    "prawns",
    "shrimp",
    "keema",
    "meat",
    "lamb",
    "bacon",
    "sausage",
    "turkey",
    "tuna",
    "crab",
}

EXPLICIT_VEG_GUARDS = {
    "eggplant",  # avoid false positive on 'egg' substring
    "mock meat",
    "soya keema",
    "veg keema",
}


def detect_non_veg_dish(dish_name: str) -> bool:
    """Return True if a dish name clearly indicates non-vegetarian ingredients."""
    lower = dish_name.lower().strip()
    for guard in EXPLICIT_VEG_GUARDS:
        lower = lower.replace(guard, "")
    tokens = set(re.findall(r"[a-z]+", lower))
    return bool(tokens & NON_VEG_KEYWORDS)


def validate_weekly_menu(days: List[DayMenuStructured]) -> ValidationReportOut:
    """Detect missing days/slots, duplicate dishes, and meal category mismatches."""
    issues: List[ValidationIssueOut] = []
    missing_days: List[str] = []
    duplicate_dishes: List[str] = []
    category_mismatches: List[str] = []

    days_by_name: Dict[str, DayMenuStructured] = {}
    for d in days:
        if d.day in days_by_name:
            issues.append(
                ValidationIssueOut(
                    code="DUPLICATE_DAY",
                    severity="error",
                    day=d.day,
                    message=f"Duplicate entry found for {d.day}. Merge into a single day row.",
                )
            )
        days_by_name[d.day] = d

    # 1. Missing days detection
    for canonical_day in CANONICAL_DAYS:
        if canonical_day not in days_by_name:
            missing_days.append(canonical_day)
            issues.append(
                ValidationIssueOut(
                    code="MISSING_DAY",
                    severity="warning",
                    day=canonical_day,
                    message=f"{canonical_day} is missing from the extracted weekly menu.",
                )
            )

    # Track meal signatures across days to flag copy-paste OCR duplicates
    meal_signatures: Dict[Tuple[str, Tuple[str, ...]], List[str]] = {}

    for day_name, day_obj in days_by_name.items():
        for slot_name in CANONICAL_SLOTS:
            entry: MealSlotEntry | None = getattr(day_obj, slot_name)
            if entry is None:
                issues.append(
                    ValidationIssueOut(
                        code="MISSING_MEAL_SLOT",
                        severity="warning",
                        day=day_name,
                        meal_slot=slot_name,
                        message=f"{day_name} {slot_name.replace('_', ' ')} was not detected.",
                    )
                )
                continue

            cleaned_items = [item.strip() for item in entry.items if item.strip()]
            if not cleaned_items:
                issues.append(
                    ValidationIssueOut(
                        code="EMPTY_DISH_LIST",
                        severity="error",
                        day=day_name,
                        meal_slot=slot_name,
                        message=f"{day_name} {slot_name.replace('_', ' ')} has no dish items.",
                    )
                )
                continue

            # 2. Duplicate dishes within the same meal slot
            seen: Set[str] = set()
            for dish in cleaned_items:
                norm = dish.lower()
                if norm in seen:
                    msg = f"Duplicate dish '{dish}' in {day_name} {slot_name.replace('_', ' ')}."
                    duplicate_dishes.append(f"{day_name}:{slot_name}:{dish}")
                    issues.append(
                        ValidationIssueOut(
                            code="DUPLICATE_DISH_IN_SLOT",
                            severity="error",
                            day=day_name,
                            meal_slot=slot_name,
                            message=msg,
                        )
                    )
                seen.add(norm)

            # Track identical slot menus across different days
            sig = (slot_name, tuple(sorted(seen)))
            meal_signatures.setdefault(sig, []).append(day_name)

            # 3. Vegetarian / Non-vegetarian category validation
            has_non_veg = any(detect_non_veg_dish(item) for item in cleaned_items)
            if has_non_veg and entry.category == "vegetarian":
                non_veg_items = [i for i in cleaned_items if detect_non_veg_dish(i)]
                mismatch_key = f"{day_name}:{slot_name}"
                category_mismatches.append(mismatch_key)
                issues.append(
                    ValidationIssueOut(
                        code="CATEGORY_MISMATCH",
                        severity="error",
                        day=day_name,
                        meal_slot=slot_name,
                        message=(
                            f"{day_name} {slot_name.replace('_', ' ')} includes {', '.join(non_veg_items)} "
                            f"but is classified as 'vegetarian'."
                        ),
                    )
                )
            elif not has_non_veg and entry.category == "non_vegetarian":
                mismatch_key = f"{day_name}:{slot_name}"
                category_mismatches.append(mismatch_key)
                issues.append(
                    ValidationIssueOut(
                        code="CATEGORY_MISMATCH_SUSPECT",
                        severity="warning",
                        day=day_name,
                        meal_slot=slot_name,
                        message=(
                            f"{day_name} {slot_name.replace('_', ' ')} is marked 'non_vegetarian' "
                            f"but no meat/egg dishes were detected. Please verify."
                        ),
                    )
                )

    for (slot_name, _dishes), repeated_days in meal_signatures.items():
        if len(repeated_days) >= 3:
            issues.append(
                ValidationIssueOut(
                    code="REPEATED_MEAL_ACROSS_DAYS",
                    severity="warning",
                    meal_slot=slot_name,
                    message=(
                        f"Identical {slot_name.replace('_', ' ')} items repeated across "
                        f"{', '.join(repeated_days)} — verify OCR did not duplicate rows."
                    ),
                )
            )

    has_errors = any(i.severity == "error" for i in issues)
    return ValidationReportOut(
        is_valid=len(issues) == 0,
        has_errors=has_errors,
        missing_days=missing_days,
        duplicate_dishes=duplicate_dishes,
        category_mismatches=category_mismatches,
        issues=issues,
    )
