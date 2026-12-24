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
    <div className="min-h-screen flex bg-light-surface dark:bg-dark-surface">
      <Sidebar showUploader={false} />

      <div className="flex-1 min-w-0 flex flex-col">
        <Navbar sectionLabel="Review" titleLabel="Spaced Repetition" />

        <main className="flex-1 px-4 sm:px-8 lg:px-10 py-8 flex flex-col gap-7 max-w-3xl w-full mx-auto">
          <div className="flex flex-wrap items-end justify-between gap-4 border-b border-light-outline-variant dark:border-dark-outline-variant pb-5">
            <div className="flex flex-col gap-1">
              <h1 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
                Review Due
              </h1>
              <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant tabular-nums">
                {dueCount === 0
                  ? 'No cards waiting right now.'
                  : `${dueCount} card${dueCount === 1 ? '' : 's'} scheduled for active recall today.`}
              </p>
            </div>

            <label className="flex items-center gap-2">
              <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Filter:
              </span>
              <select
                value={selectedSourceId}
                onChange={(e) => setSelectedSourceId(e.target.value)}
                className="px-3 py-1.5 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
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
