import type { ButtonHTMLAttributes, ReactNode } from 'react';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<Variant, string> = {
  primary:
    'bg-light-on-surface text-light-surface-container-low dark:bg-dark-on-surface dark:text-dark-surface hover:opacity-90 shadow-subtle disabled:opacity-40 disabled:pointer-events-none',
  secondary:
    'bg-light-surface-container-low dark:bg-dark-surface-container-low text-light-on-surface dark:text-dark-on-surface border border-light-outline-variant dark:border-dark-outline-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container shadow-subtle disabled:opacity-40 disabled:pointer-events-none',
  ghost:
    'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container hover:text-light-on-surface dark:hover:text-dark-on-surface disabled:opacity-40',
  danger:
    'bg-error-container text-on-error-container border border-error/25 hover:bg-error hover:text-on-error disabled:opacity-40',
};

export function Button({ variant = 'primary', className = '', children, ...rest }: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 px-3.5 py-2 rounded-DEFAULT font-label text-label-lg whitespace-nowrap transition-[opacity,background-color,color,border-color,transform] duration-state-change ease-state-change active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 ${VARIANT_CLASSES[variant]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}
