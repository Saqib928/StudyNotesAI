import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-10 shadow-md flex flex-col items-center text-center gap-3 max-w-lg mx-auto my-8">
      <div className="w-12 h-12 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center">
        {icon}
      </div>
      <h2 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">{title}</h2>
      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{description}</p>
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}
