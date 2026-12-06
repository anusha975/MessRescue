import json
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.assistant_models import AssistantMessageRecord, RestaurantMenuItemRecord
from app.models.auth_models import Restaurant
from app.models.batch_models import PooledBatchRecord
from app.schemas.assistant_schemas import (
    AssistantRecommendResponse,
    ExtractedFoodConstraints,
    GroundedFoodRecommendation,
)
from app.services.batch_service import as_utc

QUERY_INTERPRETER_PROMPT = """
Extract structured food preferences from the student's natural-language query into strict JSON.
Return an object matching:
{
  "max_budget": number | null,
  "is_veg": boolean | null,
  "spice_level": "mild" | "medium" | "spicy" | null,
  "dietary_restrictions": string[],
  "deliver_before_time": "HH:MM" (24-hour) | null,
  "prefer_active_batches": boolean,
  "keywords": string[]
}
Rules:
- Phrases like "without spice", "without much spice", "less spicy", "mild" -> "mild".
- "high-protein" / "high protein" -> include "high_protein" in dietary_restrictions.
- "dairy free" / "vegan" -> include "dairy_free"; "gluten free" -> "gluten_free"; "low oil" -> "low_oil".
- Return JSON only.
""".strip()

DISH_KEYWORDS = {
    "biryani",
    "paneer",
    "rice",
    "curd",
    "meals",
    "thali",
    "noodles",
    "momos",
    "rajma",
    "dal",
    "chicken",
    "egg",
    "quinoa",
    "bowl",
    "roll",
    "shake",
}


def parse_time_to_minutes(time_str: Optional[str]) -> Optional[int]:
    if not time_str:
        return None
    clean = time_str.strip().upper()
    m12 = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$", clean)
    if m12:
        hr = int(m12.group(1))
        mn = int(m12.group(2) or 0)
        ampm = m12.group(3)
        if ampm == "PM" and hr != 12:
            hr += 12
        if ampm == "AM" and hr == 12:
            hr = 0
        return hr * 60 + mn
    m24 = re.match(r"^(\d{1,2}):(\d{2})$", clean)
    if m24:
        return int(m24.group(1)) * 60 + int(m24.group(2))
    return None


def parse_query_deterministic(query: str) -> ExtractedFoodConstraints:
    """Deterministic NLP fallback when LLM service is unavailable or unconfigured."""
    lower = query.lower().strip()

    # Budget extraction
    max_budget: Optional[float] = None
    budget_match = re.search(
        r"(?:under|below|less than|within|max|budget|upto|up to)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)",
        lower,
    )
    if budget_match:
        max_budget = float(budget_match.group(1))
    else:
        currency_match = re.search(r"(?:₹|rs\.?)\s*(\d+(?:\.\d+)?)", lower)
        if currency_match:
            max_budget = float(currency_match.group(1))

    # Veg / Non-Veg filtering (check non-veg before veg!)
    is_veg: Optional[bool] = None
    if re.search(r"\bnon[\s-]?veg(?:etarian)?\b|\bchicken\b|\bmutton\b|\bfish\b|\begg\b", lower):
        is_veg = False
    elif re.search(r"\bveg(?:etarian)?\b|\bpure veg\b|\bvegan\b", lower):
        is_veg = True

    # Spice preference
    spice_level = None
    if re.search(
        r"\b(?:without|no|less|low|not)\s+(?:much\s+)?spic(?:e|y)\b|\bmild\b|\bbland\b",
        lower,
    ):
        spice_level = "mild"
    elif re.search(r"\bextra\s+spic(?:e|y)\b|\bspicy\b|\bfiery\b", lower):
        spice_level = "spicy"

    # Dietary restrictions
    dietary: List[str] = []
    if re.search(r"\bhigh[\s-]?protein\b|\bprotein\b|\bgym\b", lower):
        dietary.append("high_protein")
    if re.search(r"\blow[\s-]?oil\b|\blight\b|\bhealthy\b", lower):
        dietary.append("low_oil")
    if re.search(r"\bgluten[\s-]?free\b", lower):
        dietary.append("gluten_free")
    if re.search(r"\bdairy[\s-]?free\b|\blactose[\s-]?free\b|\bvegan\b", lower):
        dietary.append("dairy_free")
    if re.search(r"\bjain\b|\bno onion\b|\bno garlic\b", lower):
        dietary.append("no_onion_garlic")

    # Delivery time extraction
    deliver_before_time: Optional[str] = None
    time_match = re.search(
        r"(?:before|by|until)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
        lower,
    )
    if time_match:
        raw_t = time_match.group(1).strip()
        # Default evening heuristic for ambiguous dinner times like "before 8:30"
        if "am" not in raw_t and "pm" not in raw_t and ("dinner" in lower or int(raw_t.split(":")[0]) >= 5):
            raw_t = f"{raw_t} pm"
        mins = parse_time_to_minutes(raw_t)
        if mins is not None:
            deliver_before_time = f"{mins // 60:02d}:{mins % 60:02d}"

    # Active batch preference
    prefer_active_batches = bool(
        re.search(r"\bactive\b|\bpooled\b|\bbatch(?:es)?\b|\bpool\b", lower)
    )

    tokens = set(re.findall(r"[a-z]+", lower))
    keywords = sorted(tokens & DISH_KEYWORDS)

    return ExtractedFoodConstraints(
        max_budget=max_budget,
        is_veg=is_veg,
        spice_level=spice_level,  # type: ignore[arg-type]
        dietary_restrictions=dietary,
        deliver_before_time=deliver_before_time,
        prefer_active_batches=prefer_active_batches,
        keywords=keywords,
    )


