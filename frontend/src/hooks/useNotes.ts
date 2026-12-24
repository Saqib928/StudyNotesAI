import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError } from '../services/client';
import { notesApi } from '../services/notesService';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { ExamMode } from '../models';

export function useStudyNotes(sourceId: string | null, examMode: ExamMode) {
  return useQuery({
    queryKey: ['notes', sourceId, examMode],
    enabled: Boolean(sourceId),
    queryFn: async () => (await notesApi.get(sourceId!, examMode)).data,
    retry: false,
  });
}

export function useNotesActions(sourceId: string | null, examMode: ExamMode) {
  const queryClient = useQueryClient();
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const generateNotes = useMutation({
    mutationFn: ({ targetMode, forceRegenerate = false }: { targetMode: ExamMode; forceRegenerate?: boolean }) =>
      notesApi.generate(sourceId!, targetMode, forceRegenerate),
    onSuccess: (res, { targetMode, forceRegenerate }) => {
      queryClient.setQueryData(['notes', sourceId, targetMode], res.data);
      const message = forceRegenerate
        ? 'Notes rewritten in fresh student style!'
        : res.meta.cached
          ? 'Notes loaded from cache.'
          : 'Handwritten notes generated!';
      pushToast('success', message);
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Note generation failed.'),
  });

  const exportMarkdown = async () => {
    if (!sourceId) return;
    try {
      const md = await notesApi.downloadMarkdown(sourceId, examMode);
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
