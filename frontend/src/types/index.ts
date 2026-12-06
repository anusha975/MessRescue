export type UserRole = 'student' | 'hostel_rep' | 'restaurant_partner' | 'ops_admin';

export type MealSlot = 'breakfast' | 'lunch' | 'snacks' | 'dinner';

export type SkipRiskLevel = 'low' | 'medium' | 'high';

export type BatchStatus =
  | 'predicted'
  | 'open'
  | 'locked'
  | 'confirmed'
  | 'preparing'
  | 'out_for_delivery'
  | 'delivered'
  | 'cancelled';

export type ExtractionStatus = 'extracted' | 'verified' | 'failed';

export interface DropPoint {
  id: string;
  hostelId: string;
  label: string;
  landmark: string;
  walkingMins: number;
}

export interface Hostel {
  id: string;
  name: string;
  code: string;
  campusName: string;
  studentCapacity: number;
  coordinates: { x: number; y: number };
  dropPoints: DropPoint[];
}

export interface SkipFactor {
  label: string;
  impactPercent: number;
  direction: 'up' | 'down';
}

export interface MessMealCard {
  id: string;
  hostelId: string;
  dayIndex: number; // 0 = Mon ... 6 = Sun
  dayLabel: string;
  dateLabel: string;
  isToday?: boolean;
  slot: MealSlot;
  timeWindow: string;
  dishes: string[];
  vegOnly: boolean;
  caloriesApprox: number;
  aiConfidence: number; // 0-1
  skipProbability: number; // 0-1
  predictedSkipCount: number;
  riskLevel: SkipRiskLevel;
  topFactors: SkipFactor[];
  linkedBatchId?: string;
  verifiedByRep: boolean;
  isDemo: true;
}

export interface FeeTierBracket {
  minOrders: number;
  maxOrders: number | null;
  feePerOrder: number;
  label: string;
}

export interface RestaurantDish {
  id: string;
  restaurantId: string;
  name: string;
  description: string;
  category: string;
  price: number;
  isVeg: boolean;
  spiceLevel?: 'mild' | 'medium' | 'spicy';
  prepMins: number;
  rating: number;
  tags: string[];
  isBestseller?: boolean;
  isAvailable: boolean;
}

export interface Restaurant {
  id: string;
  name: string;
  cuisines: string[];
  rating: number;
  reviewCount: number;
  distanceKm: number;
  avgPrepMins: number;
  baseSoloDeliveryFee: number;
  minBatchSize: number;
  maxBatchCapacity: number;
  coordinates: { x: number; y: number };
  accentColor: string;
  badgeText?: string;
  dishes: RestaurantDish[];
  isDemo: true;
}

export interface PooledBatch {
  id: string;
  hostelId: string;
  restaurantId: string;
  mealSlot: MealSlot;
  dateLabel: string;
  cutoffTimeLabel: string;
  minutesToCutoff: number;
  estimatedDeliveryLabel: string;
  status: BatchStatus;
  currentOrderCount: number;
  minOrdersRequired: number;
  maxOrdersCapacity: number;
  baseSoloFee: number;
  currentFeePerOrder: number;
  feeTiers: FeeTierBracket[];
  skipProbability: number;
  predictedSkipCount: number;
  triggerSource: 'auto_prediction' | 'hostel_rep' | 'ops_admin';
  popularDishes: string[];
  isDemo: true;
}

export interface CartItem {
  dish: RestaurantDish;
  quantity: number;
}

export interface OrderTimelineStep {
  key: BatchStatus;
  label: string;
  timestampLabel?: string;
  description: string;
  completed: boolean;
  active: boolean;
}

export type OrderLifecycleStatus =
  | 'Cart'
  | 'Waiting for batch'
  | 'Batch confirmed'
  | 'Restaurant accepted'
  | 'Preparing'
  | 'Ready for pickup'
  | 'Dispatched'
  | 'Delivered'
  | 'Cancelled';

export interface AppNotification {
  id: string;
  orderId?: string;
  title: string;
  message: string;
  createdAtLabel: string;
  isRead: boolean;
}

export interface StudentOrder {
  id: string;
  orderCode: string;
  batchId: string;
  restaurantId: string;
  restaurantName: string;
  hostelName: string;
  dropPointLabel: string;
  mealSlot: MealSlot;
  dateLabel: string;
  items: { dishName: string; quantity: number; unitPrice: number }[];
  subtotal: number;
  deliveryFeePaid: number;
  soloDeliveryFee: number;
  passDiscount: number;
  totalPaid: number;
  totalSavings: number;
  status: BatchStatus;
  lifecycleStatus: OrderLifecycleStatus;
  sandboxTxnId: string;
  paymentMethod: string;
  createdAtLabel: string;
  riderName?: string;
  riderPhone?: string;
  etaMins?: number;
  timeline: OrderTimelineStep[];
  isDemo: true;
}

export interface PassPlan {
  id: string;
  name: string;
  tagline: string;
  priceMonthly: number;
  originalPriceMonthly: number;
  badge?: string;
  features: string[];
  zeroFeeThresholdOrders: number;
  prioritySlotMinutes: number;
}

export interface AssistantMessage {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  timestamp: string;
  recommendedBatches?: {
    batchId: string;
    restaurantName: string;
    dishName: string;
    price: number;
    pooledFee: number;
    cutoffLabel: string;
    reason: string;
  }[];
}

export interface CampusEvent {
  id: string;
  dateLabel: string;
  title: string;
  type: 'exam' | 'holiday' | 'fest' | 'normal';
  impactPercent: number;
}

export interface ExtractedMenuDraft {
  id: string;
  fileName: string;
  uploadedAt: string;
  status: ExtractionStatus;
  avgConfidence: number;
  rows: {
    id: string;
    dayLabel: string;
    slot: MealSlot;
    dishesText: string;
    confidence: number;
    edited: boolean;
  }[];
}
