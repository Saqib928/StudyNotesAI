import { create } from 'zustand';
import { QUOTA_CHANNEL, STORAGE_KEYS } from '../config/constants';
import { env } from '../config/env';
import type { QuotaInfo } from '../models';

const defaultQuota: QuotaInfo = {
  used: 0,
  limit: env.defaultDailyLimit,
  remaining: env.defaultDailyLimit,
  reset_at_utc: '',
  percentage_remaining: 100,
};

interface QuotaState {
  quota: QuotaInfo;
  setQuota: (quota: QuotaInfo, broadcast?: boolean) => void;
}

let channel: BroadcastChannel | null = null;
try {
  if (typeof BroadcastChannel !== 'undefined') {
    channel = new BroadcastChannel(QUOTA_CHANNEL);
  }
} catch {
  channel = null;
}

export const useQuotaStore = create<QuotaState>((set) => {
  if (channel) {
    channel.onmessage = (event: MessageEvent<QuotaInfo>) => {
      if (event.data && typeof event.data.remaining === 'number') {
        set({ quota: event.data });
      }
    };
  }

  return {
    quota: defaultQuota,
    setQuota: (quota, broadcast = true) => {
      set({ quota });
      try {
        localStorage.setItem(STORAGE_KEYS.QUOTA_SNAPSHOT, JSON.stringify(quota));
      } catch {
        // Ignore storage restrictions.
      }
      if (broadcast && channel) {
        channel.postMessage(quota);
      }
    },
  };
});
