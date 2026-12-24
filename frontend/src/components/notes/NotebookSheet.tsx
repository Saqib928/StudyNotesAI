import { useEffect, useState } from 'react';
import { CheckSquare, Download, Eye, EyeOff, FileText, Loader2, Printer, RefreshCw, Sparkles } from 'lucide-react';
import { useNotesActions, useStudyNotes } from '../../hooks/useNotes';
import type { ExamMode, SourceSummary } from '../../models';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';
import { EmptyState } from '../common/EmptyState';
import { NoteSectionBlock } from './NoteSectionBlock';

interface NotebookSheetProps {
  source: SourceSummary;
}

export function NotebookSheet({ source }: NotebookSheetProps) {
  const examMode = useWorkspaceStore((s) => s.examMode);
  const setExamMode = useWorkspaceStore((s) => s.setExamMode);
  const remaining = useQuotaStore((s) => s.quota.remaining);

  const notesQuery = useStudyNotes(source.id, examMode);
  const { generateNotes, exportMarkdown } = useNotesActions(source.id, examMode);

  const [quizMode, setQuizMode] = useState(false);
  const [revealedIndexes, setRevealedIndexes] = useState<number[]>([]);
  const [checkedQuestions, setCheckedQuestions] = useState<number[]>([]);

  useEffect(() => {
    setQuizMode(false);
    setRevealedIndexes([]);
    setCheckedQuestions([]);
  }, [source.id, examMode, notesQuery.data?.notes]);

  const activeNotes = notesQuery.data?.notes;
  const isGenerating = generateNotes.isPending;

  const handleModeSwitch = (mode: ExamMode) => {
    setExamMode(mode);
  };

  const toggleReveal = (idx: number) => {
    setRevealedIndexes((prev) => (prev.includes(idx) ? prev : [...prev, idx]));
  };

  const toggleQuizMode = () => {
    setQuizMode((prev) => !prev);
    setRevealedIndexes([]);
  };

  const toggleQuestion = (idx: number) => {
    setCheckedQuestions((prev) => (prev.includes(idx) ? prev.filter((i) => i !== idx) : [...prev, idx]));
  };

  const hasCues = Boolean(activeNotes?.sections.some((sec) => sec.cue_question));

  return (
    <div className="flex flex-col gap-6">
      <div className="no-print flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1 min-w-0">
          <div className="flex items-center gap-2 font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant uppercase tracking-wide">
            <span>{source.subject}</span>
            <span>·</span>
            <span>{source.source_type}</span>
            {source.duration_or_pages && (
              <>
                <span>·</span>
                <span>{source.duration_or_pages}</span>
              </>
            )}
          </div>
          <h1 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
            {source.title}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="tablist"
            aria-label="Note depth mode"
            className="inline-flex items-center p-0.5 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant"
          >
            {(['quick_revision', 'exam_detailed'] as const).map((mode) => (
              <button
                key={mode}
                role="tab"
                type="button"
                aria-selected={examMode === mode}
                onClick={() => handleModeSwitch(mode)}
                className={`px-3 py-1.5 rounded-sm font-label text-label-md transition-all duration-state-change ${
                  examMode === mode
                    ? 'bg-light-surface-container-low dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface shadow-subtle font-medium'
                    : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
                }`}
              >
                {mode === 'quick_revision' ? 'Quick Revision' : 'Detailed'}
              </button>
            ))}
          </div>

          {activeNotes && hasCues && (
            <Button variant="secondary" onClick={toggleQuizMode} className="py-1.5">
              {quizMode ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
              <span>{quizMode ? 'Show Notes' : 'Quiz Mode'}</span>
            </Button>
          )}
          {activeNotes && (
            <Button
              variant="secondary"
              onClick={() => generateNotes.mutate({ targetMode: examMode, forceRegenerate: true })}
              disabled={isGenerating || remaining <= 0}
              className="py-1.5"
              title="Regenerate fresh notes using updated student notebook style (uses 1 quota)"
            >
              {isGenerating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
              <span>{isGenerating ? 'Rewriting...' : 'Rewrite'}</span>
            </Button>
          )}
          <Button variant="secondary" onClick={() => window.print()} disabled={!activeNotes} className="py-1.5">
            <Printer className="w-3.5 h-3.5" />
            <span>Print / PDF</span>
          </Button>
          <Button variant="secondary" onClick={exportMarkdown} disabled={!activeNotes} className="py-1.5">
            <Download className="w-3.5 h-3.5" />
            <span>Markdown</span>
          </Button>
        </div>
      </div>

      {notesQuery.isLoading ? (
        <EmptyState
          icon={<Loader2 className="w-5 h-5 animate-spin" />}
          title="Loading Study Notes"
          description={`Checking saved ${examMode === 'quick_revision' ? 'Quick Revision' : 'Detailed'} notes for this lecture...`}
        />
      ) : !activeNotes ? (
        <EmptyState
          icon={<FileText className="w-5 h-5" />}
          title={`Create ${examMode === 'quick_revision' ? 'Quick Revision' : 'Detailed'} Notes`}
          description="Generate authentic Cornell-style student notes with margin recall cues, arrow flows, comparison tables, worked examples, common traps, and a self-test box."
          action={
            <Button
              onClick={() => generateNotes.mutate({ targetMode: examMode })}
              disabled={isGenerating || remaining <= 0}
              className="px-5 py-2.5"
            >
              {isGenerating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              <span>{isGenerating ? 'Writing notes...' : 'Generate Notes'}</span>
            </Button>
          }
        />
      ) : (
        <div className="w-full flex justify-center pb-10">
          <div className="w-full max-w-[860px] relative">
            <article className="print-sheet w-full min-h-[960px] bg-notebook-paper dark:bg-notebook-paper-dark border border-notebook-rule dark:border-dark-outline-variant rounded-md shadow-paper relative ruled-paper overflow-hidden flex flex-col justify-between">
              {/* Vertical Cornell Margin Line aligned between cue column & main notes on md+ */}
              <div
                className="hidden md:block absolute top-0 bottom-0 left-[184px] w-px bg-notebook-margin/60 dark:bg-notebook-margin/35"
                aria-hidden="true"
              />

              <div className="px-6 sm:px-8 pt-8 pb-8 flex flex-col gap-6">
                <header className="md:pl-[180px] flex flex-wrap items-end justify-between gap-4 border-b border-notebook-rule dark:border-dark-outline-variant pb-4">
                  <div className="flex flex-col gap-1">
                    <span className="font-mono text-mono-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
                      {activeNotes.subject} · {activeNotes.exam_mode === 'quick_revision' ? 'Quick Revision' : 'Exam Detailed'}
                    </span>
                    <h2 className="font-handwritten text-[28px] leading-tight text-light-on-surface dark:text-dark-on-surface">
                      {activeNotes.lecture_title}
                    </h2>
                  </div>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                    {activeNotes.sections.length} sections
                  </span>
                </header>

                {/* Big Picture + Notation strip */}
                {(activeNotes.big_picture || (activeNotes.key_symbols && activeNotes.key_symbols.length > 0)) && (
                  <div className="md:pl-[180px] flex flex-col gap-2">
                    {activeNotes.big_picture && (
                      <div className="rounded-sm bg-light-surface-container/65 dark:bg-dark-surface-container/65 border border-notebook-rule dark:border-dark-outline-variant px-4 py-2.5">
                        <span className="block font-label text-[10px] uppercase tracking-wider font-semibold text-light-on-surface-variant dark:text-dark-on-surface-variant mb-0.5">
                          Big Picture (in plain words)
                        </span>
                        <p className="font-handwritten text-[16.5px] leading-snug text-light-on-surface dark:text-dark-on-surface">
                          {activeNotes.big_picture}
                        </p>
                      </div>
                    )}
                    {activeNotes.key_symbols && activeNotes.key_symbols.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-label text-[10px] uppercase tracking-wider font-semibold text-light-on-surface-variant dark:text-dark-on-surface-variant mr-1">
                          Notation:
                        </span>
                        {activeNotes.key_symbols.map((sym, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-0.5 rounded-sm bg-light-surface-container-low/90 dark:bg-dark-surface-container-high/80 border border-notebook-rule/80 dark:border-dark-outline-variant font-mono text-[11px]"
                          >
                            {sym}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {quizMode && (
                  <p className="no-print md:pl-[180px] font-mono text-[11.5px] text-primary">
                    Quiz Mode active — read the left-margin cues, answer out loud, then click any section to reveal.
                  </p>
                )}

                {/* Cornell Header Labels on md+ */}
                <div className="hidden md:grid grid-cols-[152px_1fr] -mb-3">
                  <span className="font-label text-[10px] uppercase tracking-wider font-semibold text-notebook-margin/80">
                    Cue / Question
                  </span>
                  <span className="pl-7 font-label text-[10px] uppercase tracking-wider font-semibold text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">
                    Notes
                  </span>
                </div>

                {activeNotes.sections.map((section, idx) => (
                  <NoteSectionBlock
                    key={idx}
                    section={section}
                    index={idx}
                    source={source}
                    isHidden={quizMode && !revealedIndexes.includes(idx)}
                    onReveal={() => toggleReveal(idx)}
                  />
                ))}

                {/* Cornell Bottom Summary / Test Yourself Box */}
                {activeNotes.self_test_questions && activeNotes.self_test_questions.length > 0 && (
                  <section className="print-avoid-break md:ml-[180px] mt-2 rounded-sm border-2 border-notebook-rule dark:border-dark-outline bg-light-surface-container/50 dark:bg-dark-surface-container/50 px-4 py-3.5 flex flex-col gap-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <CheckSquare className="w-4 h-4 text-primary" />
                        <h3 className="font-label text-[11px] uppercase tracking-wider font-semibold text-light-on-surface dark:text-dark-on-surface">
                          Test Yourself (Closed Book)
                        </h3>
                      </div>
                      <span className="font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {checkedQuestions.length}/{activeNotes.self_test_questions.length} recalled
                      </span>
                    </div>
                    <ul className="flex flex-col gap-1.5">
                      {activeNotes.self_test_questions.map((question, qIdx) => {
                        const checked = checkedQuestions.includes(qIdx);
                        return (
                          <li key={qIdx}>
                            <label className="flex items-start gap-2.5 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() => toggleQuestion(qIdx)}
                                className="mt-1.5 accent-primary rounded-sm"
                              />
                              <span
                                className={`font-handwritten text-[16px] leading-snug ${
                                  checked
                                    ? 'line-through opacity-60 text-light-on-surface-variant dark:text-dark-on-surface-variant'
                                    : 'text-light-on-surface dark:text-dark-on-surface'
                                }`}
                              >
                                {question}
                              </span>
                            </label>
                          </li>
                        );
                      })}
                    </ul>
                  </section>
                )}
              </div>

              <footer className="px-6 sm:px-8 md:pl-[212px] py-4 border-t border-notebook-rule dark:border-dark-outline-variant flex items-center justify-between font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
                <span>StudyNote · Student Revision Sheet</span>
                <span className="truncate max-w-[60%]">{source.title}</span>
              </footer>
            </article>
          </div>
        </div>
      )}
    </div>
  );
}
