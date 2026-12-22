import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError } from '../services/client';
import { sourcesApi } from '../services/sourcesService';
import { useWorkspaceStore } from '../store/useWorkspaceStore';

export function useSourcesList() {
  return useQuery({
    queryKey: ['sources'],
    queryFn: async () => (await sourcesApi.list()).data,
    staleTime: 30_000,
  });
}

export function useSemanticSearch(query: string, enabled: boolean) {
  const trimmed = query.trim();
  return useQuery({
    queryKey: ['sources', 'search', trimmed],
    enabled: enabled && trimmed.length >= 2,
    queryFn: async () => (await sourcesApi.semanticSearch(trimmed)).data,
    staleTime: 60_000,
  });
}

export function useIngestSource() {
  const queryClient = useQueryClient();
  const setActiveSourceId = useWorkspaceStore((s) => s.setActiveSourceId);
  const setIngestMode = useWorkspaceStore((s) => s.setIngestMode);
  const setYoutubeFallbackHint = useWorkspaceStore((s) => s.setYoutubeFallbackHint);
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const handleSuccess = (sourceId: string, message: string) => {
    setYoutubeFallbackHint(null);
    setActiveSourceId(sourceId);
    queryClient.invalidateQueries({ queryKey: ['sources'] });
    pushToast('success', message);
  };

  const handleFailure = (err: unknown) => {
    if (err instanceof ApiError) {
      if (err.code === 'YOUTUBE_TRANSCRIPT_UNAVAILABLE' || err.code === 'PDF_NO_EXTRACTABLE_TEXT') {
        setYoutubeFallbackHint(err.message);
        setIngestMode('text');
      }
      pushToast('error', err.message);
      return;
    }
    pushToast('error', 'Failed to ingest lecture material.');
  };

  const ingestYoutube = useMutation({
    mutationFn: ({ url, title, subject }: { url: string; title?: string; subject?: string }) =>
      sourcesApi.ingestYoutube(url, title, subject),
    onSuccess: (res) =>
      handleSuccess(
        res.data.id,
        res.data.deduplicated ? 'Loaded existing lecture (0 quota used).' : 'Lecture ingested & indexed!',
      ),
    onError: handleFailure,
  });

  const ingestText = useMutation({
    mutationFn: ({ text, title, subject }: { text: string; title?: string; subject?: string }) =>
      sourcesApi.ingestText(text, title, subject),
    onSuccess: (res) => handleSuccess(res.data.id, 'Notes indexed and ready!'),
    onError: handleFailure,
  });

  const ingestPdf = useMutation({
    mutationFn: ({ file, title, subject }: { file: File; title?: string; subject?: string }) =>
      sourcesApi.ingestPdf(file, title, subject),
    onSuccess: (res) => handleSuccess(res.data.id, 'PDF extracted and indexed!'),
    onError: handleFailure,
  });

  const deleteSource = useMutation({
    mutationFn: (sourceId: string) => sourcesApi.remove(sourceId),
    onSuccess: (_, sourceId) => {
      const current = useWorkspaceStore.getState().activeSourceId;
      if (current === sourceId) setActiveSourceId(null);
      queryClient.invalidateQueries({ queryKey: ['sources'] });
      queryClient.invalidateQueries({ queryKey: ['flashcards'] });
      pushToast('info', 'Lecture removed from library.');
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Delete failed.'),
  });

  return { ingestYoutube, ingestText, ingestPdf, deleteSource };
}
