import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock,
  Send,
  Sparkles,
  Store,
  TrendingDown,
  User,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card, SectionHeader, VegIndicator } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1';
const ASSISTANT_ENDPOINT = `${API_BASE.replace(/\/api\/v1\/?$/, '/api/assistant')}/recommend`;

const EXAMPLE_QUERIES = [
  'I need vegetarian food under ₹110, without much spice.',
  'I want high-protein food.',
  'I need dinner delivered before 8:30 PM.',
  "Suggest food available in my hostel's active pooled batches.",
  'Suggest something without spice.',
];

interface GroundedRecommendationCard {
  dishId: string;
  dishName: string;
  restaurantId: string;
  restaurantName: string;
  price: number;
  isVeg: boolean;
  spiceLevel: string;
  isAvailable: boolean;
  batchId: string | null;
  deliverySlot: string | null;
  estimatedPooledFee: number | null;
  soloDeliveryFee: number;
  feeSavings: number;
  canJoinBatch: boolean;
  matchReason: string;
}

interface ChatTurn {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  parserSource?: string;
  fallbackUsed?: boolean;
  constraints?: string[];
  recommendations?: GroundedRecommendationCard[];
}

function parseSlotMins(slotLabel: string): number | null {
  const m = slotLabel.match(/(\d{1,2}):(\d{2})\s*(AM|PM)/i);
  if (!m) return null;
  let hr = Number(m[1]);
  const mn = Number(m[2]);
  const ap = m[3].toUpperCase();
  if (ap === 'PM' && hr !== 12) hr += 12;
  if (ap === 'AM' && hr === 12) hr = 0;
  return hr * 60 + mn;
}

