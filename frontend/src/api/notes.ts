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
  get: (sourceId: string, examMode?: ExamMode) =>
    apiRequest<StudyNoteResponse>(
      examMode ? `/notes/${sourceId}?exam_mode=${encodeURIComponent(examMode)}` : `/notes/${sourceId}`,
    ),
  downloadMarkdown: async (sourceId: string, examMode?: ExamMode) => {
    const { guestId, accessToken } = useAuthStore.getState();
    const headers: Record<string, string> = {};
    if (guestId) headers['X-User-Key'] = guestId;
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    const qs = examMode ? `?exam_mode=${encodeURIComponent(examMode)}` : '';
    const res = await fetch(`${env.apiBaseUrl}/notes/${sourceId}/export${qs}`, { headers, credentials: 'include' });
    if (!res.ok) throw new Error('Could not export Markdown notes.');
    return res.text();
  },
};
