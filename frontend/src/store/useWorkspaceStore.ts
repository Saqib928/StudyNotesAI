import { create } from 'zustand';
import type { ExamMode } from '../models';

export type WorkspaceTab = 'notes' | 'chat' | 'flashcards';
export type IngestMode = 'youtube' | 'pdf' | 'text';
export type ToastKind = 'info' | 'success' | 'warning' | 'error';

export interface ToastMessage {
  id: string;
  kind: ToastKind;
  message: string;
}

interface WorkspaceState {
  activeSourceId: string | null;
  activeTab: WorkspaceTab;
  ingestMode: IngestMode;
  examMode: ExamMode;
  allowGeneralAi: boolean;
  youtubeFallbackHint: string | null;
  authModalOpen: boolean;
  mobileSidebarOpen: boolean;
  toasts: ToastMessage[];
  setActiveSourceId: (id: string | null) => void;
  setActiveTab: (tab: WorkspaceTab) => void;
  setIngestMode: (mode: IngestMode) => void;
  setExamMode: (mode: ExamMode) => void;
  setAllowGeneralAi: (allowed: boolean) => void;
  setYoutubeFallbackHint: (msg: string | null) => void;
  setAuthModalOpen: (open: boolean) => void;
  setMobileSidebarOpen: (open: boolean) => void;
  pushToast: (kind: ToastKind, message: string) => void;
  dismissToast: (id: string) => void;
}

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
  activeSourceId: null,
  activeTab: 'notes',
  ingestMode: 'youtube',
  examMode: 'quick_revision',
  allowGeneralAi: false,
  youtubeFallbackHint: null,
  authModalOpen: false,
  mobileSidebarOpen: false,
  toasts: [],

  setActiveSourceId: (id) => set({ activeSourceId: id }),
  setActiveTab: (tab) => set({ activeTab: tab }),
  setIngestMode: (mode) => set({ ingestMode: mode }),
  setExamMode: (mode) => set({ examMode: mode }),
  setAllowGeneralAi: (allowed) => set({ allowGeneralAi: allowed }),
  setYoutubeFallbackHint: (msg) => set({ youtubeFallbackHint: msg }),
  setAuthModalOpen: (open) => set({ authModalOpen: open }),
  setMobileSidebarOpen: (open) => set({ mobileSidebarOpen: open }),

  pushToast: (kind, message) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    set((state) => ({ toasts: [...state.toasts.slice(-3), { id, kind, message }] }));
    setTimeout(() => {
      set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) }));
    }, 4500);
  },

  dismissToast: (id) => set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),
}));
