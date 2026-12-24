import { env } from '../config/env';
import type { ExamMode, StudyNoteResponse } from '../models';
import { apiRequest, buildAuthHeaders } from './client';

export const notesApi = {
  generate: (sourceId: string, examMode: ExamMode, forceRegenerate = false) =>
    apiRequest<StudyNoteResponse>('/notes/generate', {
      method: 'POST',
      body: { source_id: sourceId, exam_mode: examMode, force_regenerate: forceRegenerate },
      notifyOnCacheHit: true,
    }),
  get: (sourceId: string, examMode?: ExamMode) =>
    apiRequest<StudyNoteResponse>(
      examMode ? `/notes/${sourceId}?exam_mode=${encodeURIComponent(examMode)}` : `/notes/${sourceId}`,
    ),
  downloadMarkdown: async (sourceId: string, examMode?: ExamMode) => {
    const qs = examMode ? `?exam_mode=${encodeURIComponent(examMode)}` : '';
    const res = await fetch(`${env.apiBaseUrl}/notes/${sourceId}/export${qs}`, {
      headers: buildAuthHeaders(undefined, true),
      credentials: 'include',
    });
    if (!res.ok) throw new Error('Could not export Markdown notes.');
    return res.text();
  },
};
