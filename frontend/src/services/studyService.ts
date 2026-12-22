import { apiRequest } from './client';
import type { ChatMessage, Flashcard, ReviewRating, WorkspaceBackupBundle } from '../models';

export const chatApi = {
  ask: (sourceId: string, question: string, allowGeneralAi: boolean) =>
    apiRequest<ChatMessage>('/chat/ask', {
      method: 'POST',
      body: { source_id: sourceId, question, allow_general_ai: allowGeneralAi },
      notifyOnCacheHit: true,
    }),
  history: (sourceId: string) => apiRequest<ChatMessage[]>(`/chat/${sourceId}/history`),
};

export const flashcardsApi = {
  generate: (sourceId: string, count = 8) =>
    apiRequest<Flashcard[]>('/flashcards/generate', {
      method: 'POST',
      body: { source_id: sourceId, count },
      notifyOnCacheHit: true,
    }),
  listBySource: (sourceId: string) => apiRequest<Flashcard[]>(`/flashcards/${sourceId}`),
  listDue: (sourceId?: string) => apiRequest<Flashcard[]>(sourceId ? `/flashcards/due?source_id=${sourceId}` : '/flashcards/due'),
  review: (cardId: string, rating: ReviewRating) =>
    apiRequest<Flashcard>(`/flashcards/${cardId}/review`, { method: 'POST', body: { rating } }),
};

export const backupApi = {
  exportWorkspace: () => apiRequest<WorkspaceBackupBundle>('/backup/export'),
  importWorkspace: (bundle: WorkspaceBackupBundle) =>
    apiRequest<{ imported_sources: number }>('/backup/import', { method: 'POST', body: bundle }),
};
