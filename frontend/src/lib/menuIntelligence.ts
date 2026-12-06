export type DayName =
  | 'Monday'
  | 'Tuesday'
  | 'Wednesday'
  | 'Thursday'
  | 'Friday'
  | 'Saturday'
  | 'Sunday';

export type StructuredSlotName = 'breakfast' | 'lunch' | 'evening_snacks' | 'dinner';
export type MealCategory = 'vegetarian' | 'non_vegetarian';

export const CANONICAL_DAYS: DayName[] = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

export const CANONICAL_SLOTS: { key: StructuredSlotName; label: string }[] = [
  { key: 'breakfast', label: 'Breakfast' },
  { key: 'lunch', label: 'Lunch' },
  { key: 'evening_snacks', label: 'Evening Snacks' },
  { key: 'dinner', label: 'Dinner' },
];

export interface MealSlotEntry {
  items: string[];
  category: MealCategory;
  confidence: number;
}

export interface DayMenuStructured {
  day: DayName;
  breakfast?: MealSlotEntry | null;
  lunch?: MealSlotEntry | null;
  evening_snacks?: MealSlotEntry | null;
  dinner?: MealSlotEntry | null;
}

export interface ValidationIssue {
  code: string;
  severity: 'error' | 'warning';
  day?: string;
  meal_slot?: string;
  message: string;
}

export interface ValidationReport {
  is_valid: boolean;
  has_errors: boolean;
  missing_days: string[];
  duplicate_dishes: string[];
  category_mismatches: string[];
  issues: ValidationIssue[];
}

export interface MenuExtractionDraft {
  upload_id: string;
  hostel_id: string;
  week_start_date: string;
  file_name: string;
  extraction_status: 'extracted' | 'verified' | 'failed';
  extractor_provider: string;
  requires_verification: boolean;
  avg_confidence: number;
  days: DayMenuStructured[];
  validation_report: ValidationReport;
  is_demo: boolean;
}

const NON_VEG_WORDS = [
  'chicken',
  'mutton',
  'egg',
  'eggs',
  'omelette',
  'omlette',
  'fish',
  'prawn',
  'prawns',
  'shrimp',
  'keema',
  'meat',
  'lamb',
  'bacon',
  'sausage',
];

export function isNonVegDish(dish: string): boolean {
  let clean = dish.toLowerCase().trim();
  clean = clean.replace(/eggplant|veg keema|soya keema|mock meat/g, '');
  const tokens = clean.match(/[a-z]+/g) ?? [];
  return tokens.some((t) => NON_VEG_WORDS.includes(t));
}

export function validateWeeklyMenuClient(days: DayMenuStructured[]): ValidationReport {
  const issues: ValidationIssue[] = [];
  const missing_days: string[] = [];
  const duplicate_dishes: string[] = [];
  const category_mismatches: string[] = [];

  const byDay = new Map<DayName, DayMenuStructured>();
  for (const d of days) {
    byDay.set(d.day, d);
  }

  for (const dayName of CANONICAL_DAYS) {
    if (!byDay.has(dayName)) {
      missing_days.push(dayName);
      issues.push({
        code: 'MISSING_DAY',
        severity: 'warning',
        day: dayName,
        message: `${dayName} is missing from the extracted weekly menu.`,
      });
    }
  }

  for (const [dayName, dayObj] of byDay.entries()) {
    for (const { key: slotName, label: slotLabel } of CANONICAL_SLOTS) {
      const entry = dayObj[slotName];
      if (!entry) {
        issues.push({
          code: 'MISSING_MEAL_SLOT',
          severity: 'warning',
          day: dayName,
          meal_slot: slotName,
          message: `${dayName} ${slotLabel} was not detected.`,
        });
        continue;
      }

      const cleaned = entry.items.map((i) => i.trim()).filter(Boolean);
      if (cleaned.length === 0) {
        issues.push({
          code: 'EMPTY_DISH_LIST',
          severity: 'error',
          day: dayName,
          meal_slot: slotName,
          message: `${dayName} ${slotLabel} has no dishes listed.`,
        });
        continue;
      }

      const seen = new Set<string>();
      for (const dish of cleaned) {
        const norm = dish.toLowerCase();
        if (seen.has(norm)) {
          duplicate_dishes.push(`${dayName}:${slotName}:${dish}`);
          issues.push({
            code: 'DUPLICATE_DISH_IN_SLOT',
            severity: 'error',
            day: dayName,
            meal_slot: slotName,
            message: `Duplicate dish '${dish}' detected in ${dayName} ${slotLabel}.`,
          });
        }
        seen.add(norm);
      }

      const hasNonVeg = cleaned.some(isNonVegDish);
      if (hasNonVeg && entry.category === 'vegetarian') {
        category_mismatches.push(`${dayName}:${slotName}`);
        issues.push({
          code: 'CATEGORY_MISMATCH',
          severity: 'error',
          day: dayName,
          meal_slot: slotName,
          message: `${dayName} ${slotLabel} contains non-vegetarian items but is marked 'vegetarian'.`,
        });
      } else if (!hasNonVeg && entry.category === 'non_vegetarian') {
        category_mismatches.push(`${dayName}:${slotName}`);
        issues.push({
          code: 'CATEGORY_MISMATCH_SUSPECT',
          severity: 'warning',
          day: dayName,
          meal_slot: slotName,
          message: `${dayName} ${slotLabel} is marked 'non_vegetarian' without meat/egg items.`,
        });
      }
    }
  }

  return {
    is_valid: issues.length === 0,
    has_errors: issues.some((i) => i.severity === 'error'),
    missing_days,
    duplicate_dishes,
    category_mismatches,
    issues,
  };
}

