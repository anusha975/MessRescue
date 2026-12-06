import React, { createContext, useContext, useMemo, useState } from 'react';
import {
  DEMO_ASSISTANT_SEED,
  DEMO_BATCHES,
  DEMO_CAMPUS_EVENTS,
  DEMO_HOSTELS,
  DEMO_MENU_DRAFTS,
  DEMO_ORDERS,
  DEMO_PASS_PLANS,
  DEMO_RESTAURANTS,
  DEMO_WEEKLY_MENU,
  STANDARD_FEE_TIERS,
} from '../lib/demoData';
import { computeDynamicFeeBreakdown, type FeeSubscriptionStatus } from '../lib/feeCalculator';
import { getFeeForCount } from '../lib/formatters';
import { CANONICAL_DAYS, type DayMenuStructured } from '../lib/menuIntelligence';
import type {
  AppNotification,
  AssistantMessage,
  BatchStatus,
  CampusEvent,
  CartItem,
  ExtractedMenuDraft,
  Hostel,
  MealSlot,
  MessMealCard,
  OrderLifecycleStatus,
  PooledBatch,
  Restaurant,
  RestaurantDish,
  StudentOrder,
  UserRole,
} from '../types';

export interface RetentionConfigState {
  weeklyPassPrice: number;
  monthlyPassPrice: number;
  passFeeCap: number;
  passFreeMinOrders: number;
  studentBundleDiscountPct: number;
  referralBonusReferrer: number;
  referralBonusReferee: number;
  streakTargetOrders: number;
  streakBonusDineCash: number;
  dineoutGroupDiscountPct: number;
}

export interface PassSubscriptionState {
  planType: 'weekly' | 'monthly' | null;
  status: 'active' | 'cancelled' | 'expired' | 'none';
  daysRemaining: number;
  expiresAtLabel: string;
  discountEligible: boolean;
  sandboxTxnId?: string;
}

export interface RewardHistoryEntry {
  id: string;
  amount: number;
  txType: 'credit' | 'debit';
  source: string;
  description: string;
  createdAtLabel: string;
}

export type UiStateMode = 'ready' | 'loading' | 'empty' | 'error';

interface AppContextValue {
  role: UserRole;
  setRole: (role: UserRole) => void;
  uiStateMode: UiStateMode;
  setUiStateMode: (mode: UiStateMode) => void;

  hostels: Hostel[];
  selectedHostelId: string;
  setSelectedHostelId: (id: string) => void;
  selectedHostel: Hostel;
  selectedDropPointId: string;
  setSelectedDropPointId: (id: string) => void;
  selectedSlot: MealSlot;
  setSelectedSlot: (slot: MealSlot) => void;

  weeklyMenu: MessMealCard[];
  verifyAndSaveMenuDraft: (draftId: string, rows: ExtractedMenuDraft['rows']) => void;
  publishStructuredWeeklyMenu: (days: DayMenuStructured[]) => void;
  menuDrafts: ExtractedMenuDraft[];
  campusEvents: CampusEvent[];
  addCampusEvent: (ev: Omit<CampusEvent, 'id'>) => void;

  restaurants: Restaurant[];
  batches: PooledBatch[];
  simulateBatchJoin: (batchId: string) => void;
  openBackupBatchForMeal: (restaurantId: string, mealSlot: MealSlot) => PooledBatch;
  advanceBatchStatus: (batchId: string, nextStatus: BatchStatus) => void;

  activeBatchId: string;
  setActiveBatchId: (batchId: string) => void;
  cart: CartItem[];
  addToCart: (dish: RestaurantDish, batchId?: string) => void;
  updateCartQty: (dishId: string, delta: number) => void;
  clearCart: () => void;
  cartCount: number;
  cartSubtotal: number;

  activePassId: string;
  subscribeToPass: (planId: string) => void;
  retentionConfig: RetentionConfigState;
  updateRetentionConfig: (cfg: RetentionConfigState) => void;
  passSubscription: PassSubscriptionState;
  subscribePassPlan: (planType: 'weekly' | 'monthly') => void;
  renewPassSubscription: () => void;
  cancelPassSubscription: () => void;
  referralCode: string;
  referralRedeemed: boolean;
  dineCashBalance: number;
  streakCount: number;
  rewardHistory: RewardHistoryEntry[];
  applyFriendReferral: (code: string) => void;
  recordMealStreak: () => void;
  spendDineCash: (amount: number, description: string) => boolean;