class FoodAssistantService:
    """Interprets student queries with LLM + fallback and retrieves DB-grounded recommendations."""

    def __init__(self, settings: Settings):
        self.settings = settings

    async def interpret_query(
        self, query: str
    ) -> Tuple[ExtractedFoodConstraints, str, bool]:
        """Return (constraints, parser_source, fallback_used)."""
        if self.settings.GEMINI_API_KEY:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
                resp = client.models.generate_content(
                    model=self.settings.GEMINI_CHAT_MODEL,
                    contents=[f"{QUERY_INTERPRETER_PROMPT}\n\nUser query: {query}"],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.0,
                    ),
                )
                parsed = json.loads(resp.text or "{}")
                constraints = ExtractedFoodConstraints.model_validate(parsed)
                return constraints, "gemini_llm", False
            except Exception:
                # Seamless fallback when AI service fails or times out
                return parse_query_deterministic(query), "deterministic_fallback", True

        return parse_query_deterministic(query), "deterministic_fallback", True

    async def recommend(
        self,
        db: AsyncSession,
        user_id: str,
        hostel_id: str,
        query: str,
        limit: int = 6,
    ) -> AssistantRecommendResponse:
        constraints, parser_source, fallback_used = await self.interpret_query(query)

        # Retrieve ONLY active restaurants & available menu items from DB
        rows = (
            await db.execute(
                select(RestaurantMenuItemRecord, Restaurant)
                .join(Restaurant, Restaurant.id == RestaurantMenuItemRecord.restaurant_id)
                .where(
                    Restaurant.is_active.is_(True),
                    RestaurantMenuItemRecord.is_available.is_(True),
                )
            )
        ).all()

        # Retrieve open Filling batches for the student's hostel
        now = datetime.now(timezone.utc)
        batch_rows = list(
            (
                await db.execute(
                    select(PooledBatchRecord).where(
                        PooledBatchRecord.hostel_id == hostel_id,
                        PooledBatchRecord.status == "Filling",
                    )
                )
            )
            .scalars()
            .all()
        )
        open_batches_by_rest: Dict[str, PooledBatchRecord] = {}
        for b in batch_rows:
            if as_utc(b.cutoff_at) > now:
                existing = open_batches_by_rest.get(b.restaurant_id)
                if existing is None or b.current_fee_per_order < existing.current_fee_per_order:
                    open_batches_by_rest[b.restaurant_id] = b

        target_before_mins = parse_time_to_minutes(constraints.deliver_before_time)
        candidates: List[Tuple[int, GroundedFoodRecommendation]] = []

        for item, rest in rows:
            # 1. Veg / Non-Veg strict filter
            if constraints.is_veg is True and not item.is_veg:
                continue
            if constraints.is_veg is False and item.is_veg:
                continue

            # 2. Budget strict filter
            if constraints.max_budget is not None and item.price > constraints.max_budget:
                continue

            # 3. Spice preference filter
            if constraints.spice_level == "mild" and item.spice_level != "mild":
                continue
            if constraints.spice_level == "spicy" and item.spice_level == "mild":
                continue

            # 4. Dietary restrictions
            item_tags = {t.lower() for t in (item.dietary_tags or [])}
            lower_name = item.name.lower()
            if "high_protein" in constraints.dietary_restrictions and "high_protein" not in item_tags:
                continue
            if "low_oil" in constraints.dietary_restrictions and "low_oil" not in item_tags:
                continue
            if "gluten_free" in constraints.dietary_restrictions and "gluten_free" not in item_tags:
                continue
            if "dairy_free" in constraints.dietary_restrictions:
                if "dairy_free" not in item_tags and any(
                    d in lower_name for d in ("paneer", "curd", "butter", "cheese", "milk", "lassi")
                ):
                    continue

            batch = open_batches_by_rest.get(rest.id)
            if constraints.prefer_active_batches and batch is None:
                continue

            # 5. Delivery before target time filter
            if target_before_mins is not None:
                if batch is None:
                    continue
                slot_mins = parse_time_to_minutes(batch.delivery_slot)
                if slot_mins is None or slot_mins > target_before_mins:
                    continue

            pooled_fee = batch.current_fee_per_order if batch else None
            solo_fee = batch.base_solo_fee if batch else rest.base_solo_delivery_fee
            savings = round(max(0.0, solo_fee - pooled_fee), 2) if pooled_fee is not None else 0.0

            # Scoring for relevance ordering
            score = 0
            if batch is not None:
                score += 50
                score += int(savings)
            for kw in constraints.keywords:
                if kw in lower_name or kw in (item.description or "").lower():
                    score += 20

            reasons = []
            if batch is not None:
                reasons.append(f"Open {batch.delivery_slot} pool (₹{int(pooled_fee or 0)} vs ₹{int(solo_fee)} solo)")
            else:
                reasons.append("Available via regular restaurant menu")
            if item.spice_level == "mild":
                reasons.append("Mild / low-spice")
            if "high_protein" in item_tags:
                reasons.append("High-protein")

            candidates.append(
                (
                    score,
                    GroundedFoodRecommendation(
                        dish_id=item.id,
                        dish_name=item.name,
                        description=item.description,
                        restaurant_id=rest.id,
                        restaurant_name=rest.name,
                        price=item.price,
                        is_veg=item.is_veg,
                        spice_level=item.spice_level,  # type: ignore[arg-type]
                        dietary_tags=list(item.dietary_tags or []),
                        is_available=item.is_available,
                        batch_id=batch.id if batch else None,
                        batch_status=batch.status if batch else None,
                        delivery_slot=batch.delivery_slot if batch else None,
                        estimated_pooled_fee=pooled_fee,
                        solo_delivery_fee=solo_fee,
                        fee_savings=savings,
                        can_join_batch=batch is not None,
                        match_reason=" · ".join(reasons),
                    ),
                )
            )

        candidates.sort(key=lambda pair: (-pair[0], pair[1].price))
        total_matches = len(candidates)
        top_recs = [rec for _, rec in candidates[:limit]]

        if top_recs:
            summary_lines = [
                f"• {r.dish_name} – ₹{int(r.price)} ({r.restaurant_name}"
                + (f", {r.delivery_slot} pool · ₹{int(r.estimated_pooled_fee or 0)} fee" if r.can_join_batch else ", regular delivery")
                + ")"
                for r in top_recs[:3]
            ]
            reply_text = (
                f"Found {total_matches} available menu match(es) grounded in live restaurant inventory:\n"
                + "\n".join(summary_lines)
            )
        else:
            reply_text = (
                "No currently available dishes or open batches match all of those constraints. "
                "Try relaxing your budget cap or delivery window."
            )

        # Log assistant query for history
        db.add(
            AssistantMessageRecord(
                user_id=user_id,
                hostel_id=hostel_id,
                query_text=query,
                extracted_constraints=constraints.model_dump(),
                recommended_dish_ids=[r.dish_id for r in top_recs],
                parser_source=parser_source,
                fallback_used=fallback_used,
            )
        )
        await db.commit()

        return AssistantRecommendResponse(
            query=query,
            hostel_id=hostel_id,
            extracted_constraints=constraints,
            parser_source=parser_source,  # type: ignore[arg-type]
            fallback_used=fallback_used,
            reply_text=reply_text,
            recommendations=top_recs,
            total_matches=total_matches,
        )
