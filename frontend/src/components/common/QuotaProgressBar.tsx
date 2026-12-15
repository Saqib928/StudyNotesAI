import { useEffect, useState } from 'react';
import { useQuotaStore } from '../../store/useQuotaStore';

function formatCountdown(resetIso: string): string {
  if (!resetIso) return 'Resets 00:00 UTC';
  const diffMs = new Date(resetIso).getTime() - Date.now();
  if (Number.isNaN(diffMs) || diffMs <= 0) return 'Resets 00:00 UTC';
  const totalMins = Math.floor(diffMs / 60_000);
  const hours = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  return `Resets in ${hours}h ${mins}m`;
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
    <div className="flex items-center gap-2.5">
      <span className="font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface tabular-nums whitespace-nowrap">
        {quota.remaining} / {quota.limit} left today
      </span>
      <div
        className="w-20 h-2 rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high overflow-hidden"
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
      <span className="hidden xl:inline font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant whitespace-nowrap">
        {countdown}
      </span>
    </div>
  );
}
