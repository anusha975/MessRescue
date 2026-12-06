import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Crown, History, LogOut, MapPin, Save, TrendingDown, User } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card, SectionHeader, StatCard } from '../../components/ui/Primitives';
import { AsyncBoundary } from '../../components/ui/StateViews';
import { formatINR } from '../../lib/formatters';

const MONTHLY_SAVINGS = [
  { month: 'Sep', saved: 190 },
  { month: 'Oct', saved: 340 },
  { month: 'Nov', saved: 425 },
  { month: 'Dec', saved: 280 },
];

export const StudentProfilePage: React.FC = () => {
  const navigate = useNavigate();
  const {
    uiStateMode,
    setUiStateMode,
    selectedHostel,
    orders,
    setActiveOrderId,
    activePassId,
  } = useApp();
  const { user, updateUserProfile, logout } = useAuth();

  const [fullName, setFullName] = useState(user?.fullName ?? 'Aarav Kulkarni');
  const [phone, setPhone] = useState(user?.phone ?? '+91 98201 44120');
  const [roomNumber, setRoomNumber] = useState(user?.roomNumber ?? 'B-214');
  const [prefs, setPrefs] = useState<string[]>(
    user?.dietaryPreferences?.length
      ? user.dietaryPreferences
      : ['High Protein', 'Spice Medium', 'Dinner Pools']
  );
  const [saving, setSaving] = useState(false);

  const togglePref = (tag: string) => {
    setPrefs((prev) =>
      prev.includes(tag) ? prev.filter((p) => p !== tag) : [...prev, tag]
    );
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updateUserProfile({
        fullName: fullName.trim(),
        phone: phone.trim(),
        roomNumber: roomNumber.trim(),
        dietaryPreferences: prefs,
      });
    } finally {
      setSaving(false);
    }
  };

  const totalSaved = orders.reduce((acc, o) => acc + o.totalSavings, 0) + 955;

  const initials = (user?.fullName ?? 'MR')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6 animate-fade-up">
      <AsyncBoundary mode={uiStateMode} onResetMode={() => setUiStateMode('ready')}>
        <SectionHeader
          title="Profile, Session & Order History"
          subtitle="Manage your account details, dietary tags, Rescue Pass, and pooled delivery savings."
          action={
            <Button
              variant="outline"
              onClick={async () => {
                await logout();
                navigate('/login');
              }}
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </Button>
          }
        />

        {/* Profile Header */}
        <Card className="p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-2xl bg-charcoal text-white flex items-center justify-center font-extrabold text-xl">
              {initials}
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-xl font-extrabold text-charcoal">{user?.fullName}</h3>
                <Badge tone="orange">{user?.role.replace('_', ' ').toUpperCase()}</Badge>
                {user?.role === 'student' && (
                  <Badge tone={activePassId === 'plan-free' ? 'neutral' : 'green'}>
                    {activePassId === 'plan-free' ? 'Free Pooler' : 'Rescue Pro Active'}
                  </Badge>
                )}
              </div>
              <p className="text-xs text-charcoal-600 mt-1 flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-brand-orange" />
                {user?.restaurantName
                  ? user.restaurantName
                  : `${user?.hostelName ?? selectedHostel.name}${roomNumber ? ` · Room ${roomNumber}` : ''}`}
                <span>· {user?.email}</span>
              </p>
            </div>
          </div>

          {user?.role === 'student' && (
            <Button variant="outline" onClick={() => navigate('/pass')}>
              <Crown className="w-4 h-4 text-brand-orange" />
              Manage Rescue Pass
            </Button>
          )}
        </Card>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <StatCard
            label="Lifetime Delivery Saved"
            value={formatINR(totalSaved)}
            sublabel="Across 24 pooled hostel batches"
            icon={<TrendingDown className="w-5 h-5" />}
            accent="green"
          />
          <StatCard
            label="Pooled Orders Placed"
            value={`${orders.length + 22}`}
            sublabel="100% on-time porch pickups"
            icon={<History className="w-5 h-5" />}
            accent="orange"
          />
          <StatCard
            label="Session Security"
            value={user?.authMode === 'supabase' ? 'Supabase JWT' : 'Demo Sandbox'}
            sublabel="Role-based access active"
            icon={<User className="w-5 h-5" />}
            accent="charcoal"
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Editable Profile + Preferences */}
          <div className="lg:col-span-5 space-y-5">
            <Card className="p-5 space-y-4">
              <h4 className="text-sm font-bold text-charcoal">Account Profile Settings</h4>
              <form onSubmit={handleSaveProfile} className="space-y-3">
                <div>
                  <label className="text-xs font-bold text-charcoal-600 block mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="text-xs font-bold text-charcoal-600 block mb-1">Phone</label>
                    <input
                      type="text"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-bold text-charcoal-600 block mb-1">Room No.</label>
                    <input
                      type="text"
                      value={roomNumber}
                      onChange={(e) => setRoomNumber(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium"
                    />
                  </div>
                </div>

                <div>
                  <p className="text-xs font-bold text-charcoal-600 mb-2">Dietary &amp; Pool Preferences</p>
                  <div className="flex flex-wrap gap-2">
                    {['Pure Veg', 'High Protein', 'Budget < ₹160', 'Spice Medium', 'Dinner Pools', 'Low Oil'].map(
                      (tag) => {
                        const active = prefs.includes(tag);
                        return (
                          <button
                            key={tag}
                            type="button"
                            onClick={() => togglePref(tag)}
                            className={`px-3 py-1.5 rounded-xl text-xs font-bold border cursor-pointer transition-colors ${
                              active
                                ? 'bg-brand-orange text-white border-brand-orange'
                                : 'bg-warm-surface text-charcoal border-warm-border'
                            }`}
                          >
                            {tag}
                          </button>
                        );
                      }
                    )}
                  </div>
                </div>

                <Button type="submit" className="w-full" disabled={saving}>
                  <Save className="w-4 h-4" />
                  {saving ? 'Saving...' : 'Save Profile Changes'}
                </Button>
              </form>
            </Card>

            <Card className="p-5">
              <h4 className="text-sm font-bold text-charcoal mb-3">Monthly Fee Savings (₹)</h4>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={MONTHLY_SAVINGS}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7E2DA" />
                    <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#57534E' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#57534E' }} unit="₹" />
                    <Tooltip />
                    <Bar dataKey="saved" name="Delivery Saved" fill="#15803D" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Order History */}
          <div className="lg:col-span-7">
            <Card className="p-5 space-y-4">
              <h4 className="text-base font-bold text-charcoal">Personal Pooled Order History</h4>
              <div className="space-y-3">
                {orders.map((ord) => (
                  <div
                    key={ord.id}
                    className="p-4 rounded-2xl border border-warm-border bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-xs font-extrabold text-charcoal">#{ord.orderCode}</span>
                        <Badge tone={ord.lifecycleStatus === 'Delivered' ? 'green' : ord.lifecycleStatus === 'Cancelled' ? 'red' : 'orange'}>
                          {ord.lifecycleStatus}
                        </Badge>
                        <span className="text-xs text-charcoal-500">{ord.createdAtLabel}</span>
                      </div>
                      <p className="text-sm font-bold text-charcoal">{ord.restaurantName}</p>
                      <p className="text-xs text-charcoal-600">
                        {ord.items.map((i) => `${i.quantity}x ${i.dishName}`).join(', ')}
                      </p>
                    </div>

                    <div className="flex sm:flex-col items-center sm:items-end justify-between gap-2 shrink-0">
                      <div className="text-right">
                        <p className="text-sm font-extrabold text-charcoal">{formatINR(ord.totalPaid)}</p>
                        <p className="text-[11px] font-bold text-savings">
                          Saved {formatINR(ord.totalSavings)}
                        </p>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setActiveOrderId(ord.id);
                          navigate(`/orders/${ord.id}`);
                        }}
                      >
                        Order Details
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      </AsyncBoundary>
    </div>
  );
};
