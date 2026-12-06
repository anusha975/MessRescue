import io
import json
from dataclasses import dataclass
from typing import List, Tuple
from fastapi import HTTPException, status
from pypdf import PdfReader

from app.core.config import Settings
from app.schemas.menu_schemas import DayMenuStructured, MealSlotEntry

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "application/pdf",
}

EXTRACTION_SYSTEM_PROMPT = """
You are a hostel mess menu extraction engine.
Extract the weekly mess schedule from the attached menu image or PDF into strict JSON.
Return an object with key "days", where each element matches:
{
  "day": "Monday" | "Tuesday" | "Wednesday" | "Thursday" | "Friday" | "Saturday" | "Sunday",
  "breakfast": {"items": ["..."], "category": "vegetarian" | "non_vegetarian", "confidence": 0.95},
  "lunch": {"items": ["..."], "category": "vegetarian" | "non_vegetarian", "confidence": 0.95},
  "evening_snacks": {"items": ["..."], "category": "vegetarian" | "non_vegetarian", "confidence": 0.90},
  "dinner": {"items": ["..."], "category": "vegetarian" | "non_vegetarian", "confidence": 0.92}
}
Rules:
- Classify a meal slot as "non_vegetarian" if ANY dish in that slot contains egg, omelette, chicken, mutton, fish, prawn, or meat.
- Use "vegetarian" otherwise.
- Omit or set null only if a day/slot is genuinely absent from the document.
- Return valid JSON only.
""".strip()


@dataclass
class ExtractionResult:
    days: List[DayMenuStructured]
    extractor_provider: str
    avg_confidence: float
    raw_payload: dict
    is_demo: bool