export const AiFoodAssistantPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    restaurants,
    batches,
    addToCart,
    selectedHostel,
  } = useApp();
  const { accessToken } = useAuth();

  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: 'init-1',
      sender: 'assistant',
      text: `Ask me in natural language for vegetarian meals, budget limits, spice preferences, high-protein bowls, or dishes in ${selectedHostel.code}'s open pooled batches. Every suggestion is retrieved directly from live restaurant catalogs and active pools.`,
      parserSource: 'grounded_ready',
    },
  ]);

  const runGroundedLocalSearch = (query: string): ChatTurn => {
    const lower = query.toLowerCase();
    const budgetMatch = lower.match(/(?:under|below|within|max|₹|rs\.?)\s*₹?\s*(\d+)/);
    const maxBudget = budgetMatch ? Number(budgetMatch[1]) : null;
    const isNonVeg = /\bnon[\s-]?veg|\bchicken|\begg\b/.test(lower);
    const isVeg = !isNonVeg && /\bveg(?:etarian)?\b|\bpure veg/.test(lower);
    const isMild = /\b(?:without|no|less|not)\s+(?:much\s+)?spic|\bmild\b/.test(lower);
    const isHighProtein = /\bprotein\b|\bgym\b/.test(lower);
    const activeOnly = /\bactive\b|\bpooled\b|\bbatch/.test(lower);
    const timeMatch = lower.match(/(?:before|by)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)/i);
    let beforeMins: number | null = null;
    if (timeMatch) {
      const raw = timeMatch[1].includes('am') || timeMatch[1].includes('pm') ? timeMatch[1] : `${timeMatch[1]} pm`;
      beforeMins = parseSlotMins(raw);
    }

    const constraints: string[] = [];
    if (maxBudget !== null) constraints.push(`Budget ≤ ₹${maxBudget}`);
    if (isVeg) constraints.push('Vegetarian Only');
    if (isNonVeg) constraints.push('Non-Veg');
    if (isMild) constraints.push('Mild / No Spice');
    if (isHighProtein) constraints.push('High Protein');
    if (beforeMins !== null) constraints.push(`Before ${timeMatch?.[1]}`);
    if (activeOnly) constraints.push('Active Pooled Batches');

    const matches: GroundedRecommendationCard[] = [];

    for (const rest of restaurants) {
      const openBatch = batches.find((b) => b.restaurantId === rest.id && b.status === 'open');
      if (activeOnly && !openBatch) continue;
      if (beforeMins !== null) {
        if (!openBatch) continue;
        const slotMins = parseSlotMins(openBatch.cutoffTimeLabel);
        if (slotMins === null || slotMins > beforeMins) continue;
      }

      for (const dish of rest.dishes) {
        if (!dish.isAvailable) continue;
        if (isVeg && !dish.isVeg) continue;
        if (isNonVeg && dish.isVeg) continue;
        if (maxBudget !== null && dish.price > maxBudget) continue;
        if (isMild && dish.spiceLevel !== 'mild') continue;
        if (
          isHighProtein &&
          !dish.tags.some((t) => t.toLowerCase().includes('protein'))
        ) {
          continue;
        }

        const pooledFee = openBatch ? openBatch.currentFeePerOrder : null;
        const soloFee = openBatch ? openBatch.baseSoloFee : rest.baseSoloDeliveryFee;
        matches.push({
          dishId: dish.id,
          dishName: dish.name,
          restaurantId: rest.id,
          restaurantName: rest.name,
          price: dish.price,
          isVeg: dish.isVeg,
          spiceLevel: dish.spiceLevel ?? 'medium',
          isAvailable: dish.isAvailable,
          batchId: openBatch?.id ?? null,
          deliverySlot: openBatch ? `${openBatch.cutoffTimeLabel} cutoff` : null,
          estimatedPooledFee: pooledFee,
          soloDeliveryFee: soloFee,
          feeSavings: pooledFee !== null ? Math.max(0, soloFee - pooledFee) : 0,
          canJoinBatch: Boolean(openBatch),
          matchReason: openBatch
            ? `Active ${selectedHostel.code} pool · ${dish.tags.slice(0, 2).join(' · ')}`
            : 'Available on restaurant catalog',
        });
      }
    }

    matches.sort((a, b) => a.price - b.price);
    const top = matches.slice(0, 6);

    return {
      id: `bot-${Date.now()}`,
      sender: 'assistant',
      parserSource: 'deterministic_fallback',
      fallbackUsed: true,
      constraints,
      text:
        top.length > 0
          ? `Found ${matches.length} available dish(es) from verified restaurant menus:`
          : 'No currently available menu items match all of those constraints. Try increasing your budget or relaxing the delivery cutoff.',
      recommendations: top,
    };
  };

  const handleAsk = async (rawQuery: string) => {
    const query = rawQuery.trim();
    if (!query || loading) return;

    setTurns((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, sender: 'user', text: query },
    ]);
    setInput('');
    setLoading(true);

    try {
      if (accessToken) {
        const resp = await fetch(ASSISTANT_ENDPOINT, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({ query, hostel_id: selectedHostel.id, limit: 6 }),
        });
        if (resp.ok) {
          const data = await resp.json();
          const c = data.extracted_constraints;
          const pills: string[] = [];
          if (c.max_budget != null) pills.push(`Budget ≤ ₹${c.max_budget}`);
          if (c.is_veg === true) pills.push('Vegetarian Only');
          if (c.is_veg === false) pills.push('Non-Veg');
          if (c.spice_level) pills.push(`Spice: ${c.spice_level}`);
          if (c.deliver_before_time) pills.push(`Before ${c.deliver_before_time}`);
          if (c.prefer_active_batches) pills.push('Active Pooled Batches');

          setTurns((prev) => [
            ...prev,
            {
              id: `bot-${Date.now()}`,
              sender: 'assistant',
              text: data.reply_text,
              parserSource: data.parser_source,
              fallbackUsed: data.fallback_used,
              constraints: pills,
              recommendations: data.recommendations.map((r: any) => ({
                dishId: r.dish_id,
                dishName: r.dish_name,
                restaurantId: r.restaurant_id,
                restaurantName: r.restaurant_name,
                price: r.price,
                isVeg: r.is_veg,
                spiceLevel: r.spice_level,
                isAvailable: r.is_available,
                batchId: r.batch_id,
                deliverySlot: r.delivery_slot,
                estimatedPooledFee: r.estimated_pooled_fee,
                soloDeliveryFee: r.solo_delivery_fee,
                feeSavings: r.fee_savings,
                canJoinBatch: r.can_join_batch,
                matchReason: r.match_reason,
              })),
            },
          ]);
          return;
        }
      }

      // Grounded local fallback when backend isn't running
      setTurns((prev) => [...prev, runGroundedLocalSearch(query)]);
    } catch {
      setTurns((prev) => [...prev, runGroundedLocalSearch(query)]);
    } finally {
      setLoading(false);
    }
  };

  const handleJoinBatchWithItem = (rec: GroundedRecommendationCard) => {
    const allDishes = restaurants.flatMap((r) => r.dishes);
    const dish = allDishes.find((d) => d.id === rec.dishId) ?? {
      id: rec.dishId,
      restaurantId: rec.restaurantId,
      name: rec.dishName,
      description: rec.matchReason,
      category: 'Meals',
      price: rec.price,
      isVeg: rec.isVeg,
      prepMins: 12,
      rating: 4.5,
      tags: [],
      isAvailable: rec.isAvailable,
    };
    addToCart(dish, rec.batchId ?? undefined);
    navigate('/checkout');
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="AI Food Recommendation Assistant"
          subtitle={`Natural-language search grounded strictly in ${selectedHostel.name}'s live restaurant catalogs and open pooled batches.`}
          action={<Badge tone="green">Zero Hallucination · Live Catalog</Badge>}
        />

        <Card className="flex flex-col h-[650px] overflow-hidden">
          {/* Example Prompts */}
          <div className="p-4 border-b border-warm-border bg-warm-surface/70 flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-charcoal-600 inline-flex items-center gap-1 mr-1">
              <Sparkles className="w-3.5 h-3.5 text-brand-orange" /> Try asking:
            </span>
            {EXAMPLE_QUERIES.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => handleAsk(q)}
                className="px-3 py-1 rounded-full bg-white border border-warm-border text-xs font-semibold text-charcoal hover:border-brand-orange hover:text-brand-orange transition-colors cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          {/* Chat Thread */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            {turns.map((turn) => (
              <div
                key={turn.id}
                className={`flex gap-3 ${turn.sender === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {turn.sender === 'assistant' && (
                  <div className="w-8 h-8 rounded-xl bg-brand-orange text-white flex items-center justify-center shrink-0">
                    <Bot className="w-4 h-4" />
                  </div>
                )}

                <div
                  className={`max-w-3xl space-y-3 ${
                    turn.sender === 'user'
                      ? 'bg-charcoal text-white rounded-2xl rounded-tr-sm px-4 py-3'
                      : 'bg-warm-surface border border-warm-border rounded-2xl rounded-tl-sm p-4'
                  }`}
                >
                  {turn.sender === 'assistant' && turn.constraints && turn.constraints.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      {turn.constraints.map((c) => (
                        <Badge key={c} tone="orange">
                          {c}
                        </Badge>
                      ))}
                      {turn.fallbackUsed && (
                        <Badge tone="neutral">Grounded NLP Fallback</Badge>
                      )}
                    </div>
                  )}

                  <p className="text-sm leading-relaxed whitespace-pre-line">{turn.text}</p>

                  {turn.recommendations && turn.recommendations.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                      {turn.recommendations.map((rec) => (
                        <div
                          key={`${rec.dishId}-${rec.restaurantId}`}
                          className="bg-white rounded-xl border border-warm-border p-3.5 space-y-2.5 flex flex-col justify-between"
                        >
                          <div className="space-y-1.5">
                            <div className="flex items-start justify-between gap-2">
                              <div className="flex items-center gap-1.5 min-w-0">
                                <VegIndicator isVeg={rec.isVeg} />
                                <p className="text-sm font-extrabold text-charcoal truncate">
                                  {rec.dishName}
                                </p>
                              </div>
                              <span className="text-sm font-extrabold text-charcoal shrink-0">
                                {formatINR(rec.price)}
                              </span>
                            </div>

                            <p className="text-xs font-bold text-brand-orange flex items-center gap-1">
                              <Store className="w-3.5 h-3.5" />
                              {rec.restaurantName}
                            </p>

                            <div className="flex flex-wrap items-center gap-2 text-[11px] text-charcoal-600">
                              <span className="inline-flex items-center gap-1 font-semibold text-savings">
                                <CheckCircle2 className="w-3 h-3" />
                                {rec.isAvailable ? 'Available' : 'Unavailable'}
                              </span>
                              {rec.deliverySlot && (
                                <span className="inline-flex items-center gap-1 font-semibold">
                                  <Clock className="w-3 h-3" /> {rec.deliverySlot}
                                </span>
                              )}
                            </div>

                            {rec.canJoinBatch && rec.estimatedPooledFee !== null ? (
                              <div className="p-2 rounded-lg bg-savings-light/70 border border-savings-border flex items-center justify-between text-xs">
                                <span className="font-bold text-savings inline-flex items-center gap-1">
                                  <TrendingDown className="w-3.5 h-3.5" />
                                  Pooled fee {formatINR(rec.estimatedPooledFee)}
                                </span>
                                <span className="text-[11px] line-through text-charcoal-500">
                                  {formatINR(rec.soloDeliveryFee)} solo
                                </span>
                              </div>
                            ) : (
                              <p className="text-[11px] text-charcoal-600">
                                Regular solo delivery ({formatINR(rec.soloDeliveryFee)})
                              </p>
                            )}
                          </div>

                          <Button
                            size="sm"
                            className="w-full"
                            onClick={() => handleJoinBatchWithItem(rec)}
                          >
                            {rec.canJoinBatch ? 'Join Batch & Order' : 'Order Dish'}
                            <ArrowRight className="w-3.5 h-3.5" />
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {turn.sender === 'user' && (
                  <div className="w-8 h-8 rounded-xl bg-charcoal-700 text-white flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleAsk(input);
            }}
            className="p-3 sm:p-4 border-t border-warm-border bg-white flex items-center gap-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="e.g., I need vegetarian food under ₹110, without much spice..."
              className="flex-1 px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
            />
            <Button type="submit" disabled={!input.trim() || loading}>
              <Send className="w-4 h-4" />
              <span className="hidden sm:inline">{loading ? 'Searching...' : 'Ask AI'}</span>
            </Button>
          </form>
        </Card>
      </AsyncBoundary>
    </div>
  );
};
