import { useCallback, useEffect, useState } from 'react';
import { Eye, EyeOff, Layers, Loader2, Sparkles } from 'lucide-react';
import { useFlashcards } from '../../hooks/useStudyData';
import type { Flashcard, ReviewRating } from '../../models';
import { useQuotaStore } from '../../store/useQuotaStore';
import { Button } from '../common/Button';
import { EmptyState } from '../common/EmptyState';

interface FlashcardDeckProps {
  sourceId?: string | null;
  onlyDue?: boolean;
}

const RATINGS: { rating: ReviewRating; hint: string; keyNum: string; style: string }[] = [
  {
    rating: 'Again',
    hint: '< 1d',
    keyNum: '1',
    style: 'border-error/25 text-on-error-container bg-error-container/60 hover:bg-error-container',
  },
  {
    rating: 'Hard',
    hint: '1d',
    keyNum: '2',
    style: 'border-warning/25 text-on-warning-container bg-warning-container/60 hover:bg-warning-container',
  },
  {
    rating: 'Good',
    hint: '3d',
    keyNum: '3',
    style: 'border-primary/25 text-on-primary-container dark:text-dark-on-surface bg-primary-container/70 dark:bg-primary/20 hover:bg-primary-container dark:hover:bg-primary/30',
  },
  {
    rating: 'Easy',
    hint: '6d',
    keyNum: '4',
    style: 'border-success/25 text-on-success-container bg-success-container/60 hover:bg-success-container',
  },
];

export function FlashcardDeck({ sourceId, onlyDue = false }: FlashcardDeckProps) {
  const remaining = useQuotaStore((s) => s.quota.remaining);
  const { dueQuery, sourceDeckQuery, generateMutation, reviewMutation } = useFlashcards(sourceId);
  const [index, setIndex] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);

  const cards: Flashcard[] = onlyDue
    ? (dueQuery.data ?? [])
    : (sourceDeckQuery.data ?? []);

  const currentIdx = index % Math.max(1, cards.length);
  const current = cards[currentIdx];
  const progressPct = cards.length ? ((currentIdx + 1) / cards.length) * 100 : 0;

  useEffect(() => {
    setShowAnswer(false);
  }, [index, sourceId]);

  const handleRate = useCallback(
    (rating: ReviewRating) => {
      if (!current || reviewMutation.isPending) return;
      reviewMutation.mutate(
        { cardId: current.id, rating },
        {
          onSuccess: () => {
            setShowAnswer(false);
            setIndex((prev) => (prev + 1 < cards.length ? prev + 1 : 0));
          },
        },
      );
    },
    [current, reviewMutation, cards.length],
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!current) return;
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA')) return;
      if (e.key === ' ') {
        e.preventDefault();
        setShowAnswer((v) => !v);
      }
      if (e.key === '1') handleRate('Again');
      if (e.key === '2') handleRate('Hard');
      if (e.key === '3') handleRate('Good');
      if (e.key === '4') handleRate('Easy');
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [current, handleRate]);

  if (!cards.length) {
    return (
      <EmptyState
        icon={<Layers className="w-5 h-5" />}
        title={onlyDue ? 'You’re all caught up' : 'No flashcards yet'}
        description={
          onlyDue
            ? 'No cards are due for review right now. Open any lecture in Workspace to create a fresh deck.'
            : 'Turn this lecture into active-recall flashcards scheduled automatically with SM-2 spaced repetition.'
        }
        action={
          !onlyDue && sourceId ? (
            <Button
              onClick={() => generateMutation.mutate(sourceId)}
              disabled={generateMutation.isPending || remaining <= 0}
              className="px-5 py-2.5"
            >
              {generateMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              <span>{generateMutation.isPending ? 'Generating deck...' : 'Generate Flashcards'}</span>
            </Button>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-5 max-w-2xl w-full mx-auto py-2">
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <span className="tabular-nums">
            Card {currentIdx + 1} of {cards.length}
          </span>
          <span className="tabular-nums">Interval: {current.interval_days}d</span>
        </div>
        <div className="h-1 w-full rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high overflow-hidden">
          <div
            className="h-full bg-primary transition-[width] duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      <article className="bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-7 sm:p-10 shadow-card flex flex-col gap-7 min-h-[300px] justify-between">
        <header className="flex items-center justify-between">
          <span className="font-label text-label-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Prompt
          </span>
          {current.citation_label && (
            <span className="px-2 py-0.5 rounded-sm bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {current.citation_label}
            </span>
          )}
        </header>

        <div className="text-center py-2">
          <h2 className="font-headline text-[24px] sm:text-[26px] leading-snug text-light-on-surface dark:text-dark-on-surface">
            {current.question}
          </h2>
        </div>

        {showAnswer && (
          <div className="animate-fade-in border-t border-light-outline-variant dark:border-dark-outline-variant pt-5 flex flex-col gap-2">
            <span className="font-label text-label-sm uppercase tracking-wider text-primary">Answer</span>
            <p className="font-body text-[15px] leading-relaxed text-light-on-surface dark:text-dark-on-surface">
              {current.answer}
            </p>
          </div>
        )}

        <div className="flex justify-center pt-1">
          <Button variant="secondary" onClick={() => setShowAnswer((v) => !v)} className="px-4 py-2">
            {showAnswer ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            <span>{showAnswer ? 'Hide Answer' : 'Reveal Answer'}</span>
            <span className="kbd-hint hidden sm:inline-flex ml-1">Space</span>
          </Button>
        </div>
      </article>

      <section aria-label="SM-2 spaced repetition rating" className="flex flex-col gap-2.5">
        <div className="flex items-center justify-between px-0.5">
          <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
            How well did you recall this?
          </span>
          <span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Press 1–4
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          {RATINGS.map((item) => (
            <button
              key={item.rating}
              type="button"
              disabled={reviewMutation.isPending}
              onClick={() => handleRate(item.rating)}
              className={`flex flex-col items-center justify-center gap-0.5 py-2.5 px-3 rounded-DEFAULT border transition-colors ${item.style}`}
            >
              <div className="flex items-center gap-1.5">
                <span className="font-label text-label-lg font-semibold">{item.rating}</span>
                <span className="kbd-hint">{item.keyNum}</span>
              </div>
              <span className="font-mono text-[11px] opacity-80 tabular-nums">{item.hint}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
