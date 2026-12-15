import { useState } from 'react';
import { FlashcardDeck } from '../components/flashcards/FlashcardDeck';
import { Navbar } from '../components/layout/Navbar';
import { Sidebar } from '../components/layout/Sidebar';
import { useSourcesList } from '../hooks/useSources';
import { useFlashcards } from '../hooks/useStudyData';

export function ReviewPage() {
  const [selectedSourceId, setSelectedSourceId] = useState<string>('');
  const { data: sources = [] } = useSourcesList();
  const { dueQuery } = useFlashcards(selectedSourceId || null);
  const dueCount = dueQuery.data?.length ?? 0;

  return (
    <div className="min-h-screen flex gap-4 p-4 bg-light-surface dark:bg-dark-surface relative overflow-x-clip">
      <div className="pointer-events-none fixed -top-24 right-12 w-96 h-96 rounded-full bg-primary-container/50 dark:bg-primary/15 blur-3xl" aria-hidden="true" />
      <div className="pointer-events-none fixed bottom-0 left-1/3 w-96 h-96 rounded-full bg-accent-container/40 dark:bg-accent/15 blur-3xl" aria-hidden="true" />

      <Sidebar showUploader={false} />

      <div className="flex-1 min-w-0 flex flex-col gap-5 relative z-10">
        <Navbar sectionLabel="Review" titleLabel="Spaced Repetition Queue" />

        <main className="flex-1 px-2 flex flex-col gap-6 max-w-4xl w-full mx-auto">
          <div className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl shadow-sm px-5 py-3.5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="inline-block w-2.5 h-2.5 rounded-full bg-primary" />
              <span className="font-label text-label-lg tabular-nums">Due Today: {dueCount} cards</span>
            </div>

            <label className="flex items-center gap-2">
              <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Lecture:
              </span>
              <select
                value={selectedSourceId}
                onChange={(e) => setSelectedSourceId(e.target.value)}
                className="px-3.5 py-1.5 rounded-full bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm focus:border-primary focus:outline-none"
              >
                <option value="">All Lectures</option>
                {sources.map((src) => (
                  <option key={src.id} value={src.id}>
                    {src.title}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <FlashcardDeck sourceId={selectedSourceId || null} onlyDue />
        </main>
      </div>
    </div>
  );
}
