import React, { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Layers,
  RefreshCw,
  Search,
  Server,
  ShoppingCart,
  ShieldAlert,
} from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { apiRequest } from '../../lib/apiClient';
import { formatINR } from '../../lib/formatters';
import { Badge, Button, Card } from '../ui/Primitives';

interface McpStatusData {
  mode: string;
  active_provider: 'live_swiggy_mcp' | 'mock_swiggy_mcp_adapter';
  is_mock: boolean;
  oauth_token_configured: boolean;
  food_endpoint: string;
  dineout_endpoint: string;
  unified_endpoint: string;
  auth_protocol: string;
  v1_cart_cap_inr: number;
  supported_in_mcp: string[];
  unsupported_in_mcp: string[];
  custom_mess_rescue_features: string[];
}

interface McpRestaurantItem {
  id?: string;
  name: string;
  cuisines: string[];
  avgRating?: number;
  areaName?: string;
  distanceKm?: number;
  deliveryTimeRange?: string;
  availabilityStatus: string;
  offer?: string;
}

interface McpMenuDish {
  menu_item_id?: string;
  id?: string;
  name: string;
  price?: number;
  isVeg?: boolean;
  inStock?: number;
}

interface McpRestaurantMenuData {
  restaurant: { id?: string; name?: string };
  categories: Array<{ title: string; items: McpMenuDish[] }>;
  is_mock: boolean;
  provider: string;
}

interface McpCartData {
  cart_id?: string;
  item_count: number;
  pricing: {
    item_total: number;
    delivery_charge: number;
    taxes_and_charges: number;
    to_pay: number;
  };
  exceeds_v1_cap_inr_1000: boolean;
  is_mock: boolean;
  provider: string;
  boundary_note: string;
}

