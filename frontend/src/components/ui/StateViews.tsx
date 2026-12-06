import React from 'react';
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';
import type { UiStateMode } from '../../app/AppContext';
import { Button, Card } from './Primitives';

export const LoadingSkeleton: React.FC<{ cards?: number }> = ({ cards = 3 }) => (
  <div className="space-y-4 animate-pulse" aria-label="Loading content">
    <div className="h-8 w-56 rounded-xl bg-warm-surface" />
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {Array.from({ length: cards }).map((_, idx) => (
        <Card key={idx} className="p-5 space-y-3">
          <div className="flex justify-between">
            <div className="h-4 w-24 rounded-lg bg-warm-surface" />
            <div className="h-5 w-20 rounded-full bg-warm-surface" />
          </div>
          <div className="h-6 w-3/4 rounded-lg bg-warm-surface" />
          <div className="h-16 w-full rounded-xl bg-warm-surface" />
          <div className="h-9 w-full rounded-xl bg-warm-surface" />
        </Card>
      ))}
    </div>
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
}> = ({ title, description, actionLabel, onAction, icon }) => (
  <Card className="p-10 text-center max-w-lg mx-auto my-6">
    <div className="w-12 h-12 rounded-2xl bg-warm-surface text-charcoal-600 flex items-center justify-center mx-auto mb-4">
      {icon ?? <Inbox className="w-6 h-6" />}
    </div>
    <h3 className="text-lg font-bold text-charcoal">{title}</h3>
    <p className="text-sm text-charcoal-600 mt-1.5 leading-relaxed">{description}</p>
    {actionLabel && onAction && (
      <div className="mt-5">
        <Button onClick={onAction} variant="primary">
          {actionLabel}
        </Button>
      </div>
    )}
  </Card>
);

export const ErrorState: React.FC<{
  title?: string;
  message?: string;
  onRetry?: () => void;
}> = ({
  title = 'Unable to sync live campus data',
  message = 'A temporary network or API issue interrupted this view. Retry to reload the latest batch and menu state.',
  onRetry,
}) => (
  <Card className="p-8 border-red-200 bg-red-50/60 max-w-lg mx-auto my-6 text-center">
    <div className="w-12 h-12 rounded-2xl bg-red-100 text-red-700 flex items-center justify-center mx-auto mb-4">
      <AlertTriangle className="w-6 h-6" />
    </div>
    <h3 className="text-lg font-bold text-charcoal">{title}</h3>
    <p className="text-sm text-charcoal-700 mt-1.5 leading-relaxed">{message}</p>
    {onRetry && (
      <div className="mt-5">
        <Button onClick={onRetry} variant="secondary">
          <RefreshCw className="w-4 h-4" />
          Retry Request
        </Button>
      </div>
    )}
  </Card>
);

export const AsyncBoundary: React.FC<{
  mode: UiStateMode;
  onResetMode: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  children: React.ReactNode;
}> = ({
  mode,
  onResetMode,
  emptyTitle = 'No active items in this view',
  emptyDescription = 'Try adjusting your filters or switching back to populated demo data.',
  children,
}) => {
  if (mode === 'loading') return <LoadingSkeleton />;
  if (mode === 'error') return <ErrorState onRetry={onResetMode} />;
  if (mode === 'empty') {
    return (
      <EmptyState
        title={emptyTitle}
        description={emptyDescription}
        actionLabel="Restore Demo Data"
        onAction={onResetMode}
      />
    );
  }
  return <>{children}</>;
};
