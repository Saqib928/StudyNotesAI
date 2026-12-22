import { useCallback, useEffect, useState } from 'react';
import { Eye, EyeOff, Layers, Loader2, Sparkles } from 'lucide-react';
import { useFlashcards } from '../../hooks/useStudyData';
import { useQuotaStore } from '../../store/useQuotaStore';
import type { Flashcard, ReviewRating } from '../../models';
import { Button } from '../common/Button';
import { EmptyState } from '../common/EmptyState';

interface FlashcardDeckProps {
  sourceId?: string | null;
  onlyDue?: boolean;
}

const RATINGS: { rating: ReviewRating; hint: string; style: string }[] = [
  { rating: 'Again', hint: '<1d', style: 'bg-error-container text-on-error-container border-error' },
  { rating: 'Hard', hint: '1d', style: 'bg-warning-container text-on-warning-container border-warning' },
  { rating: 'Good', hint: '3d', style: 'bg-primary-container text-on-primary-container border-primary' },
  { rating: 'Easy', hint: '6d', style: 'bg-success-container text-on-success-container border-success' },
];

export function FlashcardDeck({ sourceId, onlyDue = false }: FlashcardDeckProps) {
  const remaining = useQuotaStore((s) => s.quota.remaining);
  const { dueQuery, sourceDeckQuery, generateMutation, reviewMutation } = useFlashcards(sourceId);
  const [index, setIndex] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);

  const cards: Flashcard[] = onlyDue
    ? (dueQuery.data ?? [])
    : (sourceDeckQuery.data ?? []);

  const current = cards[index % Math.max(1, cards.length)];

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
        icon={<Layers className="w-6 h-6" />}
        title={onlyDue ? 'No Flashcards Due Right Now' : 'No Flashcards Generated Yet'}
        description={
          onlyDue
            ? 'All scheduled spaced-repetition cards are caught up. Open a lecture in Workspace to generate more cards.'
            : 'Generate high-yield Q&A flashcards from this lecture to practice with deterministic SM-2 scheduling.'
        }
        action={
          !onlyDue && sourceId ? (
            <Button
              onClick={() => generateMutation.mutate(sourceId)}
              disabled={generateMutation.isPending || remaining <= 0}
            >
              {generateMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              <span>{generateMutation.isPending ? 'Generating Cards...' : 'Generate Flashcards'}</span>
            </Button>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-6 max-w-3xl w-full mx-auto">
      <div className="flex items-center justify-center py-2">
        <article className="w-full max-w-[680px] bg-light-surface-container-low/90 dark:bg-dark-surface-container-low/90 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-7 sm:p-8 shadow-2xl flex flex-col gap-6">
          <header className="flex items-center justify-between">
            <span className="inline-flex items-center px-3 py-1 rounded-full bg-accent-container text-on-accent-container font-label text-label-sm">
              Question
            </span>
            <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant tabular-nums">
              Card {(index % cards.length) + 1} of {cards.length} • Interval {current.interval_days}d
            </span>
          </header>

          <div className="py-3 text-center">
            <h2 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
              {current.question}
            </h2>
          </div>

          {showAnswer && (
            <div className="border-t border-light-outline-variant dark:border-dark-outline-variant pt-5 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-sm uppercase tracking-wider text-accent">Answer</span>
                {current.citation_label && (
                  <span className="px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm">
                    {current.citation_label}
                  </span>
                )}
              </div>
              <p className="font-body text-body-md">{current.answer}</p>
            </div>
          )}

          <div className="flex justify-center">
            <Button variant="secondary" onClick={() => setShowAnswer((v) => !v)}>
              {showAnswer ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              <span>{showAnswer ? 'Hide Answer' : 'Show Answer'}</span>
            </Button>
          </div>
        </article>
      </div>

      <section
        aria-label="SM-2 spaced repetition rating"
        className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-4 shadow-lg flex flex-col gap-3"
      >
        <div className="flex items-center justify-between px-1">
          <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Rate recall difficulty to schedule next review
          </span>
          <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Keys 1–4
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {RATINGS.map((item) => (
            <button
              key={item.rating}
              type="button"
              disabled={reviewMutation.isPending}
              onClick={() => handleRate(item.rating)}
              className={`flex flex-col items-center justify-center gap-0.5 py-2.5 px-3 rounded-lg border shadow-sm hover:-translate-y-0.5 hover:shadow-md transition-[transform,box-shadow] ${item.style}`}
            >
              <span className="font-label text-label-lg">{item.rating}</span>
              <span className="font-mono text-mono-sm tabular-nums">{item.hint}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
