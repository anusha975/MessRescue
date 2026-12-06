import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bot,
  CalendarCheck,
  ChefHat,
  Flame,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
  TrendingDown,
  Users,
} from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../../components/ui/Primitives';
import { formatINR } from '../../lib/formatters';

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { batches } = useApp();
  const { loginAsDemoRole, isSupabaseReady } = useAuth();
  const topBatch = batches[0];

  const launchWorkspace = (role: 'student' | 'hostel_rep' | 'restaurant_partner' | 'ops_admin', route: string) => {
    if (isSupabaseReady) {
      navigate('/login');
      return;
    }
    loginAsDemoRole(role);
    navigate(route);
  };

  return (
    <div className="animate-fade-up">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-warm-border bg-gradient-to-b from-white via-warm-bg to-warm-bg">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 lg:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-brand-orange-soft border border-brand-orange-border text-brand-orange text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              AI-Powered Campus Meal Pooling · Powered by Predictive Demand
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-charcoal tracking-tight leading-[1.08]">
              Predict mess skips.{' '}
              <span className="text-brand-orange">Pool backup meals.</span>{' '}
              Slash delivery fees.
            </h1>

            <p className="text-base sm:text-lg text-charcoal-600 max-w-2xl leading-relaxed">
              Mess Rescue reads weekly hostel mess menus with Vision AI, predicts which meals
              students will skip before peak dinner chaos, and opens pooled restaurant batches so
              delivery fees drop from <span className="font-bold text-charcoal">₹49 to ₹5</span> as
              hostel mates join.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button size="lg" onClick={() => launchWorkspace('student', '/student')}>
                Explore Student App
                <ArrowRight className="w-4 h-4" />
              </Button>
              <Button
                size="lg"
                variant="secondary"
                onClick={() => launchWorkspace('ops_admin', '/ops-dashboard')}
              >
                Swiggy Ops Console
              </Button>
              <Button
                size="lg"
                variant="outline"
                onClick={() => launchWorkspace('student', '/tonight-batch')}
              >
                <Flame className="w-4 h-4 text-brand-orange" />
                See Tonight&apos;s Live Batch
              </Button>
            </div>

            <div className="grid grid-cols-3 gap-4 pt-4 max-w-lg">
              <div>
                <p className="text-2xl sm:text-3xl font-extrabold text-charcoal">78%</p>
                <p className="text-xs font-medium text-charcoal-600">Avg skip detection recall</p>
              </div>
              <div>
                <p className="text-2xl sm:text-3xl font-extrabold text-savings">₹5</p>
                <p className="text-xs font-medium text-charcoal-600">Pooled fee floor (20+)</p>
              </div>
              <div>
                <p className="text-2xl sm:text-3xl font-extrabold text-brand-orange">14x</p>
                <p className="text-xs font-medium text-charcoal-600">Orders per rider trip</p>
              </div>
            </div>
          </div>

          {/* Interactive Hero Preview Card */}
          <div className="lg:col-span-5">
            <Card className="p-6 shadow-elevated border-warm-border bg-white space-y-5 relative">
              <div className="flex items-center justify-between">
                <Badge tone="red">Tonight · 78% Mess Skip Alert</Badge>
                <span className="text-xs font-bold text-charcoal-600">Nilgiri Hostel</span>
              </div>

              <div className="p-4 rounded-2xl bg-warm-surface border border-warm-border">
                <p className="text-xs font-semibold uppercase tracking-wider text-charcoal-600">
                  Mess Dinner Menu Detected
                </p>
                <p className="text-base font-bold text-charcoal mt-1">
                  Lauki Chana Dal · Cabbage Matar · Plain Rice
                </p>
                <p className="text-xs text-red-700 font-semibold mt-1">
                  ~{topBatch.predictedSkipCount} of 100 Nilgiri students predicted to skip tonight
                </p>
              </div>

              <div className="p-4 rounded-2xl bg-savings-light/50 border border-savings-border space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-bold uppercase text-savings">
                      Auto-Opened Pooled Batch
                    </p>
                    <p className="text-base font-extrabold text-charcoal">
                      Deccan Handi &amp; Biryani
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-xs line-through text-charcoal-400 block">
                      {formatINR(topBatch.baseSoloFee)}
                    </span>
                    <span className="text-xl font-extrabold text-savings">
                      {formatINR(topBatch.currentFeePerOrder)}
                    </span>
                  </div>
                </div>

                <div className="w-full h-2.5 bg-white rounded-full overflow-hidden border border-savings-border">
                  <div
                    className="h-full bg-gradient-to-r from-brand-orange to-savings rounded-full"
                    style={{ width: `${Math.min(100, (topBatch.currentOrderCount / 20) * 100)}%` }}
                  />
                </div>
                <div className="flex items-center justify-between text-xs font-semibold text-charcoal-700">
                  <span className="inline-flex items-center gap-1">
                    <Users className="w-3.5 h-3.5 text-brand-orange" />
                    {topBatch.currentOrderCount} students joined
                  </span>
                  <span>Cutoff {topBatch.cutoffTimeLabel}</span>
                </div>
              </div>

              <div className="flex gap-2.5">
                <Button
                  className="flex-1"
                  onClick={() => launchWorkspace('student', '/restaurants')}
                >
                  Join Batch Now
                </Button>
                <Button
                  variant="outline"
                  onClick={() => launchWorkspace('student', '/assistant')}
                >
                  <Bot className="w-4 h-4 text-brand-orange" />
                  Ask AI
                </Button>
              </div>
            </Card>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-14">
        <div className="text-center max-w-2xl mx-auto mb-10">
          <Badge tone="orange">How Mess Rescue Works</Badge>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-charcoal mt-3 tracking-tight">
            From Mess Menu PDF to Consolidated Rider Dispatch
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {[
            {
              step: '01',
              icon: <CalendarCheck className="w-5 h-5 text-brand-orange" />,
              title: 'Vision AI Reads Weekly Menus',
              desc: 'Hostel reps snap or upload the weekly mess PDF. Multimodal AI extracts every meal slot and flags unpopular dish combinations.',
            },
            {
              step: '02',
              icon: <TrendingDown className="w-5 h-5 text-savings" />,
              title: 'ML Predicts Skips & Opens Batches',
              desc: 'Before the 7:30 PM order rush, Mess Rescue opens pooled restaurant batches for each hostel drop point with dynamic fee drops.',
            },
            {
              step: '03',
              icon: <ShieldCheck className="w-5 h-5 text-charcoal" />,
              title: 'One Rider Delivers 20+ Meals',
              desc: 'Restaurants prep bulk batches smoothly, Swiggy saves rider-hours per trip, and students pay as little as ₹5 for delivery.',
            },
          ].map((item) => (
            <Card key={item.step} className="p-6 space-y-3">
              <div className="flex items-center justify-between">
                <div className="w-10 h-10 rounded-xl bg-warm-surface flex items-center justify-center">
                  {item.icon}
                </div>
                <span className="text-xs font-extrabold text-charcoal-400">STEP {item.step}</span>
              </div>
              <h3 className="text-lg font-bold text-charcoal">{item.title}</h3>
              <p className="text-sm text-charcoal-600 leading-relaxed">{item.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Role Launchpad */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-16">
        <div className="bg-charcoal rounded-3xl p-6 sm:p-10 text-white">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-brand-orange">
                4 Integrated Role Workspaces
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold mt-1">
                Jump straight into any stakeholder view
              </h2>
            </div>
            <p className="text-xs sm:text-sm text-stone-300 max-w-md">
              All 16 prototype screens share live in-memory state — join a student batch and watch it
              appear in the Restaurant &amp; Swiggy Ops queues.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                role: 'student' as const,
                route: '/student',
                title: 'Student App',
                desc: "Today's mess skip risk, live pools, AI food assistant & order tracking.",
                icon: <Sparkles className="w-5 h-5 text-brand-orange" />,
              },
              {
                role: 'hostel_rep' as const,
                route: '/hostel-rep',
                title: 'Hostel Representative',
                desc: 'Verify AI-extracted menus, add exam events & approve backup pools.',
                icon: <LayoutDashboard className="w-5 h-5 text-amber-400" />,
              },
              {
                role: 'restaurant_partner' as const,
                route: '/restaurant-dashboard',
                title: 'Restaurant Partner',
                desc: 'Bulk kitchen prep queue, batch capacity & status milestones.',
                icon: <ChefHat className="w-5 h-5 text-emerald-400" />,
              },
              {
                role: 'ops_admin' as const,
                route: '/ops-dashboard',
                title: 'Swiggy Operations',
                desc: 'Rider consolidation ratios, campus corridor map & ML accuracy.',
                icon: <Activity className="w-5 h-5 text-sky-400" />,
              },
            ].map((card) => (
              <button
                key={card.role}
                onClick={() => launchWorkspace(card.role, card.route)}
                className="text-left p-5 rounded-2xl bg-charcoal-800 hover:bg-charcoal-700 border border-stone-700/80 transition-all group cursor-pointer flex flex-col justify-between gap-4"
              >
                <div className="space-y-2.5">
                  <div className="w-10 h-10 rounded-xl bg-charcoal flex items-center justify-center">
                    {card.icon}
                  </div>
                  <h3 className="font-bold text-base text-white">{card.title}</h3>
                  <p className="text-xs text-stone-300 leading-relaxed">{card.desc}</p>
                </div>
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-brand-orange group-hover:translate-x-1 transition-transform">
                  Open Workspace <ArrowRight className="w-3.5 h-3.5" />
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};
