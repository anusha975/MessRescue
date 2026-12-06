import React, { useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  Clock,
  Minus,
  Plus,
  Search,
  ShoppingBag,
  Star,
  Users,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { Badge, Button, Card, SectionHeader, VegIndicator } from '../../components/ui/Primitives';
import { AsyncBoundary, EmptyState } from '../../components/ui/StateViews';
import { SwiggyMcpDiscoveryPanel } from '../../components/mcp/SwiggyMcpDiscoveryPanel';
import { formatINR, getNextTierInfo } from '../../lib/formatters';

export const RestaurantSelectionPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialRestId = searchParams.get('restaurant');

  const {
    uiStateMode,
    setUiStateMode,
    restaurants,
    batches,
    selectedHostel,
    cart,
    addToCart,
    updateCartQty,
    cartCount,
    cartSubtotal,
  } = useApp();

  const [selectedRestId, setSelectedRestId] = useState<string>(
    initialRestId ?? restaurants[0].id
  );
  const [searchQuery, setSearchQuery] = useState('');
  const [vegOnly, setVegOnly] = useState(false);

  const filteredRestaurants = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return restaurants.filter((r) => {
      const matchesRest =
        !q ||
        r.name.toLowerCase().includes(q) ||
        r.cuisines.some((c) => c.toLowerCase().includes(q)) ||
        r.dishes.some((d) => d.name.toLowerCase().includes(q));
      const matchesVeg = !vegOnly || r.dishes.some((d) => d.isVeg);
      return matchesRest && matchesVeg;
    });
  }, [restaurants, searchQuery, vegOnly]);

  const activeRestaurant =
    filteredRestaurants.find((r) => r.id === selectedRestId) ??
    filteredRestaurants[0] ??
    null;

  const activeBatch = activeRestaurant
    ? batches.find((b) => b.restaurantId === activeRestaurant.id && b.status === 'open')
    : undefined;

  const visibleDishes = activeRestaurant
    ? activeRestaurant.dishes.filter((d) => {
        const vegOk = !vegOnly || d.isVeg;
        const q = searchQuery.trim().toLowerCase();
        const searchOk =
          !q ||
          d.name.toLowerCase().includes(q) ||
          d.tags.some((t) => t.toLowerCase().includes(q)) ||
          activeRestaurant.name.toLowerCase().includes(q);
        return vegOk && searchOk;
      })
    : [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Partner Restaurants & Pooled Menus"
          subtitle={`Select dishes to join an active ${selectedHostel.code} dinner pool and lock lower delivery fees.`}
          action={
            cartCount > 0 && (
              <Button onClick={() => navigate('/checkout')}>
                <ShoppingBag className="w-4 h-4" />
                Checkout ({cartCount}) · {formatINR(cartSubtotal)}
              </Button>
            )
          }
        />

        {/* Search & Veg Filter */}
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-charcoal-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search biryani, rajma, momos, protein bowls..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-warm-border text-sm focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
            />
          </div>
          <button
            onClick={() => setVegOnly((v) => !v)}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer inline-flex items-center gap-2 ${
              vegOnly
                ? 'bg-emerald-700 text-white border-emerald-700'
                : 'bg-white text-charcoal border-warm-border hover:bg-warm-surface'
            }`}
          >
            <VegIndicator isVeg />
            Pure Veg Filter {vegOnly ? 'ON' : 'OFF'}
          </button>
        </div>

        {!activeRestaurant ? (
          <EmptyState
            title="No matching partner restaurants"
            description="Try clearing your search query or toggling off the Pure Veg filter."
            actionLabel="Reset Filters"
            onAction={() => {
              setSearchQuery('');
              setVegOnly(false);
            }}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Restaurant List */}
            <div className="lg:col-span-5 space-y-3">
              {filteredRestaurants.map((rest) => {
                const batch = batches.find((b) => b.restaurantId === rest.id && b.status === 'open');
                const isSelected = rest.id === activeRestaurant.id;
                const nextTier = batch ? getNextTierInfo(batch.currentOrderCount, batch.feeTiers) : null;

                return (
                  <Card
                    key={rest.id}
                    hoverable
                    onClick={() => setSelectedRestId(rest.id)}
                    className={`p-4 space-y-3 ${
                      isSelected ? 'ring-2 ring-brand-orange border-brand-orange' : ''
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-base font-extrabold text-charcoal">{rest.name}</h3>
                          {rest.badgeText && <Badge tone="orange">{rest.badgeText}</Badge>}
                        </div>
                        <p className="text-xs text-charcoal-600 mt-0.5">
                          {rest.cuisines.join(' · ')} · {rest.distanceKm} km · {rest.avgPrepMins}m prep
                        </p>
                      </div>
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-savings-light text-savings text-xs font-extrabold">
                        <Star className="w-3 h-3 fill-savings" />
                        {rest.rating}
                      </span>
                    </div>

                    {batch && (
                      <div className="flex items-center justify-between p-2.5 rounded-xl bg-warm-surface border border-warm-border text-xs">
                        <span className="font-semibold text-charcoal inline-flex items-center gap-1.5">
                          <Users className="w-3.5 h-3.5 text-brand-orange" />
                          {batch.currentOrderCount} in pool · Fee{' '}
                          <strong className="text-savings">{formatINR(batch.currentFeePerOrder)}</strong>
                        </span>
                        <span className="text-charcoal-600 font-medium inline-flex items-center gap-1">
                          <Clock className="w-3 h-3" /> {batch.minutesToCutoff}m left
                        </span>
                      </div>
                    )}
                    {nextTier && !nextTier.isMaxTier && (
                      <p className="text-[11px] font-semibold text-brand-orange">
                        {nextTier.ordersNeeded} more orders unlocks {formatINR(nextTier.nextFee)} fee
                      </p>
                    )}
                  </Card>
                );
              })}
            </div>

            {/* Selected Restaurant Dishes */}
            <div className="lg:col-span-7 space-y-4">
              <Card className="p-5 sm:p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-warm-border pb-4">
                  <div>
                    <h3 className="text-xl font-extrabold text-charcoal">{activeRestaurant.name}</h3>
                    <p className="text-xs text-charcoal-600">
                      {activeBatch
                        ? `Pooled batch open · Cutoff ${activeBatch.cutoffTimeLabel} · Current Fee ${formatINR(activeBatch.currentFeePerOrder)}`
                        : 'Standard partner catalog'}
                    </p>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => navigate('/slot-drop')}>
                    Drop Point: {selectedHostel.code}
                  </Button>
                </div>

                {visibleDishes.length === 0 ? (
                  <EmptyState
                    title="No dishes match your filter"
                    description="Adjust your veg or keyword filter to see dishes from this restaurant."
                    actionLabel="Clear Filters"
                    onAction={() => {
                      setSearchQuery('');
                      setVegOnly(false);
                    }}
                  />
                ) : (
                  <div className="space-y-3">
                    {visibleDishes.map((dish) => {
                      const inCart = cart.find((c) => c.dish.id === dish.id);
                      return (
                        <div
                          key={dish.id}
                          className="p-4 rounded-2xl border border-warm-border bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                        >
                          <div className="space-y-1.5 flex-1">
                            <div className="flex items-center gap-2 flex-wrap">
                              <VegIndicator isVeg={dish.isVeg} />
                              <h4 className="font-bold text-charcoal text-sm sm:text-base">
                                {dish.name}
                              </h4>
                              {dish.isBestseller && <Badge tone="orange">Bestseller</Badge>}
                            </div>
                            <p className="text-xs text-charcoal-600 leading-relaxed">
                              {dish.description}
                            </p>
                            <div className="flex items-center gap-3 pt-0.5">
                              <span className="text-sm font-extrabold text-charcoal">
                                {formatINR(dish.price)}
                              </span>
                              <span className="text-xs text-charcoal-500">
                                ★ {dish.rating} · {dish.prepMins}m prep
                              </span>
                            </div>
                          </div>

                          <div className="shrink-0 flex items-center justify-end">
                            {inCart ? (
                              <div className="inline-flex items-center gap-2 bg-brand-orange-soft border border-brand-orange-border rounded-xl px-2 py-1">
                                <button
                                  onClick={() => updateCartQty(dish.id, -1)}
                                  className="p-1 rounded-lg hover:bg-white text-brand-orange cursor-pointer"
                                >
                                  <Minus className="w-3.5 h-3.5" />
                                </button>
                                <span className="text-sm font-extrabold text-brand-orange min-w-[20px] text-center">
                                  {inCart.quantity}
                                </span>
                                <button
                                  onClick={() => updateCartQty(dish.id, 1)}
                                  className="p-1 rounded-lg hover:bg-white text-brand-orange cursor-pointer"
                                >
                                  <Plus className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            ) : (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => addToCart(dish, activeBatch?.id)}
                              >
                                <Plus className="w-3.5 h-3.5 text-brand-orange" />
                                Add to Pool
                              </Button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {cartCount > 0 && (
                  <div className="pt-3 border-t border-warm-border flex flex-wrap items-center justify-between gap-3">
                    <p className="text-sm font-bold text-charcoal">
                      {cartCount} {cartCount === 1 ? 'item' : 'items'} in basket · Subtotal{' '}
                      {formatINR(cartSubtotal)}
                    </p>
                    <Button onClick={() => navigate('/checkout')}>
                      Continue to Slot &amp; Checkout
                      <ArrowRight className="w-4 h-4" />
                    </Button>
                  </div>
                )}
              </Card>
            </div>
          </div>
        )}

        <SwiggyMcpDiscoveryPanel />
      </AsyncBoundary>
    </div>
  );
};
