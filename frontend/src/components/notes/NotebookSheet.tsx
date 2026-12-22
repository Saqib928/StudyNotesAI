import { Download, FileDown, Lightbulb, Loader2, Sparkles } from 'lucide-react';
import { useNotesActions, useStudyNotes } from '../../hooks/useNotes';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import type { ExamMode, SourceSummary } from '../../models';
import { Button } from '../common/Button';
import { EmptyState } from '../common/EmptyState';
import { buildYoutubeTimestampUrl, renderHighlightedText } from './highlightText';

interface NotebookSheetProps {
  source: SourceSummary;
}

export function NotebookSheet({ source }: NotebookSheetProps) {
  const examMode = useWorkspaceStore((s) => s.examMode);
  const setExamMode = useWorkspaceStore((s) => s.setExamMode);
  const remaining = useQuotaStore((s) => s.quota.remaining);

  const notesQuery = useStudyNotes(source.id, examMode);
  const { generateNotes, exportMarkdown } = useNotesActions(source.id, examMode);

  const activeNotes = notesQuery.data?.notes;
  const isGenerating = generateNotes.isPending;

  const handleModeSwitch = (mode: ExamMode) => {
    setExamMode(mode);
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
            {source.title}
          </h1>
          <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            {source.subject} • {source.source_type.toUpperCase()} ({source.duration_or_pages || 'indexed'})
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div
            role="tablist"
            aria-label="Note depth mode"
            className="inline-flex items-center p-1 rounded-full bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border border-light-outline-variant dark:border-dark-outline-variant gap-1 shadow-sm"
          >
            {(['quick_revision', 'exam_detailed'] as const).map((mode) => (
              <button
                key={mode}
                role="tab"
                type="button"
                aria-selected={examMode === mode}
                onClick={() => handleModeSwitch(mode)}
                className={`px-3.5 py-1.5 rounded-full font-label text-label-md transition-colors ${
                  examMode === mode
                    ? 'bg-primary text-on-primary shadow-sm'
                    : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
                }`}
              >
                {mode === 'quick_revision' ? 'Quick Revision' : 'Exam Detailed'}
              </button>
            ))}
          </div>

          <Button variant="secondary" onClick={() => window.print()} disabled={!activeNotes}>
            <FileDown className="w-4 h-4 text-primary" />
            <span>Download A4 PDF</span>
          </Button>
          <Button variant="secondary" onClick={exportMarkdown} disabled={!activeNotes}>
            <Download className="w-4 h-4 text-primary" />
            <span>Export .md</span>
          </Button>
        </div>
      </div>

      {notesQuery.isLoading ? (
        <EmptyState
          icon={<Loader2 className="w-6 h-6 animate-spin text-primary" />}
          title="Loading Study Notes"
          description={`Checking saved ${examMode === 'quick_revision' ? 'Quick Revision' : 'Exam Detailed'} notes for this lecture...`}
        />
      ) : !activeNotes ? (
        <EmptyState
          icon={<Sparkles className="w-6 h-6" />}
          title={`Generate ${examMode === 'quick_revision' ? 'Quick Revision' : 'Exam Detailed'} Notes`}
          description="Transform this lecture into ruled notebook sheets with highlighted key exam concepts, timestamps, and exam tips."
          action={
            <Button onClick={() => generateNotes.mutate(examMode)} disabled={isGenerating || remaining <= 0}>
              {isGenerating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              <span>{isGenerating ? 'Writing Notes...' : 'Generate Study Notes'}</span>
            </Button>
          }
        />
      ) : (
        <div className="w-full flex justify-center py-2 pb-6">
          <div className="w-full max-w-[794px] relative">
            <div className="no-print absolute inset-0 translate-x-2 translate-y-2 bg-notebook-paper/75 dark:bg-notebook-paper-dark/75 border border-light-outline-variant dark:border-dark-outline-variant rounded-sm shadow-md" aria-hidden="true" />
            <div className="no-print absolute inset-0 translate-x-1 translate-y-1 bg-notebook-paper/90 dark:bg-notebook-paper-dark/90 border border-light-outline-variant dark:border-dark-outline-variant rounded-sm shadow-lg" aria-hidden="true" />

            <article className="print-sheet w-full min-h-[1000px] bg-notebook-paper dark:bg-notebook-paper-dark border border-light-outline-variant dark:border-dark-outline-variant rounded-sm shadow-2xl relative ruled-paper overflow-hidden flex flex-col justify-between">
              <div className="absolute top-0 bottom-0 left-14 sm:left-16 w-px bg-notebook-margin" aria-hidden="true" />
              <div className="no-print hidden sm:block absolute top-24 left-5 w-4 h-4 rounded-full bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant shadow-inner" aria-hidden="true" />
              <div className="no-print hidden sm:block absolute top-1/2 -translate-y-1/2 left-5 w-4 h-4 rounded-full bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant shadow-inner" aria-hidden="true" />
              <div className="no-print hidden sm:block absolute bottom-24 left-5 w-4 h-4 rounded-full bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant shadow-inner" aria-hidden="true" />

              <div className="pl-20 sm:pl-24 pr-6 sm:pr-10 pt-8 pb-6 flex flex-col gap-6">
                <header className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-notebook-rule dark:border-dark-outline-variant pb-3">
                  <div className="flex flex-col gap-0.5">
                    <span className="font-mono text-mono-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
                      {activeNotes.subject} • {activeNotes.exam_mode.replace('_', ' ')}
                    </span>
                    <h2 className="font-handwritten text-handwritten-lg text-light-on-surface dark:text-dark-on-surface">
                      {activeNotes.lecture_title}
                    </h2>
                  </div>
                  <span className="px-2.5 py-1 rounded-sm bg-light-surface-container/70 dark:bg-dark-surface-container/70 border border-notebook-rule dark:border-dark-outline-variant font-mono text-mono-sm">
                    {activeNotes.sections.length} Sections
                  </span>
                </header>

                {activeNotes.sections.map((section, idx) => {
                  const ytUrl =
                    source.source_type === 'youtube'
                      ? buildYoutubeTimestampUrl(source.source_ref, section.time_ref)
                      : null;

                  return (
                    <section key={idx} className="print-avoid-break flex flex-col gap-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="font-handwritten text-handwritten-lg text-light-on-surface dark:text-dark-on-surface underline decoration-accent/50 decoration-2 underline-offset-4">
                          {idx + 1}. {section.topic_heading}
                        </h3>
                        {section.time_ref &&
                          (ytUrl ? (
                            <a
                              href={ytUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center px-2 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm shadow-sm hover:-translate-y-0.5 transition-transform"
                            >
                              {section.time_ref}
                            </a>
                          ) : (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm">
                              {section.time_ref}
                            </span>
                          ))}
                      </div>

                      {section.key_points.map((pt, pIdx) => (
                        <p key={pIdx} className="font-handwritten text-handwritten-md text-light-on-surface dark:text-dark-on-surface">
                          • {renderHighlightedText(pt, section.highlighted_phrases)}
                        </p>
                      ))}

                      {section.definition_or_formula && (
                        <div className="border border-dashed border-light-outline dark:border-dark-outline rounded-md bg-light-surface-container/50 dark:bg-dark-surface-container/50 px-3.5 py-2.5 font-mono text-mono-sm">
                          {section.definition_or_formula}
                        </div>
                      )}

                      {section.exam_tip && (
                        <aside className="bg-sticky-tip border-l-4 border-sticky-tip-accent text-on-sticky-tip rounded-r-md p-3.5 shadow-md -rotate-[0.4deg] relative flex flex-col gap-1 my-1">
                          <div className="flex items-center gap-1.5">
                            <Lightbulb className="w-4 h-4 shrink-0" />
                            <span className="font-label text-label-sm uppercase tracking-wider">Exam Tip</span>
                          </div>
                          <p className="font-handwritten text-handwritten-md text-on-sticky-tip">{section.exam_tip}</p>
                        </aside>
                      )}
                    </section>
                  );
                })}
              </div>

              <footer className="pl-20 sm:pl-24 pr-10 py-4 border-t border-notebook-rule dark:border-dark-outline-variant flex items-center justify-between font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                <span>StudyNote AI • A4 Revision Sheet</span>
                <span>Grounded in {source.title}</span>
              </footer>
            </article>
          </div>
        </div>
      )}
    </div>
  );
}
