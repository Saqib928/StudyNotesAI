import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="animate-fade-in w-full max-w-md mx-auto my-12 px-6 py-10 flex flex-col items-center text-center gap-3">
      <div className="w-11 h-11 rounded-md bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-primary dark:text-dark-on-surface flex items-center justify-center mb-1">
        {icon}
      </div>
      <h2 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
        {title}
      </h2>
      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant leading-relaxed">
        {description}
      </p>
      {action && <div className="pt-3">{action}</div>}
    </div>
  );
}
