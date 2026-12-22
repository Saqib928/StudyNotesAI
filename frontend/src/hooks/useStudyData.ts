import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError } from '../services/client';
import { backupApi, chatApi, flashcardsApi } from '../services/studyService';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { ReviewRating, WorkspaceBackupBundle } from '../models';

export function useDoubtChat(sourceId: string | null) {
  const queryClient = useQueryClient();
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const historyQuery = useQuery({
    queryKey: ['chat', sourceId],
    enabled: Boolean(sourceId),
    queryFn: async () => (await chatApi.history(sourceId!)).data,
  });

  const askMutation = useMutation({
    mutationFn: ({ question, allowGeneralAi }: { question: string; allowGeneralAi: boolean }) =>
      chatApi.ask(sourceId!, question, allowGeneralAi),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['chat', sourceId] });
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Could not answer question.'),
  });

  return { historyQuery, askMutation };
}

export function useFlashcards(sourceId?: string | null) {
  const queryClient = useQueryClient();
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const dueQuery = useQuery({
    queryKey: ['flashcards', 'due', sourceId || 'all'],
    queryFn: async () => (await flashcardsApi.listDue(sourceId || undefined)).data,
  });

  const sourceDeckQuery = useQuery({
    queryKey: ['flashcards', 'source', sourceId],
    enabled: Boolean(sourceId),
    queryFn: async () => (await flashcardsApi.listBySource(sourceId!)).data,
  });

  const generateMutation = useMutation({
    mutationFn: (targetSourceId: string) => flashcardsApi.generate(targetSourceId),
    onSuccess: (_, targetSourceId) => {
      queryClient.invalidateQueries({ queryKey: ['flashcards', 'source', targetSourceId] });
      queryClient.invalidateQueries({ queryKey: ['flashcards', 'due'] });
      pushToast('success', 'Flashcard deck ready!');
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Flashcard generation failed.'),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ cardId, rating }: { cardId: string; rating: ReviewRating }) =>
      flashcardsApi.review(cardId, rating),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['flashcards'] });
      queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Could not save review.'),
  });

  return { dueQuery, sourceDeckQuery, generateMutation, reviewMutation };
}

export function useWorkspaceBackup() {
  const queryClient = useQueryClient();
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const exportBackup = async () => {
    try {
      const res = await backupApi.exportWorkspace();
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `studynote-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      pushToast('success', 'Workspace backup downloaded!');
    } catch (err) {
      pushToast('error', err instanceof ApiError ? err.message : 'Export failed.');
    }
  };

  const importMutation = useMutation({
    mutationFn: (bundle: WorkspaceBackupBundle) => backupApi.importWorkspace(bundle),
    onSuccess: (res) => {
      queryClient.invalidateQueries();
      pushToast('success', `Restored ${res.data.imported_sources} lecture(s) from backup.`);
    },
    onError: (err) => pushToast('error', err instanceof ApiError ? err.message : 'Invalid backup JSON file.'),
  });

  return { exportBackup, importMutation };
}