export const SwiggyMcpDiscoveryPanel: React.FC = () => {
  const { accessToken } = useAuth();
  const [expanded, setExpanded] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusData, setStatusData] = useState<McpStatusData | null>(null);
  const [query, setQuery] = useState('biryani');
  const [restaurants, setRestaurants] = useState<McpRestaurantItem[]>([]);
  const [selectedMenu, setSelectedMenu] = useState<McpRestaurantMenuData | null>(null);
  const [cartPreview, setCartPreview] = useState<McpCartData | null>(null);

  const loadMcpOverviewAndSearch = async () => {
    setLoading(true);
    setError(null);
    try {
      const [statusRes, searchRes] = await Promise.all([
        apiRequest<McpStatusData>('/mcp/status', { token: accessToken }),
        apiRequest<{ restaurants: McpRestaurantItem[] }>(
          `/mcp/restaurants?query=${encodeURIComponent(query.trim() || 'biryani')}`,
          { token: accessToken }
        ),
      ]);
      setStatusData(statusRes);
      setRestaurants(searchRes.restaurants || []);
    } catch (err) {
      setError(
        err instanceof Error
          ? `Backend /mcp unavailable (${err.message}). Start FastAPI backend to test Live/Mock Swiggy MCP.`
          : 'Failed to reach FastAPI /mcp endpoints.'
      );
    } finally {
      setLoading(false);
    }
  };

  const inspectMenu = async (restaurantId: string) => {
    setLoading(true);
    setError(null);
    try {
      const menu = await apiRequest<McpRestaurantMenuData>(
        `/mcp/restaurants/${encodeURIComponent(restaurantId)}/menu?page=1&page_size=5`,
        { token: accessToken }
      );
      setSelectedMenu(menu);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch MCP menu');
    } finally {
      setLoading(false);
    }
  };

  const testAddToMcpCart = async (restaurantId: string, restaurantName: string, menuItemId: string) => {
    setLoading(true);
    setError(null);
    try {
      const cart = await apiRequest<McpCartData>('/mcp/cart', {
        method: 'POST',
        token: accessToken,
        body: JSON.stringify({
          restaurantId,
          restaurantName,
          addressId: 'mock-addr-kitsw-a',
          cartItems: [{ menu_item_id: menuItemId, quantity: 1 }],
        }),
      });
      setCartPreview(cart);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update MCP cart');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="p-5 border border-warm-border space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2 flex-wrap">
            <Server className="w-4 h-4 text-brand-orange" />
            <h3 className="text-base font-extrabold text-charcoal">
              Swiggy MCP Integration Gateway
            </h3>
            {statusData ? (
              <Badge tone={statusData.is_mock ? 'amber' : 'green'}>
                {statusData.is_mock ? 'Simulated Adapter (No OAuth)' : 'Live Swiggy MCP'}
              </Badge>
            ) : (
              <Badge tone="neutral">Backend-Proxied MCP Client</Badge>
            )}
          </div>
          <p className="text-xs text-charcoal-600">
            Architecture: <code>Frontend → FastAPI /api/v1/mcp/* → SwiggyMcpClient → mcp.swiggy.com/food</code>.
            Custom hostel pooling, dynamic fee splits &amp; skip-risk ML run strictly in Mess Rescue.
          </p>
        </div>

        <Button
          size="sm"
          variant="outline"
          onClick={() => {
            const next = !expanded;
            setExpanded(next);
            if (next && !statusData) {
              void loadMcpOverviewAndSearch();
            }
          }}
        >
          <Cpu className="w-3.5 h-3.5" />
          {expanded ? 'Hide MCP Inspector' : 'Inspect Swiggy MCP'}
        </Button>
      </div>

      {expanded && (
        <div className="space-y-4 pt-2 border-t border-warm-border">
          <div className="flex flex-col sm:flex-row gap-2">
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-charcoal-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Query Swiggy MCP search_restaurants (e.g., biryani, thali, protein)"
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-warm-border text-xs bg-white"
              />
            </div>
            <Button size="sm" onClick={() => void loadMcpOverviewAndSearch()} disabled={loading}>
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Query FastAPI /mcp
            </Button>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {statusData && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-warm-surface border border-warm-border space-y-1.5">
                <p className="font-bold text-charcoal flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-savings" />
                  Supported via Swiggy MCP ({statusData.food_endpoint})
                </p>
                <ul className="list-disc pl-4 space-y-0.5 text-charcoal-700">
                  {statusData.supported_in_mcp.slice(0, 4).map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="p-3 rounded-xl bg-warm-surface border border-warm-border space-y-1.5">
                <p className="font-bold text-charcoal flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-brand-orange" />
                  Unsupported in MCP / Owned by Mess Rescue
                </p>
                <ul className="list-disc pl-4 space-y-0.5 text-charcoal-700">
                  {statusData.unsupported_in_mcp.slice(0, 4).map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {restaurants.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-bold text-charcoal uppercase tracking-wide flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-brand-orange" />
                `search_restaurants` Results ({statusData?.is_mock ? 'Simulated Adapter' : 'Live Swiggy'})
              </p>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {restaurants.map((rest) => (
                  <div
                    key={rest.id ?? rest.name}
                    className="p-3 rounded-xl border border-warm-border bg-white space-y-2 text-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-bold text-charcoal">{rest.name}</p>
                        <p className="text-charcoal-500">
                          {rest.cuisines.slice(0, 2).join(' · ')} · {rest.distanceKm ?? '—'} km
                        </p>
                      </div>
                      <Badge tone={rest.availabilityStatus === 'OPEN' ? 'green' : 'neutral'}>
                        {rest.availabilityStatus}
                      </Badge>
                    </div>
                    {rest.id && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void inspectMenu(rest.id!)}
                        disabled={loading}
                      >
                        Fetch `get_restaurant_menu`
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {selectedMenu && (
            <div className="p-3 rounded-xl border border-warm-border bg-warm-surface space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <p className="font-bold text-charcoal">
                  `get_restaurant_menu` — {selectedMenu.restaurant.name}
                </p>
                <Badge tone={selectedMenu.is_mock ? 'amber' : 'green'}>
                  {selectedMenu.provider}
                </Badge>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {selectedMenu.categories.flatMap((c) => c.items).map((item) => (
                  <div
                    key={item.menu_item_id ?? item.id ?? item.name}
                    className="p-2.5 rounded-lg bg-white border border-warm-border flex items-center justify-between gap-2"
                  >
                    <div>
                      <p className="font-semibold text-charcoal">{item.name}</p>
                      <p className="text-charcoal-500">{formatINR(item.price ?? 0)}</p>
                    </div>
                    {selectedMenu.restaurant.id && (item.menu_item_id || item.id) && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          void testAddToMcpCart(
                            selectedMenu.restaurant.id!,
                            selectedMenu.restaurant.name || 'Restaurant',
                            (item.menu_item_id || item.id)!
                          )
                        }
                        disabled={loading}
                      >
                        <ShoppingCart className="w-3 h-3" />
                        Test MCP Cart
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {cartPreview && (
            <div className="p-3 rounded-xl border border-brand-orange-border bg-brand-orange-soft text-xs space-y-1">
              <div className="flex items-center justify-between gap-2">
                <p className="font-bold text-charcoal">
                  `update_food_cart → get_food_cart` ({cartPreview.item_count} item)
                </p>
                <Badge tone={cartPreview.is_mock ? 'amber' : 'green'}>
                  {cartPreview.provider}
                </Badge>
              </div>
              <p className="text-charcoal-700">
                Item total {formatINR(cartPreview.pricing.item_total)} · Solo delivery{' '}
                {formatINR(cartPreview.pricing.delivery_charge)} · To pay{' '}
                <strong>{formatINR(cartPreview.pricing.to_pay)}</strong>
              </p>
              <p className="text-[11px] text-charcoal-600">{cartPreview.boundary_note}</p>
            </div>
          )}
        </div>
      )}
    </Card>
  );
};
