import { useEffect, useState } from 'react';
import { useQuotaStore } from '../../store/useQuotaStore';

function formatCountdown(resetIso: string): string {
  if (!resetIso) return 'Resets 00:00 UTC';
  const diffMs = new Date(resetIso).getTime() - Date.now();
  if (Number.isNaN(diffMs) || diffMs <= 0) return 'Resets 00:00 UTC';
  const totalMins = Math.floor(diffMs / 60_000);
  const hours = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  return `${hours}h ${mins}m left`;
}

export function QuotaProgressBar() {
  const quota = useQuotaStore((s) => s.quota);
  const [countdown, setCountdown] = useState(() => formatCountdown(quota.reset_at_utc));

  useEffect(() => {
    setCountdown(formatCountdown(quota.reset_at_utc));
    const timer = setInterval(() => setCountdown(formatCountdown(quota.reset_at_utc)), 30_000);
    return () => clearInterval(timer);
  }, [quota.reset_at_utc]);

  const pct = Math.max(0, Math.min(100, quota.percentage_remaining));
  const barColor =
    pct > 40 ? 'bg-quota-healthy' : pct >= 15 ? 'bg-quota-warning' : 'bg-quota-critical';

  return (
    <div
      className="flex items-center gap-2.5 px-2.5 py-1 rounded-DEFAULT bg-light-surface-container/70 dark:bg-dark-surface-container/70 border border-light-outline-variant/80 dark:border-dark-outline-variant"
      title={`Daily AI allowance • ${countdown}`}
    >
      <div
        className="w-14 h-1.5 rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high overflow-hidden"
        role="progressbar"
        aria-valuenow={quota.remaining}
        aria-valuemin={0}
        aria-valuemax={quota.limit}
        aria-label="Daily AI request quota"
      >
        <div
          className={`h-full rounded-full transition-[width,background-color] duration-300 ${barColor}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant tabular-nums whitespace-nowrap">
        <strong className="font-medium text-light-on-surface dark:text-dark-on-surface">{quota.remaining}</strong>
        /{quota.limit}
      </span>
      <span className="hidden xl:inline font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant whitespace-nowrap border-l border-light-outline-variant dark:border-dark-outline-variant pl-2">
        {countdown}
      </span>
    </div>
  );
}
