import React from 'react';
import { cn } from '../../lib/formatters';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'savings';
  size?: 'sm' | 'md' | 'lg';
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  className,
  children,
  ...props
}) => {
  const base =
    'inline-flex items-center justify-center gap-2 font-semibold rounded-xl transition-all duration-150 active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none cursor-pointer';
  const variants = {
    primary: 'bg-brand-orange text-white hover:bg-brand-orange-hover shadow-sm',
    secondary: 'bg-charcoal text-white hover:bg-charcoal-800 shadow-sm',
    outline: 'bg-white border border-warm-border text-charcoal hover:bg-warm-surface',
    ghost: 'bg-transparent text-charcoal-700 hover:bg-warm-surface',
    savings: 'bg-savings text-white hover:bg-emerald-800 shadow-sm',
  };
  const sizes = {
    sm: 'text-xs px-3 py-1.5',
    md: 'text-sm px-4 py-2.5',
    lg: 'text-base px-6 py-3',
  };
  return (
    <button className={cn(base, variants[variant], sizes[size], className)} {...props}>
      {children}
    </button>
  );
};

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
  hoverable?: boolean;
  onClick?: () => void;
}> = ({ children, className, hoverable, onClick }) => (
  <div
    onClick={onClick}
    className={cn(
      'bg-warm-card rounded-2xl border border-warm-border shadow-card',
      hoverable && 'transition-all duration-200 hover:shadow-elevated hover:-translate-y-0.5 cursor-pointer',
      className
    )}
  >
    {children}
  </div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: 'orange' | 'green' | 'charcoal' | 'amber' | 'red' | 'neutral';
  className?: string;
}> = ({ children, tone = 'neutral', className }) => {
  const tones = {
    orange: 'bg-brand-orange-soft text-brand-orange border-brand-orange-border',
    green: 'bg-savings-light text-savings border-savings-border',
    charcoal: 'bg-charcoal text-white border-charcoal',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    red: 'bg-red-50 text-red-700 border-red-200',
    neutral: 'bg-warm-surface text-charcoal-700 border-warm-border',
  };
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border',
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: 'orange' | 'green' | 'charcoal';
}> = ({ label, value, sublabel, icon, accent = 'orange' }) => {
  const iconWrap = {
    orange: 'bg-brand-orange-soft text-brand-orange',
    green: 'bg-savings-light text-savings',
    charcoal: 'bg-warm-surface text-charcoal',
  };
  return (
    <Card className="p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-charcoal-600">{label}</p>
          <p className="mt-1.5 text-2xl sm:text-3xl font-extrabold text-charcoal tracking-tight">{value}</p>
          {sublabel && <p className="mt-1 text-xs font-medium text-charcoal-600">{sublabel}</p>}
        </div>
        <div className={cn('p-2.5 rounded-xl shrink-0', iconWrap[accent])}>{icon}</div>
      </div>
    </Card>
  );
};

export const SectionHeader: React.FC<{
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ title, subtitle, action }) => (
  <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-5">
    <div>
      <h2 className="text-xl sm:text-2xl font-extrabold text-charcoal tracking-tight">{title}</h2>
      {subtitle && <p className="text-sm text-charcoal-600 mt-0.5">{subtitle}</p>}
    </div>
    {action && <div className="shrink-0">{action}</div>}
  </div>
);

export const VegIndicator: React.FC<{ isVeg: boolean }> = ({ isVeg }) => (
  <span
    title={isVeg ? 'Vegetarian' : 'Non-Vegetarian'}
    className={cn(
      'inline-flex items-center justify-center w-4 h-4 rounded-sm border-[1.5px] shrink-0',
      isVeg ? 'border-emerald-600' : 'border-red-600'
    )}
  >
    <span
      className={cn(
        'w-2 h-2 rounded-full',
        isVeg ? 'bg-emerald-600' : 'bg-red-600'
      )}
    />
  </span>
);