  orders: StudentOrder[];
  activeOrderId: string;
  setActiveOrderId: (id: string) => void;
  placePooledOrder: (paymentMethod: string, instructions: string) => StudentOrder;
  cancelStudentOrder: (orderId: string) => void;
  advanceStudentOrderStatus: (orderId: string, nextStatus: OrderLifecycleStatus) => void;

  notifications: AppNotification[];
  markAllNotificationsRead: () => void;

  assistantMessages: AssistantMessage[];
  sendAssistantQuery: (query: string) => void;

  toastMessage: string | null;
  showToast: (msg: string) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [role, setRole] = useState<UserRole>('student');
  const [uiStateMode, setUiStateMode] = useState<UiStateMode>('ready');

  const [selectedHostelId, setSelectedHostelIdState] = useState<string>(DEMO_HOSTELS[0].id);
  const [selectedDropPointId, setSelectedDropPointId] = useState<string>(DEMO_HOSTELS[0].dropPoints[0].id);
  const [selectedSlot, setSelectedSlot] = useState<MealSlot>('dinner');

  const [weeklyMenu, setWeeklyMenu] = useState<MessMealCard[]>(DEMO_WEEKLY_MENU);
  const [menuDrafts, setMenuDrafts] = useState<ExtractedMenuDraft[]>(DEMO_MENU_DRAFTS);
  const [campusEvents, setCampusEvents] = useState<CampusEvent[]>(DEMO_CAMPUS_EVENTS);

  const [batches, setBatches] = useState<PooledBatch[]>(DEMO_BATCHES);
  const [activeBatchId, setActiveBatchId] = useState<string>(DEMO_BATCHES[0].id);
  const [cart, setCart] = useState<CartItem[]>([
    { dish: DEMO_RESTAURANTS[0].dishes[0], quantity: 1 },
  ]);

