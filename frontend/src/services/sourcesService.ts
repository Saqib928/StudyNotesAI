import { apiRequest } from './client';
import type { SemanticSearchHit, SourceDetail, SourceSummary } from '../models';

export const sourcesApi = {
  list: () => apiRequest<SourceSummary[]>('/sources'),
  semanticSearch: (query: string, sourceId?: string) => {
    const params = new URLSearchParams({ q: query });
    if (sourceId) params.set('source_id', sourceId);
    return apiRequest<SemanticSearchHit[]>(`/sources/search?${params.toString()}`);
  },
  ingestYoutube: (youtubeUrl: string, title?: string, subject?: string) =>
    apiRequest<SourceDetail>('/sources/ingest', {
      method: 'POST',
      body: { source_type: 'youtube', youtube_url: youtubeUrl, title, subject: subject || 'General Study' },
      notifyOnCacheHit: true,
    }),
  ingestText: (rawText: string, title?: string, subject?: string) =>
    apiRequest<SourceDetail>('/sources/ingest', {
      method: 'POST',
      body: { source_type: 'text', raw_text: rawText, title, subject: subject || 'General Study' },
      notifyOnCacheHit: true,
    }),
  ingestPdf: (file: File, title?: string, subject?: string) => {
    const form = new FormData();
    form.append('file', file);
    if (title) form.append('title', title);
    form.append('subject', subject || 'General Study');
    return apiRequest<SourceDetail>('/sources/ingest-pdf', {
      method: 'POST',
      body: form,
      isFormData: true,
      notifyOnCacheHit: true,
    });
  },
  remove: (sourceId: string) => apiRequest<{ deleted_id: string }>(`/sources/${sourceId}`, { method: 'DELETE' }),
};
