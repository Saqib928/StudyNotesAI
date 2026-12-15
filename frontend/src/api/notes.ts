import { apiRequest } from './client';
import { env } from '../config/env';
import { useAuthStore } from '../store/useAuthStore';
import type { ExamMode, StudyNoteResponse } from '../types';

export const notesApi = {
  generate: (sourceId: string, examMode: ExamMode) =>
    apiRequest<StudyNoteResponse>('/notes/generate', {
      method: 'POST',
      body: { source_id: sourceId, exam_mode: examMode },
      notifyOnCacheHit: true,
    }),
  get: (sourceId: string) => apiRequest<StudyNoteResponse>(`/notes/${sourceId}`),
  downloadMarkdown: async (sourceId: string) => {
    const { guestId, accessToken } = useAuthStore.getState();
    const headers: Record<string, string> = {};
    if (guestId) headers['X-User-Key'] = guestId;
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    const res = await fetch(`${env.apiBaseUrl}/notes/${sourceId}/export`, { headers, credentials: 'include' });
    if (!res.ok) throw new Error('Could not export Markdown notes.');
    return res.text();
  },
};