  const [activePassId, setActivePassId] = useState<string>('plan-free');
  const [retentionConfig, setRetentionConfig] = useState<RetentionConfigState>({
    weeklyPassPrice: 29,
    monthlyPassPrice: 99,
    passFeeCap: 9,
    passFreeMinOrders: 10,
    studentBundleDiscountPct: 15,
    referralBonusReferrer: 30,
    referralBonusReferee: 25,
    streakTargetOrders: 5,
    streakBonusDineCash: 40,
    dineoutGroupDiscountPct: 12,
  });
  const [passSubscription, setPassSubscription] = useState<PassSubscriptionState>({
    planType: null,
    status: 'none',
    daysRemaining: 0,
    expiresAtLabel: 'Not subscribed',
    discountEligible: false,
  });
  const [referralCode] = useState<string>('RESCUE-AARAV7');
  const [referralRedeemed, setReferralRedeemed] = useState<boolean>(false);
  const [dineCashBalance, setDineCashBalance] = useState<number>(55);
  const [streakCount, setStreakCount] = useState<number>(3);
  const [rewardHistory, setRewardHistory] = useState<RewardHistoryEntry[]>([
    {
      id: 'rw-1',
      amount: 30,
      txType: 'credit',
      source: 'referral',
      description: 'Referral reward — Wing-mate Rohan joined (Simulated)',
      createdAtLabel: '2 days ago',
    },
    {
      id: 'rw-2',
      amount: 25,
      txType: 'credit',
      source: 'order_cashback',
      description: 'Pooled batch early-bird bonus #MR-8310 (Simulated)',
      createdAtLabel: 'Nov 30',
    },
  ]);
  const [orders, setOrders] = useState<StudentOrder[]>(DEMO_ORDERS);
  const [activeOrderId, setActiveOrderId] = useState<string>(DEMO_ORDERS[0].id);
  const [notifications, setNotifications] = useState<AppNotification[]>([
    {
      id: 'notif-1',
      orderId: DEMO_ORDERS[0].id,
      title: 'Order #MR-8492: Preparing',
      message: 'Deccan Handi & Biryani started bulk thermal crate packing for Nilgiri Hostel.',
      createdAtLabel: '5m ago',
      isRead: false,
    },
  ]);
  const [assistantMessages, setAssistantMessages] = useState<AssistantMessage[]>(DEMO_ASSISTANT_SEED);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const pushNotification = (title: string, message: string, orderId?: string) => {
    setNotifications((prev) => [
      {
        id: `notif-${Date.now()}`,
        orderId,
        title,
        message,
        createdAtLabel: 'Just now',
        isRead: false,
      },
      ...prev,
    ]);
  };

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, isRead: true })));
  };

  const showToast = (msg: string) => {
    setToastMessage(msg);
    window.setTimeout(() => {
      setToastMessage((curr) => (curr === msg ? null : curr));
    }, 3400);
  };

  const setSelectedHostelId = (id: string) => {
    setSelectedHostelIdState(id);
    const hostel = DEMO_HOSTELS.find((h) => h.id === id) ?? DEMO_HOSTELS[0];
    setSelectedDropPointId(hostel.dropPoints[0]?.id ?? '');
  };

  const selectedHostel = useMemo(
    () => DEMO_HOSTELS.find((h) => h.id === selectedHostelId) ?? DEMO_HOSTELS[0],
    [selectedHostelId]
  );

  const simulateBatchJoin = (batchId: string) => {
    setBatches((prev) =>
      prev.map((b) => {
        if (b.id !== batchId || b.currentOrderCount >= b.maxOrdersCapacity) return b;
        const nextCount = b.currentOrderCount + 1;
        const nextFee = getFeeForCount(nextCount, b.feeTiers);
        return {
          ...b,
          currentOrderCount: nextCount,
          currentFeePerOrder: nextFee,
        };
      })
    );
    showToast('Simulated +1 hostel student joining pool — fee meter updated!');
  };

  const openBackupBatchForMeal = (restaurantId: string, mealSlot: MealSlot): PooledBatch => {
    const existing = batches.find(
      (b) => b.hostelId === selectedHostelId && b.restaurantId === restaurantId && b.mealSlot === mealSlot && b.status === 'open'
    );
    if (existing) {
      showToast('Batch is already open for this restaurant & slot.');
      return existing;
    }
    const restaurant = DEMO_RESTAURANTS.find((r) => r.id === restaurantId) ?? DEMO_RESTAURANTS[0];
    const newBatch: PooledBatch = {
      id: `batch-${Date.now()}`,
      hostelId: selectedHostelId,
      restaurantId,
      mealSlot,
      dateLabel: 'Tonight (Wed, Dec 2)',
      cutoffTimeLabel: mealSlot === 'dinner' ? '8:35 PM' : '5:30 PM',
      minutesToCutoff: 45,
      estimatedDeliveryLabel: mealSlot === 'dinner' ? '9:00 PM – 9:10 PM' : '5:55 PM – 6:05 PM',
      status: 'open',
      currentOrderCount: 3,
      minOrdersRequired: restaurant.minBatchSize,
      maxOrdersCapacity: restaurant.maxBatchCapacity,
      baseSoloFee: restaurant.baseSoloDeliveryFee,
      currentFeePerOrder: getFeeForCount(3, STANDARD_FEE_TIERS),
      feeTiers: STANDARD_FEE_TIERS,
      skipProbability: 0.72,
      predictedSkipCount: Math.round(selectedHostel.studentCapacity * 0.72),
      triggerSource: role === 'ops_admin' ? 'ops_admin' : 'hostel_rep',
      popularDishes: restaurant.dishes.slice(0, 2).map((d) => d.name),
      isDemo: true,
    };
    setBatches((prev) => [newBatch, ...prev]);
    showToast(`Opened new pooled backup batch with ${restaurant.name}`);
    return newBatch;
  };

  const advanceBatchStatus = (batchId: string, nextStatus: BatchStatus) => {
    const lifecycleMap: Record<BatchStatus, OrderLifecycleStatus> = {
      predicted: 'Cart',
      open: 'Waiting for batch',
      locked: 'Batch confirmed',
      confirmed: 'Restaurant accepted',
      preparing: 'Preparing',
      out_for_delivery: 'Dispatched',
      delivered: 'Delivered',
      cancelled: 'Cancelled',
    };
    const nextLifecycle = lifecycleMap[nextStatus] ?? 'Waiting for batch';

    setBatches((prev) =>
      prev.map((b) => (b.id === batchId ? { ...b, status: nextStatus } : b))
    );
    setOrders((prev) =>
      prev.map((o) => {
        if (o.batchId !== batchId) return o;
        return {
          ...o,
          status: nextStatus,
          lifecycleStatus: nextLifecycle,
          timeline: o.timeline.map((step) => ({
            ...step,
            completed: step.key === nextStatus ? false : step.completed || step.key === o.status,
            active: step.key === nextStatus,
          })),
        };
      })
    );
    showToast(`Batch status updated to ${nextStatus.replace(/_/g, ' ').toUpperCase()}`);
  };

  const addToCart = (dish: RestaurantDish, batchId?: string) => {
    const targetBatch =
      batches.find((b) => b.id === batchId) ??
      batches.find((b) => b.restaurantId === dish.restaurantId && b.status === 'open') ??
      batches[0];

    if (targetBatch && targetBatch.id !== activeBatchId) {
      setActiveBatchId(targetBatch.id);
      setCart([{ dish, quantity: 1 }]);
      showToast(`Switched pool to ${dish.name} batch`);
      return;
    }

    setCart((prev) => {
      const sameRestaurant = prev.length === 0 || prev[0].dish.restaurantId === dish.restaurantId;
      const base = sameRestaurant ? prev : [];
      const existing = base.find((i) => i.dish.id === dish.id);
      if (existing) {
        return base.map((i) => (i.dish.id === dish.id ? { ...i, quantity: i.quantity + 1 } : i));
      }
      return [...base, { dish, quantity: 1 }];
    });
    showToast(`Added ${dish.name} to pooled basket`);
  };

  const updateCartQty = (dishId: string, delta: number) => {
    setCart((prev) =>
      prev
        .map((item) =>
          item.dish.id === dishId ? { ...item, quantity: item.quantity + delta } : item
        )
        .filter((item) => item.quantity > 0)
    );
  };

  const clearCart = () => setCart([]);

  const cartCount = useMemo(() => cart.reduce((acc, item) => acc + item.quantity, 0), [cart]);
  const cartSubtotal = useMemo(
    () => cart.reduce((acc, item) => acc + item.dish.price * item.quantity, 0),
    [cart]
  );

  const subscribeToPass = (planId: string) => {
    setActivePassId(planId);
    const plan = DEMO_PASS_PLANS.find((p) => p.id === planId);
    showToast(`Activated ${plan?.name ?? 'Mess Rescue Pass'} (Demo Subscription)`);
  };

  const updateRetentionConfig = (cfg: RetentionConfigState) => {
    setRetentionConfig(cfg);
    showToast('Admin Pass & Rewards configuration updated across campus!');
  };

  const subscribePassPlan = (planType: 'weekly' | 'monthly') => {
    const days = planType === 'weekly' ? 7 : 30;
    const price = planType === 'weekly' ? retentionConfig.weeklyPassPrice : retentionConfig.monthlyPassPrice;
    const expDate = new Date(Date.now() + days * 86400000).toLocaleDateString('en-IN', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
    setActivePassId(planType === 'weekly' ? 'plan-pro' : 'plan-semester');
    setPassSubscription({
      planType,
      status: 'active',
      daysRemaining: days,
      expiresAtLabel: expDate,
      discountEligible: true,
      sandboxTxnId: `SBX-PASS-${Math.random().toString(36).slice(2, 8).toUpperCase()}`,
    });
    showToast(`Subscribed to ${planType === 'weekly' ? 'Weekly' : 'Monthly'} Pass (₹${price} Simulated)`);
  };

  const renewPassSubscription = () => {
    if (!passSubscription.planType) return;
    const addDays = passSubscription.planType === 'weekly' ? 7 : 30;
    const nextDays = passSubscription.daysRemaining + addDays;
    const expDate = new Date(Date.now() + nextDays * 86400000).toLocaleDateString('en-IN', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
    setPassSubscription((prev) => ({
      ...prev,
      status: 'active',
      daysRemaining: nextDays,
      expiresAtLabel: expDate,
      discountEligible: true,
    }));
    setActivePassId(passSubscription.planType === 'weekly' ? 'plan-pro' : 'plan-semester');
    showToast(`Renewed ${passSubscription.planType} pass (+${addDays} days, Simulated)`);
  };

  const cancelPassSubscription = () => {
    setPassSubscription((prev) => ({
      ...prev,
      status: 'cancelled',
      discountEligible: false,
    }));
    setActivePassId('plan-free');
    showToast('Pass subscription cancelled — fee discounts deactivated.');
  };

  const applyFriendReferral = (code: string) => {
    const clean = code.trim().toUpperCase();
    if (!clean || clean === referralCode) {
      showToast('Enter a valid friend referral code (cannot use your own).');
      return;
    }
    if (referralRedeemed) {
      showToast('Referral code already redeemed for this account.');
      return;
    }
    setReferralRedeemed(true);
    setDineCashBalance((b) => b + retentionConfig.referralBonusReferee);
    setRewardHistory((prev) => [
      {
        id: `rw-${Date.now()}`,
        amount: retentionConfig.referralBonusReferee,
        txType: 'credit',
        source: 'referral',
        description: `Applied friend referral code ${clean} (Simulated)`,
        createdAtLabel: 'Just now',
      },
      ...prev,
    ]);
    showToast(`Earned ₹${retentionConfig.referralBonusReferee} DineCash from referral ${clean}!`);
  };

  const recordMealStreak = () => {
    const nextStreak = streakCount + 1;
    setStreakCount(nextStreak);
    if (nextStreak % retentionConfig.streakTargetOrders === 0) {
      setDineCashBalance((b) => b + retentionConfig.streakBonusDineCash);
      setRewardHistory((prev) => [
        {
          id: `rw-${Date.now()}`,
          amount: retentionConfig.streakBonusDineCash,
          txType: 'credit',
          source: 'streak_bonus',
          description: `${retentionConfig.streakTargetOrders}-meal streak milestone unlocked! (Simulated)`,
          createdAtLabel: 'Just now',
        },
        ...prev,
      ]);
      showToast(`Streak milestone! +₹${retentionConfig.streakBonusDineCash} DineCash credited.`);
    } else {
      showToast(`Meal streak updated: ${nextStreak} orders!`);
    }
  };

  const spendDineCash = (amount: number, description: string): boolean => {
    if (amount <= 0) return true;
    if (amount > dineCashBalance) {
      showToast(`Insufficient DineCash balance (₹${dineCashBalance}).`);
      return false;
    }
    setDineCashBalance((b) => Number((b - amount).toFixed(2)));
    setRewardHistory((prev) => [
      {
        id: `rw-${Date.now()}`,
        amount,
        txType: 'debit',
        source: 'dineout_split',
        description,
        createdAtLabel: 'Just now',
      },
      ...prev,
    ]);
    return true;
  };

  const placePooledOrder = (paymentMethod: string, instructions: string): StudentOrder => {
    const batch = batches.find((b) => b.id === activeBatchId) ?? batches[0];
    const restaurant =
      DEMO_RESTAURANTS.find((r) => r.id === batch.restaurantId) ?? DEMO_RESTAURANTS[0];
    const dropPoint =
      selectedHostel.dropPoints.find((dp) => dp.id === selectedDropPointId) ??
      selectedHostel.dropPoints[0];

    const nextCount = batch.currentOrderCount + 1;
    const subStatus: FeeSubscriptionStatus =
      activePassId === 'plan-semester'
        ? 'semester_pass'
        : activePassId === 'plan-pro'
          ? 'pro_pass'
          : 'free';
    const breakdown = computeDynamicFeeBreakdown({
      soloDeliveryCost: batch.baseSoloFee,
      totalRiderBatchCost: 100,
      confirmedOrders: nextCount,
      minGuaranteedBatchSize: batch.minOrdersRequired,
      swiggyPromoSubsidyPerOrder: 0,
      subscriptionStatus: subStatus,
      minimumGuaranteeMode: 'fallback_to_solo_on_failure',
      batchFailedFallback: false,
    });
    const rawPoolFee = breakdown.deliveryCostPerOrder;
    const passDiscount = breakdown.passDiscount;
    const finalFee = breakdown.studentDeliveryFee;
    const orderCode = `MR-${Math.floor(8500 + Math.random() * 1400)}`;

    const newOrder: StudentOrder = {
      id: `ord-${Date.now()}`,
      orderCode,
      batchId: batch.id,
      restaurantId: restaurant.id,
      restaurantName: restaurant.name,
      hostelName: selectedHostel.name,
      dropPointLabel: dropPoint.label,
      mealSlot: batch.mealSlot,
      dateLabel: batch.dateLabel,
      items: cart.map((c) => ({
        dishName: c.dish.name,
        quantity: c.quantity,
        unitPrice: c.dish.price,
      })),
      subtotal: cartSubtotal,
      deliveryFeePaid: finalFee,
      soloDeliveryFee: batch.baseSoloFee,
      passDiscount,
      totalPaid: cartSubtotal + finalFee,
      totalSavings: batch.baseSoloFee - finalFee,
      status: 'open',
      lifecycleStatus: 'Waiting for batch',
      sandboxTxnId: `SBX-TXN-${Math.random().toString(36).slice(2, 10).toUpperCase()}`,
      paymentMethod,
      createdAtLabel: 'Just now',
      riderName: 'Pooled Rider Assigned at Cutoff',
      etaMins: 32,
      isDemo: true,
      timeline: [
        {
          key: 'open',
          label: `Joined Pooled Batch #${orderCode}`,
          timestampLabel: 'Just now',
          description: `Order #${nextCount} in ${restaurant.name} pool${instructions ? ` · Note: ${instructions}` : ''}`,
          completed: false,
          active: true,
        },
        {
          key: 'locked',
          label: `Batch Locks at ${batch.cutoffTimeLabel}`,
          description: 'Final delivery fee locks or drops further if more students join',
          completed: false,
          active: false,
        },
        {
          key: 'confirmed',
          label: 'Restaurant Bulk Acceptance',
          description: `${restaurant.name} confirms pooled prep`,
          completed: false,
          active: false,
        },
        {
          key: 'preparing',
          label: 'Thermal Hostel Crate Packing',
          description: `Packed for ${selectedHostel.code} · ${dropPoint.label}`,
          completed: false,
          active: false,
        },
        {
          key: 'out_for_delivery',
          label: 'Single Rider Bulk Dispatch',
          description: '1 Swiggy partner delivers entire hostel batch',
          completed: false,
          active: false,
        },
        {
          key: 'delivered',
          label: `Delivered at ${dropPoint.label}`,
          description: 'Pickup with hostel gate verification PIN',
          completed: false,
          active: false,
        },
      ],
    };

    setBatches((prev) =>
      prev.map((b) =>
        b.id === batch.id
          ? { ...b, currentOrderCount: nextCount, currentFeePerOrder: rawPoolFee }
          : b
      )
    );
    setOrders((prev) => [newOrder, ...prev]);
    setActiveOrderId(newOrder.id);
    setCart([]);
    pushNotification(
      `Order #${orderCode} Joined Pool`,
      `Joined ${restaurant.name} pool at ${formatFeeLabel(finalFee)} delivery fee.`,
      newOrder.id
    );
    showToast(`Order ${orderCode} joined pool! Saved ₹${batch.baseSoloFee - finalFee} on delivery.`);
    return newOrder;
  };

  const formatFeeLabel = (amt: number) => `₹${Math.round(amt)}`;

  const cancelStudentOrder = (orderId: string) => {
    const target = orders.find((o) => o.id === orderId);
    if (!target) return;
    if (target.lifecycleStatus !== 'Waiting for batch' && target.lifecycleStatus !== 'Cart') {
      showToast('Orders can only be cancelled before batch confirmation.');
      return;
    }

    setOrders((prev) =>
      prev.map((o) =>
        o.id === orderId ? { ...o, status: 'cancelled', lifecycleStatus: 'Cancelled' } : o
      )
    );
    // Remove cancelled order from pooled batch calculations
    setBatches((prev) =>
      prev.map((b) => {
        if (b.id !== target.batchId) return b;
        const nextCount = Math.max(0, b.currentOrderCount - 1);
        const nextFee = getFeeForCount(Math.max(1, nextCount), b.feeTiers);
        return { ...b, currentOrderCount: nextCount, currentFeePerOrder: nextFee };
      })
    );
    pushNotification(
      `Order #${target.orderCode} Cancelled`,
      'Cancelled before cutoff, removed from pool count, and sandbox payment refunded.',
      target.id
    );
    showToast(`Order #${target.orderCode} cancelled & removed from pool.`);
  };

  const advanceStudentOrderStatus = (orderId: string, nextStatus: OrderLifecycleStatus) => {
    const target = orders.find((o) => o.id === orderId);
    if (!target) return;
    setOrders((prev) =>
      prev.map((o) =>
        o.id === orderId ? { ...o, lifecycleStatus: nextStatus } : o
      )
    );
    pushNotification(
      `Order #${target.orderCode}: ${nextStatus}`,
      `Status updated to ${nextStatus}.`,
      target.id
    );
    showToast(`Order #${target.orderCode} advanced to ${nextStatus}`);
  };

  const verifyAndSaveMenuDraft = (draftId: string, rows: ExtractedMenuDraft['rows']) => {
    setMenuDrafts((prev) =>
      prev.map((d) => (d.id === draftId ? { ...d, status: 'verified', rows } : d))
    );
    setWeeklyMenu((prev) =>
      prev.map((card) => {
        const match = rows.find((r) => r.slot === card.slot && card.dayLabel.startsWith(r.dayLabel.slice(0, 3)));
        if (!match) return card;
        return {
          ...card,
          dishes: match.dishesText.split(',').map((s) => s.trim()).filter(Boolean),
          verifiedByRep: true,
        };
      })
    );
    showToast('AI-extracted weekly menu verified & published to students!');
  };

  const publishStructuredWeeklyMenu = (days: DayMenuStructured[]) => {
    const slotMeta: Record<'breakfast' | 'lunch' | 'snacks' | 'dinner', { timeWindow: string; key: 'breakfast' | 'lunch' | 'evening_snacks' | 'dinner' }> = {
      breakfast: { timeWindow: '7:30 AM – 9:30 AM', key: 'breakfast' },
      lunch: { timeWindow: '12:15 PM – 2:15 PM', key: 'lunch' },
      snacks: { timeWindow: '4:45 PM – 6:00 PM', key: 'evening_snacks' },
      dinner: { timeWindow: '7:30 PM – 9:30 PM', key: 'dinner' },
    };
    const dateLabels = ['Nov 30', 'Dec 1', 'Dec 2', 'Dec 3', 'Dec 4', 'Dec 5', 'Dec 6'];

    setWeeklyMenu((prev) => {
      const updated = [...prev];
      days.forEach((dayObj) => {
        const dayIndex = CANONICAL_DAYS.indexOf(dayObj.day);
        if (dayIndex < 0) return;
        (['breakfast', 'lunch', 'snacks', 'dinner'] as const).forEach((slot) => {
          const entry = dayObj[slotMeta[slot].key];
          if (!entry) return;
          const existingIdx = updated.findIndex(
            (m) => m.dayIndex === dayIndex && m.slot === slot
          );
          if (existingIdx >= 0) {
            updated[existingIdx] = {
              ...updated[existingIdx],
              dishes: entry.items,
              vegOnly: entry.category === 'vegetarian',
              aiConfidence: entry.confidence,
              verifiedByRep: true,
            };
          } else {
            updated.push({
              id: `mm-${dayObj.day.slice(0, 3).toLowerCase()}-${slot}`,
              hostelId: selectedHostelId,
              dayIndex,
              dayLabel: dayObj.day.slice(0, 3),
              dateLabel: dateLabels[dayIndex] ?? 'This Week',
              isToday: dayIndex === 2,
              slot,
              timeWindow: slotMeta[slot].timeWindow,
              dishes: entry.items,
              vegOnly: entry.category === 'vegetarian',
              caloriesApprox: 580,
              aiConfidence: entry.confidence,
              skipProbability: 0.25,
              predictedSkipCount: 58,
              riskLevel: 'low',
              topFactors: [{ label: 'Newly verified Hostel Rep menu', impactPercent: 10, direction: 'down' }],
              verifiedByRep: true,
              isDemo: true,
            });
          }
        });
      });
      return updated;
    });
    showToast('Verified 7-day mess menu saved & published to Student Calendar!');
  };

  const addCampusEvent = (ev: Omit<CampusEvent, 'id'>) => {
    setCampusEvents((prev) => [{ ...ev, id: `ev-${Date.now()}` }, ...prev]);
    showToast('Campus calendar event added — skip predictions recalculated.');
  };

  const sendAssistantQuery = (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    const userMsg: AssistantMessage = {
      id: `msg-${Date.now()}-u`,
      sender: 'user',
      text: trimmed,
      timestamp: 'Just now',
    };

    const lower = trimmed.toLowerCase();
    const isProtein = lower.includes('protein') || lower.includes('gym') || lower.includes('healthy');
    const isBudget = lower.includes('budget') || lower.includes('cheap') || lower.includes('150') || lower.includes('under');
    const isVeg = lower.includes('veg') || lower.includes('paneer');

    const recs = [];
    if (isProtein) {
      recs.push({
        batchId: 'batch-tonight-protein',
        restaurantName: 'BowlCraft Macro Kitchen',
        dishName: isVeg ? 'High-Protein Soya & Paneer Tikka Burrito Bowl' : 'Peri-Peri Grilled Chicken Quinoa Bowl',
        price: isVeg ? 209 : 239,
        pooledFee: batches.find((b) => b.id === 'batch-tonight-protein')?.currentFeePerOrder ?? 40,
        cutoffLabel: 'Cutoff 8:40 PM',
        reason: '40g+ protein macro profile; 1 more student drops delivery fee from ₹40 to ₹25.',
      });
    }
    if (isBudget || recs.length === 0) {
      recs.push({
        batchId: 'batch-tonight-tandoor',
        restaurantName: 'Dilli Tandoor & Thali Co.',
        dishName: 'Homestyle Rajma Chawal & Boondi Raita',
        price: 139,
        pooledFee: batches.find((b) => b.id === 'batch-tonight-tandoor')?.currentFeePerOrder ?? 5,
        cutoffLabel: 'Cutoff 8:20 PM',
        reason: 'Lowest ₹5 pooled delivery fee unlocked (22+ students) — total under ₹145.',
      });
    }
    if (!isProtein && (isVeg || recs.length < 2)) {
      recs.push({
        batchId: 'batch-tonight-wok',
        restaurantName: 'Wok & Roll Express',
        dishName: 'Chilli Garlic Hakka Noodles + Manchurian',
        price: 165,
        pooledFee: batches.find((b) => b.id === 'batch-tonight-wok')?.currentFeePerOrder ?? 25,
        cutoffLabel: 'Cutoff 8:30 PM',
        reason: 'Fast 13-min prep & only 2 more orders needed to drop fee from ₹25 to ₹12.',
      });
    }

    const botMsg: AssistantMessage = {
      id: `msg-${Date.now()}-a`,
      sender: 'assistant',
      timestamp: 'Just now',
      text: isProtein
        ? `Matched your high-protein preference against ${batches.length} live pooled batches at ${selectedHostel.code}:`
        : isBudget
          ? `Here are the highest-savings open batches under your budget for ${selectedHostel.code} tonight:`
          : `Based on tonight's 78% skip-risk dinner at ${selectedHostel.name}, here are the best grounded options open right now:`,
      recommendedBatches: recs,
    };

    setAssistantMessages((prev) => [...prev, userMsg, botMsg]);
  };

  return (
    <AppContext.Provider
      value={{
        role,
        setRole,
        uiStateMode,
        setUiStateMode,
        hostels: DEMO_HOSTELS,
        selectedHostelId,
        setSelectedHostelId,
        selectedHostel,
        selectedDropPointId,
        setSelectedDropPointId,
        selectedSlot,
        setSelectedSlot,
        weeklyMenu,
        verifyAndSaveMenuDraft,
        publishStructuredWeeklyMenu,
        menuDrafts,
        campusEvents,
        addCampusEvent,
        restaurants: DEMO_RESTAURANTS,
        batches,
        simulateBatchJoin,
        openBackupBatchForMeal,
        advanceBatchStatus,
        activeBatchId,
        setActiveBatchId,
        cart,
        addToCart,
        updateCartQty,
        clearCart,
        cartCount,
        cartSubtotal,
        activePassId,
        subscribeToPass,
        retentionConfig,
        updateRetentionConfig,
        passSubscription,
        subscribePassPlan,
        renewPassSubscription,
        cancelPassSubscription,
        referralCode,
        referralRedeemed,
        dineCashBalance,
        streakCount,
        rewardHistory,
        applyFriendReferral,
        recordMealStreak,
        spendDineCash,
        orders,
        activeOrderId,
        setActiveOrderId,
        placePooledOrder,
        cancelStudentOrder,
        advanceStudentOrderStatus,
        notifications,
        markAllNotificationsRead,
        assistantMessages,
        sendAssistantQuery,
        toastMessage,
        showToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
