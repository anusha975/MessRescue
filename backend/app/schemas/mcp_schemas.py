from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


McpMode = Literal["auto", "live", "mock"]


class McpToolDefinition(BaseModel):
    name: str
    server: Literal["food", "dineout", "instamart", "scenes"]
    endpoint: str
    stage: str
    behaviour: Literal["read-only", "mutating"]
    description: str
    required_params: List[str] = Field(default_factory=list)
    optional_params: List[str] = Field(default_factory=list)
    output_fields: List[str] = Field(default_factory=list)
    limitations: Optional[str] = None


class McpIntegrationStatusResponse(BaseModel):
    mode: McpMode
    active_provider: Literal["live_swiggy_mcp", "mock_swiggy_mcp_adapter"]
    is_mock: bool
    oauth_token_configured: bool
    food_endpoint: str
    dineout_endpoint: str
    unified_endpoint: str
    staging_endpoint_pattern: str
    auth_protocol: str
    v1_cart_cap_inr: float = 1000.0
    supported_in_mcp: List[str]
    unsupported_in_mcp: List[str]
    custom_mess_rescue_features: List[str]
    official_docs_url: str


class McpToolsListResponse(BaseModel):
    server: Literal["food", "dineout"]
    provider: str
    is_mock: bool
    tools: List[McpToolDefinition]


class McpAddressItem(BaseModel):
    id: str
    addressLine: str
    addressCategory: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class McpAddressesResponse(BaseModel):
    addresses: List[McpAddressItem]
    defaultAddressId: Optional[str] = None
    is_mock: bool
    provider: str
    tool_used: str = "get_addresses"


class McpRestaurantSummary(BaseModel):
    id: Optional[str] = None
    name: str
    cuisines: List[str] = Field(default_factory=list)
    avgRating: Optional[float] = None
    totalRatings: Optional[str] = None
    costForTwo: Optional[str] = None
    areaName: Optional[str] = None
    distanceKm: Optional[float] = None
    deliveryTimeMinutes: Optional[int] = None
    deliveryTimeRange: Optional[str] = None
    veg: Optional[bool] = None
    offer: Optional[str] = None
    availabilityStatus: str = "OPEN"
    nextOpenTime: Optional[str] = None


class McpMenuItemSummary(BaseModel):
    menu_item_id: Optional[str] = None
    id: Optional[str] = None
    name: str
    price: Optional[float] = None
    isVeg: Optional[bool] = None
    description: Optional[str] = None
    category: Optional[str] = None
    inStock: Optional[int] = 1
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    rating: Optional[Any] = None
    hasVariants: Optional[bool] = False
    hasAddons: Optional[bool] = False
    isBestseller: Optional[bool] = False


class McpRestaurantSearchResponse(BaseModel):
    query: str
    restaurants: List[McpRestaurantSummary] = Field(default_factory=list)
    dishes: List[McpMenuItemSummary] = Field(default_factory=list)
    totalRestaurants: Optional[int] = None
    hasMore: bool = False
    nextOffset: Optional[Any] = None
    is_mock: bool
    provider: str
    tool_used: str = "search_restaurants"
    boundary_note: str


class McpMenuCategory(BaseModel):
    title: str
    categoryId: Optional[str] = None
    totalItems: Optional[int] = None
    hasMoreItems: Optional[bool] = False
    items: List[McpMenuItemSummary] = Field(default_factory=list)


class McpRestaurantMenuResponse(BaseModel):
    restaurant: Dict[str, Any]
    categories: List[McpMenuCategory]
    totalCategories: int
    page: int
    pageSize: int
    hasMore: bool
    is_mock: bool
    provider: str
    tool_used: str = "get_restaurant_menu"
    boundary_note: str


class McpMenuSearchResponse(BaseModel):
    query: str
    restaurantIdOfAddedItem: Optional[str] = None
    items: List[McpMenuItemSummary] = Field(default_factory=list)
    totalItems: int = 0
    hasMore: bool = False
    nextOffset: Optional[int] = None
    is_mock: bool
    provider: str
    tool_used: str = "search_menu"


class McpCartItemInput(BaseModel):
    menu_item_id: str
    quantity: int = Field(ge=1, le=20)
    variants: Optional[List[Dict[str, Any]]] = None
    variantsV2: Optional[List[Dict[str, Any]]] = None
    addons: Optional[List[Dict[str, Any]]] = None

    @model_validator(mode="after")
    def validate_single_variant_format(self) -> "McpCartItemInput":
        # Swiggy docs rule: never send both `variants` and `variantsV2`
        if self.variants is not None and self.variantsV2 is not None:
            raise ValueError(
                "Use either `variants` OR `variantsV2` matching the item's search_menu format, never both."
            )
        return self


class McpCartUpdateRequest(BaseModel):
    restaurantId: str
    restaurantName: Optional[str] = None
    addressId: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    cutleryOptIn: Optional[bool] = None
    cartItems: List[McpCartItemInput]


class McpCartLineItem(BaseModel):
    menu_item_id: str
    name: str
    quantity: int
    is_veg: Optional[Any] = True
    subtotal: float
    total: float
    final_price: float
    in_stock: bool = True


class McpCartPricing(BaseModel):
    item_total: float
    delivery_charge: float
    delivery_charge_strikeoff: Optional[float] = None
    taxes_and_charges: float
    to_pay: float


class McpCartOffers(BaseModel):
    coupon_applied: Optional[str] = None
    coupon_discount: float = 0.0
    free_delivery_applied: bool = False


class McpCartResponse(BaseModel):
    cart_id: Optional[str] = None
    restaurant: Optional[Dict[str, Any]] = None
    items: List[McpCartLineItem] = Field(default_factory=list)
    item_count: int = 0
    pricing: McpCartPricing
    offers: McpCartOffers = Field(default_factory=McpCartOffers)
    exceeds_v1_cap_inr_1000: bool = False
    is_mock: bool
    provider: str
    tool_used: str = "update_food_cart -> get_food_cart"
    boundary_note: str


class McpPlaceOrderRequest(BaseModel):
    addressId: str
    paymentMethod: Literal["Cash", "UPI", "SwiggyPay"] = "Cash"
    noteToRestaurant: Optional[str] = None
    intentApp: Optional[str] = None
    generateUPIQR: Optional[bool] = None
    userConfirmed: bool = Field(
        default=False,
        description="Official Swiggy MCP requirement: explicit user confirmation before place_food_order.",
    )


class McpPlaceOrderResponse(BaseModel):
    orderId: Optional[str] = None
    status: str
    normalizedStatus: str
    restaurantName: Optional[str] = None
    totalAmount: Optional[float] = None
    estimatedDelivery: Optional[str] = None
    deliveryAddress: Optional[str] = None
    paymentMethod: str
    items: List[Dict[str, Any]] = Field(default_factory=list)
    is_mock: bool
    provider: str
    tool_used: str = "place_food_order"
    warning: str