class MenuVisionExtractor:
    """Extracts structured weekly hostel mess menus from JPG, PNG, or PDF files."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def validate_upload(self, filename: str, content_type: str | None, file_bytes: bytes) -> str:
        lower_name = (filename or "").lower()
        ext = f".{lower_name.rsplit('.', 1)[-1]}" if "." in lower_name else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file format. Please upload a JPG, PNG, or PDF mess menu.",
            )

        if content_type and content_type.lower() not in ALLOWED_MIME_TYPES:
            # Allow generic octet-stream only if extension matched above
            if content_type.lower() != "application/octet-stream":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported content type '{content_type}'. Allowed: JPG, PNG, PDF.",
                )

        max_bytes = self.settings.MAX_MENU_UPLOAD_MB * 1024 * 1024
        if not file_bytes or len(file_bytes) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File must be non-empty and under {self.settings.MAX_MENU_UPLOAD_MB} MB.",
            )

        if ext == ".pdf":
            if not file_bytes.lstrip().startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid PDF signature. File contents do not match PDF format.",
                )
            return "application/pdf"
        if ext == ".png":
            if not file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid PNG signature. File contents do not match PNG format.",
                )
            return "image/png"
        if not file_bytes.startswith(b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JPEG signature. File contents do not match JPEG format.",
            )
        return "image/jpeg"

    async def extract(
        self,
        file_bytes: bytes,
        filename: str,
        mime_type: str,
    ) -> ExtractionResult:
        if self.settings.GEMINI_API_KEY:
            return await self._extract_with_gemini(file_bytes, mime_type)

        # Fallback when GEMINI_API_KEY is not configured locally:
        # Attempt deterministic PDF text extraction first; otherwise produce a clearly labeled simulated OCR draft.
        if mime_type == "application/pdf":
            pdf_text = self._read_pdf_text(file_bytes)
            if pdf_text and len(pdf_text.strip()) > 30:
                parsed = self._parse_plain_text_menu(pdf_text)
                if parsed:
                    return ExtractionResult(
                        days=parsed,
                        extractor_provider="pypdf_text_parser",
                        avg_confidence=self._compute_avg_confidence(parsed),
                        raw_payload={"days": [d.model_dump() for d in parsed], "source": "pypdf"},
                        is_demo=False,
                    )

        demo_days = self._simulated_ocr_draft(filename)
        return ExtractionResult(
            days=demo_days,
            extractor_provider="simulated_ocr_fallback",
            avg_confidence=self._compute_avg_confidence(demo_days),
            raw_payload={
                "note": "GEMINI_API_KEY not configured; simulated OCR draft generated for verification testing.",
                "days": [d.model_dump() for d in demo_days],
            },
            is_demo=True,
        )

    async def _extract_with_gemini(self, file_bytes: bytes, mime_type: str) -> ExtractionResult:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=self.settings.GEMINI_VISION_MODEL,
            contents=[
                types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                EXTRACTION_SYSTEM_PROMPT,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        raw_text = response.text or "{}"
        parsed_json = json.loads(raw_text)
        days_raw = parsed_json.get("days", parsed_json if isinstance(parsed_json, list) else [])
        days = [DayMenuStructured.model_validate(d) for d in days_raw]
        return ExtractionResult(
            days=days,
            extractor_provider="gemini_vision",
            avg_confidence=self._compute_avg_confidence(days),
            raw_payload=parsed_json,
            is_demo=False,
        )

    def _read_pdf_text(self, file_bytes: bytes) -> str:
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            return ""

    def _parse_plain_text_menu(self, text: str) -> List[DayMenuStructured]:
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        found: List[DayMenuStructured] = []
        current_day: str | None = None
        buckets: dict[str, dict[str, MealSlotEntry]] = {}

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            matched_day = next((d for d in day_names if line.lower().startswith(d.lower())), None)
            if matched_day:
                current_day = matched_day
                buckets.setdefault(current_day, {})
                continue
            if current_day and ":" in line:
                slot_part, dishes_part = line.split(":", 1)
                slot_key = slot_part.strip().lower().replace(" ", "_")
                if slot_key == "snacks":
                    slot_key = "evening_snacks"
                if slot_key in {"breakfast", "lunch", "evening_snacks", "dinner"}:
                    items = [x.strip() for x in dishes_part.split(",") if x.strip()]
                    non_veg = any(
                        kw in dishes_part.lower()
                        for kw in ("chicken", "egg", "mutton", "fish", "omelette")
                    )
                    buckets[current_day][slot_key] = MealSlotEntry(
                        items=items,
                        category="non_vegetarian" if non_veg else "vegetarian",
                        confidence=0.88,
                    )

        for day_name, slot_map in buckets.items():
            if slot_map:
                found.append(DayMenuStructured(day=day_name, **slot_map))  # type: ignore[arg-type]
        return found

    def _compute_avg_confidence(self, days: List[DayMenuStructured]) -> float:
        scores: List[float] = []
        for d in days:
            for slot in (d.breakfast, d.lunch, d.evening_snacks, d.dinner):
                if slot is not None:
                    scores.append(slot.confidence)
        return round(sum(scores) / len(scores), 3) if scores else 0.0

    def _simulated_ocr_draft(self, filename: str) -> List[DayMenuStructured]:
        """Generates a realistic draft (including intentional OCR edge cases to test verification)."""
        _ = filename
        return [
            DayMenuStructured(
                day="Monday",
                breakfast=MealSlotEntry(items=["Aloo Paratha", "Curd", "Boiled Eggs", "Masala Chai"], category="non_vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Rajma Masala", "Jeera Rice", "Aloo Gobhi", "Roti"], category="vegetarian", confidence=0.93),
                evening_snacks=MealSlotEntry(items=["Samosa", "Mint Chutney", "Tea"], category="vegetarian", confidence=0.91),
                dinner=MealSlotEntry(items=["Rice", "Dal", "Vegetable Curry"], category="vegetarian", confidence=0.94),
            ),
            DayMenuStructured(
                day="Tuesday",
                breakfast=MealSlotEntry(items=["Idli Sambar", "Coconut Chutney", "Filter Coffee"], category="vegetarian", confidence=0.94),
                lunch=MealSlotEntry(items=["Kadi Pakora", "Steamed Rice", "Bhindi Fry", "Phulka"], category="vegetarian", confidence=0.90),
                evening_snacks=MealSlotEntry(items=["Bhel Puri", "Lemonade"], category="vegetarian", confidence=0.89),
                dinner=MealSlotEntry(items=["Paneer Butter Masala", "Chicken Curry", "Pulav", "Roti"], category="vegetarian", confidence=0.82),  # Intentional category mismatch for Rep verification!
            ),
            DayMenuStructured(
                day="Wednesday",
                breakfast=MealSlotEntry(items=["Poha Sev", "Jalebi", "Bread Omelette", "Tea"], category="non_vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Chole Bhature", "Jeera Aloo", "Sweet Lassi"], category="vegetarian", confidence=0.94),
                evening_snacks=MealSlotEntry(items=["Bread Pakora", "Tamarind Chutney", "Tea"], category="vegetarian", confidence=0.88),
                dinner=MealSlotEntry(items=["Lauki Chana Dal", "Arhar Dal", "Plain Rice", "Plain Rice"], category="vegetarian", confidence=0.84),  # Intentional duplicate dish for Rep verification!
            ),
            DayMenuStructured(
                day="Thursday",
                breakfast=MealSlotEntry(items=["Masala Dosa", "Sambar", "Tomato Chutney"], category="vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Aloo Matar", "Dal Fry", "Rice", "Roti"], category="vegetarian", confidence=0.91),
                evening_snacks=MealSlotEntry(items=["Veg Cutlet", "Ketchup", "Coffee"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Veg Biryani", "Chicken Curry", "Raita"], category="non_vegetarian", confidence=0.94),
            ),
            DayMenuStructured(
                day="Friday",
                breakfast=MealSlotEntry(items=["Upma", "Boiled Eggs", "Banana", "Tea"], category="non_vegetarian", confidence=0.92),
                lunch=MealSlotEntry(items=["Soyabean Sabzi", "Turai", "Masoor Dal", "Rice"], category="vegetarian", confidence=0.87),
                evening_snacks=MealSlotEntry(items=["Aloo Bonda", "Tea"], category="vegetarian", confidence=0.89),
                dinner=MealSlotEntry(items=["Dal Tadka", "Aloo Palak", "Jeera Rice", "Kheer"], category="vegetarian", confidence=0.92),
            ),
            DayMenuStructured(
                day="Saturday",
                breakfast=MealSlotEntry(items=["Puri Bhaji", "Pickle", "Milk"], category="vegetarian", confidence=0.93),
                lunch=MealSlotEntry(items=["Khichdi", "Aloo Chokha", "Curd", "Papad"], category="vegetarian", confidence=0.91),
                evening_snacks=MealSlotEntry(items=["Maggi Noodles", "Iced Tea"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Chana Masala", "Mix Veg", "Puri", "Ice Cream"], category="vegetarian", confidence=0.94),
            ),
            # Sunday intentionally omitted in simulated fallback so Missing-Day validator demonstrates detection!
        ]