export function buildSimulatedExtractionDraft(
  fileName: string,
  hostelId: string,
  weekStartDate: string
): MenuExtractionDraft {
  const days: DayMenuStructured[] = [
    {
      day: 'Monday',
      breakfast: { items: ['Aloo Paratha', 'Curd', 'Boiled Eggs', 'Masala Chai'], category: 'non_vegetarian', confidence: 0.95 },
      lunch: { items: ['Rajma Masala', 'Jeera Rice', 'Aloo Gobhi', 'Roti'], category: 'vegetarian', confidence: 0.93 },
      evening_snacks: { items: ['Samosa', 'Mint Chutney', 'Tea'], category: 'vegetarian', confidence: 0.91 },
      dinner: { items: ['Rice', 'Dal', 'Vegetable Curry'], category: 'vegetarian', confidence: 0.94 },
    },
    {
      day: 'Tuesday',
      breakfast: { items: ['Idli Sambar', 'Coconut Chutney', 'Filter Coffee'], category: 'vegetarian', confidence: 0.94 },
      lunch: { items: ['Kadi Pakora', 'Steamed Rice', 'Bhindi Fry', 'Phulka'], category: 'vegetarian', confidence: 0.9 },
      evening_snacks: { items: ['Bhel Puri', 'Lemonade'], category: 'vegetarian', confidence: 0.89 },
      dinner: { items: ['Paneer Butter Masala', 'Chicken Curry', 'Pulav', 'Roti'], category: 'vegetarian', confidence: 0.81 },
    },
    {
      day: 'Wednesday',
      breakfast: { items: ['Poha Sev', 'Jalebi', 'Bread Omelette', 'Tea'], category: 'non_vegetarian', confidence: 0.95 },
      lunch: { items: ['Chole Bhature', 'Jeera Aloo', 'Sweet Lassi'], category: 'vegetarian', confidence: 0.94 },
      evening_snacks: { items: ['Bread Pakora', 'Tamarind Chutney', 'Tea'], category: 'vegetarian', confidence: 0.88 },
      dinner: { items: ['Lauki Chana Dal', 'Plain Rice', 'Plain Rice', 'Roti'], category: 'vegetarian', confidence: 0.84 },
    },
    {
      day: 'Thursday',
      breakfast: { items: ['Masala Dosa', 'Sambar', 'Tomato Chutney'], category: 'vegetarian', confidence: 0.95 },
      lunch: { items: ['Aloo Matar', 'Dal Fry', 'Rice', 'Roti'], category: 'vegetarian', confidence: 0.91 },
      evening_snacks: { items: ['Veg Cutlet', 'Ketchup', 'Coffee'], category: 'vegetarian', confidence: 0.9 },
      dinner: { items: ['Veg Biryani', 'Chicken Curry', 'Raita'], category: 'non_vegetarian', confidence: 0.94 },
    },
    {
      day: 'Friday',
      breakfast: { items: ['Upma', 'Boiled Eggs', 'Banana', 'Tea'], category: 'non_vegetarian', confidence: 0.92 },
      lunch: { items: ['Soyabean Sabzi', 'Turai', 'Masoor Dal', 'Rice'], category: 'vegetarian', confidence: 0.87 },
      evening_snacks: { items: ['Aloo Bonda', 'Tea'], category: 'vegetarian', confidence: 0.89 },
      dinner: { items: ['Dal Tadka', 'Aloo Palak', 'Jeera Rice', 'Kheer'], category: 'vegetarian', confidence: 0.92 },
    },
    {
      day: 'Saturday',
      breakfast: { items: ['Puri Bhaji', 'Pickle', 'Milk'], category: 'vegetarian', confidence: 0.93 },
      lunch: { items: ['Khichdi', 'Aloo Chokha', 'Curd', 'Papad'], category: 'vegetarian', confidence: 0.91 },
      evening_snacks: { items: ['Maggi Noodles', 'Iced Tea'], category: 'vegetarian', confidence: 0.9 },
      dinner: { items: ['Chana Masala', 'Mix Veg', 'Puri', 'Ice Cream'], category: 'vegetarian', confidence: 0.94 },
    },
  ];

  return {
    upload_id: `demo-upload-${Date.now()}`,
    hostel_id: hostelId,
    week_start_date: weekStartDate,
    file_name: fileName,
    extraction_status: 'extracted',
    extractor_provider: 'simulated_ocr_fallback',
    requires_verification: true,
    avg_confidence: 0.905,
    days,
    validation_report: validateWeeklyMenuClient(days),
    is_demo: true,
  };
}
