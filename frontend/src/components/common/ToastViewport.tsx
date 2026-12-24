import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { useWorkspaceStore, type ToastKind } from '../../store/useWorkspaceStore';

const STYLE_MAP: Record<ToastKind, string> = {
  info: 'bg-light-surface-container-low dark:bg-dark-surface-container border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface',
  success: 'bg-success-container text-on-success-container border-success/25',
  warning: 'bg-warning-container text-on-warning-container border-warning/25',
  error: 'bg-error-container text-on-error-container border-error/25',
};

function ToastIcon({ kind }: { kind: ToastKind }) {
  if (kind === 'success') return <CheckCircle2 className="w-4 h-4 shrink-0" />;
  if (kind === 'warning') return <AlertTriangle className="w-4 h-4 shrink-0" />;
  if (kind === 'error') return <XCircle className="w-4 h-4 shrink-0" />;
  return <Info className="w-4 h-4 shrink-0 text-primary" />;
}

export function ToastViewport() {
  const toasts = useWorkspaceStore((s) => s.toasts);
  const dismiss = useWorkspaceStore((s) => s.dismissToast);

  if (!toasts.length) return null;

  return (
    <div className="no-print fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          role="status"
          className={`animate-fade-in pointer-events-auto flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-md border shadow-elevated ${STYLE_MAP[toast.kind]}`}
        >
          <div className="flex items-center gap-2.5 font-body text-body-sm">
            <ToastIcon kind={toast.kind} />
            <span>{toast.message}</span>
          </div>
          <button
            type="button"
            aria-label="Dismiss notification"
            onClick={() => dismiss(toast.id)}
            className="opacity-60 hover:opacity-100 transition-opacity p-0.5 rounded-sm"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}
