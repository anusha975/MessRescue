import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarCheck,
  CheckCircle2,
  Code2,
  FileImage,
  FileUp,
  Plus,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card, SectionHeader } from '../../components/ui/Primitives';
import {
  buildSimulatedExtractionDraft,
  CANONICAL_DAYS,
  CANONICAL_SLOTS,
  isNonVegDish,
  validateWeeklyMenuClient,
  type DayMenuStructured,
  type DayName,
  type MealCategory,
  type MenuExtractionDraft,
  type StructuredSlotName,
} from '../../lib/menuIntelligence';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';

export const MenuVerificationPage: React.FC = () => {
  const navigate = useNavigate();
  const { selectedHostel, publishStructuredWeeklyMenu, showToast } = useApp();
  const { accessToken } = useAuth();

  const [weekStartDate, setWeekStartDate] = useState('2026-11-30');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [showJson, setShowJson] = useState(false);
  const [draft, setDraft] = useState<MenuExtractionDraft>(() =>
    buildSimulatedExtractionDraft('Nilgiri_Mess_Menu_Sample.jpg', selectedHostel.id, '2026-11-30')
  );

  const liveValidation = useMemo(() => validateWeeklyMenuClient(draft.days), [draft.days]);

  const handleFilePick = (file: File | undefined) => {
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
    if (!['jpg', 'jpeg', 'png', 'pdf'].includes(ext)) {
      showToast('Unsupported format. Please upload JPG, PNG, or PDF.');
      return;
    }
    setSelectedFile(file);
    if (file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleExtract = async () => {
    const fileToSend = selectedFile;
    if (!fileToSend) {
      showToast('Select a JPG, PNG, or PDF mess menu first.');
      return;
    }
    setExtracting(true);
    try {
      if (accessToken) {
        const form = new FormData();
        form.append('file', fileToSend);
        form.append('week_start_date', weekStartDate);
        form.append('hostel_id', selectedHostel.id);
        const resp = await fetch(`${API_BASE.replace(/\/$/, '')}/menus/extract`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
          body: form,
        });
        if (resp.ok) {
          const data = (await resp.json()) as MenuExtractionDraft;
          setDraft(data);
          showToast('Vision AI extracted menu draft — please verify before publishing!');
          return;
        }
      }
      // Local Demo Sandbox OCR Fallback
      const sim = buildSimulatedExtractionDraft(fileToSend.name, selectedHostel.id, weekStartDate);
      setDraft(sim);
      showToast('Extracted draft in Demo OCR Sandbox — review validation issues below.');
    } catch {
      const sim = buildSimulatedExtractionDraft(fileToSend.name, selectedHostel.id, weekStartDate);
      setDraft(sim);
      showToast('Backend offline: generated Demo OCR draft for verification.');
    } finally {
      setExtracting(false);
    }
  };

  const updateSlotDishes = (day: DayName, slot: StructuredSlotName, dishesText: string) => {
    const items = dishesText.split(',').map((s) => s.trim());
    setDraft((prev) => ({
      ...prev,
      extraction_status: 'extracted',
      requires_verification: true,
      days: prev.days.map((d) =>
        d.day !== day
          ? d
          : {
              ...d,
              [slot]: {
                ...(d[slot] ?? { category: 'vegetarian', confidence: 1 }),
                items,
              },
            }
      ),
    }));
  };

  const updateSlotCategory = (day: DayName, slot: StructuredSlotName, category: MealCategory) => {
    setDraft((prev) => ({
      ...prev,
      extraction_status: 'extracted',
      requires_verification: true,
      days: prev.days.map((d) =>
        d.day !== day
          ? d
          : {
              ...d,
              [slot]: {
                ...(d[slot] ?? { items: [], confidence: 1 }),
                category,
              },
            }
      ),
    }));
  };

  const addMissingDay = (dayName: DayName) => {
    const newDay: DayMenuStructured = {
      day: dayName,
      breakfast: { items: ['Chole Kulche', 'Milk', 'Tea'], category: 'vegetarian', confidence: 1 },
      lunch: { items: ['Veg Pulao', 'Raita', 'Dal Fry'], category: 'vegetarian', confidence: 1 },
      evening_snacks: { items: ['Veg Sandwich', 'Tea'], category: 'vegetarian', confidence: 1 },
      dinner: { items: ['Shahi Paneer', 'Chicken Biryani', 'Naan'], category: 'non_vegetarian', confidence: 1 },
    };
    setDraft((prev) => ({
      ...prev,
      days: [...prev.days, newDay].sort(
        (a, b) => CANONICAL_DAYS.indexOf(a.day) - CANONICAL_DAYS.indexOf(b.day)
      ),
    }));
    showToast(`Added ${dayName} template to draft.`);
  };

  const autoFixErrors = () => {
    setDraft((prev) => ({
      ...prev,
      days: prev.days.map((d) => {
        const next: DayMenuStructured = { ...d };
        for (const { key } of CANONICAL_SLOTS) {
          const entry = next[key];
          if (!entry) continue;
          const seen = new Set<string>();
          const deduped = entry.items
            .map((i) => i.trim())
            .filter((i) => {
              if (!i) return false;
              const low = i.toLowerCase();
              if (seen.has(low)) return false;
              seen.add(low);
              return true;
            });
          const hasNonVeg = deduped.some(isNonVegDish);
          next[key] = {
            ...entry,
            items: deduped,
            category: hasNonVeg ? 'non_vegetarian' : 'vegetarian',
          };
        }
        return next;
      }),
    }));
    showToast('Auto-deduplicated dishes and fixed veg/non-veg categories.');
  };

  const handleVerifyAndPublish = async () => {
    if (liveValidation.has_errors) {
      showToast('Resolve all blocking errors before publishing to students.');
      return;
    }
    setPublishing(true);
    try {
      if (accessToken && !draft.upload_id.startsWith('demo-')) {
        await fetch(
          `${API_BASE.replace(/\/$/, '')}/menus/${draft.upload_id}/verify`,
          {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/json',
              Authorization: `Bearer ${accessToken}`,
            },
            body: JSON.stringify({ days: draft.days, allow_warnings: true }),
          }
        );
      }
      publishStructuredWeeklyMenu(draft.days);
      setDraft((prev) => ({
        ...prev,
        extraction_status: 'verified',
        requires_verification: false,
      }));
    } finally {
      setPublishing(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <SectionHeader
        title="AI Mess Menu Extraction & Verification"
        subtitle={`Upload weekly menu images or PDFs for ${selectedHostel.name}. Menus are NEVER published to students until verified here.`}
        action={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setShowJson((v) => !v)}>
              <Code2 className="w-4 h-4" />
              {showJson ? 'Hide JSON' : 'Inspect JSON'}
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/weekly-menu')}>
              <CalendarCheck className="w-4 h-4" />
              Student Weekly Calendar
            </Button>
          </div>
        }
      />

      {/* Step 1: Upload JPG / PNG / PDF */}
      <Card className="p-5 sm:p-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
          <div className="lg:col-span-7 space-y-3">
            <div className="flex items-center gap-2">
              <Badge tone="orange">Step 1 · Upload Menu File</Badge>
              <span className="text-xs font-semibold text-charcoal-600">
                Supports JPG, PNG, PDF (max 10 MB)
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border hover:border-brand-orange text-sm font-bold text-charcoal cursor-pointer">
                <FileUp className="w-4 h-4 text-brand-orange" />
                {selectedFile ? selectedFile.name : 'Choose JPG / PNG / PDF'}
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
                  className="hidden"
                  onChange={(e) => handleFilePick(e.target.files?.[0])}
                />
              </label>

              <input
                type="date"
                value={weekStartDate}
                onChange={(e) => setWeekStartDate(e.target.value)}
                className="px-3 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-semibold"
              />

              <Button onClick={handleExtract} disabled={extracting || !selectedFile}>
                <Sparkles className="w-4 h-4" />
                {extracting ? 'Extracting with Vision AI...' : 'Run AI Extraction'}
              </Button>
            </div>

            <p className="text-xs text-charcoal-600">
              Active draft: <span className="font-bold text-charcoal">{draft.file_name}</span> · Provider:{' '}
              <span className="font-semibold">{draft.extractor_provider}</span> · Avg Confidence:{' '}
              <span className="font-bold text-charcoal">{Math.round(draft.avg_confidence * 100)}%</span>
            </p>
          </div>

          <div className="lg:col-span-5">
            {previewUrl ? (
              <div className="rounded-xl border border-warm-border overflow-hidden max-h-36 bg-warm-surface flex items-center justify-center">
                <img src={previewUrl} alt="Uploaded menu preview" className="object-contain max-h-36" />
              </div>
            ) : (
              <div className="rounded-xl border border-dashed border-warm-border p-4 bg-warm-surface/60 flex items-center gap-3 text-xs text-charcoal-600">
                <FileImage className="w-6 h-6 text-brand-orange shrink-0" />
                <span>
                  Currently inspecting sample OCR extraction draft with intentional edge cases (missing
                  Sunday, duplicate dish, and veg/non-veg mismatch) to demonstrate validation.
                </span>
              </div>
            )}
          </div>
        </div>
      </Card>

      {/* Step 2: Validation Report Banner */}
      <Card
        className={`p-5 space-y-3 ${
          liveValidation.has_errors
            ? 'border-red-300 bg-red-50/50'
            : liveValidation.is_valid
              ? 'border-savings-border bg-savings-light/40'
              : 'border-amber-200 bg-amber-50/50'
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            {liveValidation.has_errors ? (
              <AlertTriangle className="w-5 h-5 text-red-600 shrink-0" />
            ) : (
              <ShieldCheck className="w-5 h-5 text-savings shrink-0" />
            )}
            <div>
              <h3 className="text-sm sm:text-base font-extrabold text-charcoal">
                {liveValidation.has_errors
                  ? `Validation Blocked Publishing (${liveValidation.issues.length} issue(s) detected)`
                  : liveValidation.is_valid
                    ? 'All 7 Days & Categories Validated — Ready to Publish'
                    : `Ready with ${liveValidation.issues.length} warning(s)`}
              </h3>
              <p className="text-xs text-charcoal-600">
                Checks missing days, duplicate dishes within slots, and veg/non-veg classification mismatches.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(liveValidation.duplicate_dishes.length > 0 ||
              liveValidation.category_mismatches.length > 0) && (
              <Button size="sm" variant="outline" onClick={autoFixErrors}>
                <Wrench className="w-3.5 h-3.5 text-brand-orange" />
                Auto-Fix Duplicates &amp; Categories
              </Button>
            )}
            {liveValidation.missing_days.map((day) => (
              <Button
                key={day}
                size="sm"
                variant="outline"
                onClick={() => addMissingDay(day as DayName)}
              >
                <Plus className="w-3.5 h-3.5" />
                Add {day}
              </Button>
            ))}
          </div>
        </div>

        {liveValidation.issues.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-1">
            {liveValidation.issues.map((issue, idx) => (
              <div
                key={`${issue.code}-${idx}`}
                className={`px-3 py-2 rounded-xl border text-xs font-semibold flex items-center justify-between gap-2 ${
                  issue.severity === 'error'
                    ? 'bg-white border-red-200 text-red-700'
                    : 'bg-white border-amber-200 text-amber-800'
                }`}
              >
                <span>{issue.message}</span>
                <Badge tone={issue.severity === 'error' ? 'red' : 'amber'}>
                  {issue.severity.toUpperCase()}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Optional Structured JSON Preview */}
      {showJson && (
        <Card className="p-5 bg-charcoal text-stone-100 overflow-x-auto">
          <p className="text-xs font-bold uppercase tracking-wider text-brand-orange mb-2">
            Extracted Structured JSON Output
          </p>
          <pre className="text-xs leading-relaxed">
            {JSON.stringify(
              draft.days.map((d) => ({
                day: d.day,
                breakfast: d.breakfast ? { items: d.breakfast.items, category: d.breakfast.category } : null,
                lunch: d.lunch ? { items: d.lunch.items, category: d.lunch.category } : null,
                evening_snacks: d.evening_snacks
                  ? { items: d.evening_snacks.items, category: d.evening_snacks.category }
                  : null,
                dinner: d.dinner ? { items: d.dinner.items, category: d.dinner.category } : null,
              })),
              null,
              2
            )}
          </pre>
        </Card>
      )}

      {/* Step 3: Human-in-the-Loop Verification Table */}
      <Card className="p-5 sm:p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Badge tone={draft.extraction_status === 'verified' ? 'green' : 'amber'}>
                {draft.extraction_status === 'verified'
                  ? 'Verified & Live for Students'
                  : 'Unverified Draft · Edit Before Publishing'}
              </Badge>
            </div>
            <h3 className="text-lg font-extrabold text-charcoal mt-1">
              Verify Extracted Weekly Slots ({draft.days.length} / 7 Days)
            </h3>
          </div>

          <Button
            variant="savings"
            size="lg"
            disabled={liveValidation.has_errors || publishing}
            onClick={handleVerifyAndPublish}
          >
            <CheckCircle2 className="w-4 h-4" />
            {publishing ? 'Saving...' : 'Verify & Publish to Students'}
          </Button>
        </div>

        <div className="space-y-4">
          {draft.days.map((dayObj) => (
            <div
              key={dayObj.day}
              className="p-4 rounded-2xl border border-warm-border bg-warm-surface/60 space-y-3"
            >
              <div className="flex items-center justify-between">
                <h4 className="text-base font-extrabold text-charcoal">{dayObj.day}</h4>
                <span className="text-xs font-semibold text-charcoal-600">
                  4 Meal Slots
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {CANONICAL_SLOTS.map(({ key, label }) => {
                  const slotData = dayObj[key];
                  return (
                    <div
                      key={key}
                      className="p-3 rounded-xl bg-white border border-warm-border space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold uppercase text-charcoal-700">{label}</span>
                        <div className="flex items-center gap-2">
                          <select
                            value={slotData?.category ?? 'vegetarian'}
                            onChange={(e) =>
                              updateSlotCategory(dayObj.day, key, e.target.value as MealCategory)
                            }
                            className={`px-2 py-0.5 rounded-lg text-xs font-bold border cursor-pointer ${
                              slotData?.category === 'non_vegetarian'
                                ? 'bg-red-50 text-red-700 border-red-200'
                                : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            }`}
                          >
                            <option value="vegetarian">Vegetarian</option>
                            <option value="non_vegetarian">Non-Vegetarian</option>
                          </select>
                          <span className="text-[11px] font-semibold text-charcoal-500">
                            {Math.round((slotData?.confidence ?? 0.9) * 100)}%
                          </span>
                        </div>
                      </div>

                      <input
                        type="text"
                        value={slotData?.items.join(', ') ?? ''}
                        onChange={(e) => updateSlotDishes(dayObj.day, key, e.target.value)}
                        placeholder="Comma-separated dishes..."
                        className="w-full px-3 py-1.5 rounded-lg bg-warm-surface border border-warm-border text-xs sm:text-sm font-medium text-charcoal focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
