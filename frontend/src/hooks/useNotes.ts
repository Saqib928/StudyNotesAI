import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError } from '../api/client';
import { notesApi } from '../api/notes';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { ExamMode } from '../types';

export function useStudyNotes(sourceId: string | null) {
  return useQuery({
    queryKey: ['notes', sourceId],
    enabled: Boolean(sourceId),
    queryFn: async () => (await notesApi.get(sourceId!)).data,
    retry: false,
  });
}

export function useNotesActions(sourceId: string | null) {
  const queryClient = useQueryClient();
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const generateNotes = useMutation({
    mutationFn: (examMode: ExamMode) => notesApi.generate(sourceId!, examMode),
    onSuccess: (res) => {
      queryClient.setQueryData(['notes', sourceId], res.data);
      pushToast('success', res.meta.cached ? 'Notes loaded from cache.' : 'Handwritten notes generated!');
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Note generation failed.'),
  });

  const exportMarkdown = async () => {
    if (!sourceId) return;
    try {
      const md = await notesApi.downloadMarkdown(sourceId);
      const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `studynote-${sourceId.slice(0, 8)}.md`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      pushToast('error', 'Generate notes first before exporting Markdown.');
    }
  };

  return { generateNotes, exportMarkdown };
}
