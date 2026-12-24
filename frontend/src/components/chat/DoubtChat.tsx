import { useState, type FormEvent } from 'react';
import { AlertCircle, ArrowUp, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import { useDoubtChat } from '../../hooks/useStudyData';
import type { SourceSummary } from '../../models';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';
import { buildYoutubeTimestampUrl } from '../notes/highlightText';

const STARTER_PROMPTS = [
  'Summarize the core ideas from this lecture',
  'What definitions or formulas are most important for exams?',
  'Give me a simple real-world analogy for the main concept',
];

export function DoubtChat({ source }: { source: SourceSummary }) {
  const allowGeneralAi = useWorkspaceStore((s) => s.allowGeneralAi);
  const setAllowGeneralAi = useWorkspaceStore((s) => s.setAllowGeneralAi);
  const remaining = useQuotaStore((s) => s.quota.remaining);

  const { historyQuery, askMutation } = useDoubtChat(source.id);
  const [question, setQuestion] = useState('');

  const messages = historyQuery.data ?? [];

  const submitQuestion = (text: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 2 || askMutation.isPending || remaining <= 0) return;
    askMutation.mutate(
      { question: trimmed, allowGeneralAi },
      { onSuccess: () => setQuestion('') },
    );
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  return (
    <div className="flex flex-col gap-5 max-w-3xl w-full mx-auto pb-8">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-md bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant">
        <div className="flex items-center gap-2 text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <ShieldCheck className={`w-4 h-4 shrink-0 ${allowGeneralAi ? 'text-accent' : 'text-primary'}`} />
          <span className="font-label text-label-md text-light-on-surface dark:text-dark-on-surface">
            {allowGeneralAi ? 'Lecture + General AI' : 'Source-only mode'}
          </span>
          <span className="hidden sm:inline font-body text-[12px]">
            · {allowGeneralAi ? 'Allows outside context' : 'Refuses off-topic questions'}
          </span>
        </div>

        <label className="inline-flex items-center gap-2 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={allowGeneralAi}
            onChange={(e) => setAllowGeneralAi(e.target.checked)}
            className="w-3.5 h-3.5 rounded-sm border-light-outline accent-primary cursor-pointer"
          />
          <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Allow general knowledge
          </span>
        </label>
      </div>

      <section aria-label="Doubt solver conversation" className="flex flex-col gap-5 min-h-[360px]">
        {messages.length === 0 && (
          <div className="py-10 flex flex-col items-center text-center gap-5">
            <div className="flex flex-col gap-1.5 max-w-md">
              <h2 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
                Ask anything about this lecture
              </h2>
              <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Answers pull directly from <strong>{source.title}</strong> with exact timestamps and page citations.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row flex-wrap items-center justify-center gap-2 max-w-xl">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => setQuestion(prompt)}
                  className="px-3.5 py-2 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface hover:border-primary/40 transition-colors"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[82%] bg-light-surface-container-high/80 dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface rounded-lg rounded-br-sm px-4 py-2.5 border border-light-outline-variant/60 dark:border-dark-outline-variant">
                  <p className="font-body text-body-md leading-relaxed">{msg.content}</p>
                </div>
              </div>
            );
          }

          if (msg.guardrail_triggered) {
            return (
              <div key={msg.id} className="flex justify-start">
                <article className="max-w-xl bg-warning-container/80 border border-warning/30 text-on-warning-container rounded-lg p-4 flex items-start gap-3">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-warning" />
                  <div className="flex flex-col gap-1">
                    <p className="font-title text-title-md">{msg.content}</p>
                    <p className="font-body text-body-sm opacity-90">
                      Turn on <strong>Allow general knowledge</strong> above if you’d like an explanation beyond this lecture.
                    </p>
                  </div>
                </article>
              </div>
            );
          }

          return (
            <div key={msg.id} className="flex justify-start">
              <article className="max-w-2xl w-full bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-5 shadow-subtle flex flex-col gap-3">
                <header className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-primary" />
                    <span className="font-label text-label-md font-semibold text-light-on-surface dark:text-dark-on-surface">
                      Tutor
                    </span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full font-mono text-[10.5px] ${
                      msg.general_ai_mode
                        ? 'bg-accent-container text-on-accent-container'
                        : 'bg-primary-container text-on-primary-container dark:bg-primary/20 dark:text-dark-on-surface'
                    }`}
                  >
                    {msg.general_ai_mode ? 'General + Source' : 'Grounded'}
                  </span>
                </header>

                <p className="font-body text-body-md leading-relaxed whitespace-pre-wrap text-light-on-surface dark:text-dark-on-surface">
                  {msg.content}
                </p>

                {msg.citations.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-2 border-t border-light-outline-variant/60 dark:border-dark-outline-variant">
                    {msg.citations.map((cite, idx) => {
                      const ytUrl =
                        source.source_type === 'youtube'
                          ? buildYoutubeTimestampUrl(source.source_ref, cite)
                          : null;
                      return ytUrl ? (
                        <a
                          key={idx}
                          href={ytUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center px-2 py-0.5 rounded-sm bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-primary dark:text-dark-on-surface font-mono text-[11px] hover:border-primary transition-colors"
                        >
                          {cite}
                        </a>
                      ) : (
                        <span
                          key={idx}
                          className="inline-flex items-center px-2 py-0.5 rounded-sm bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface-variant dark:text-dark-on-surface-variant font-mono text-[11px]"
                        >
                          {cite}
                        </span>
                      );
                    })}
                  </div>
                )}
              </article>
            </div>
          );
        })}
      </section>

      <form
        onSubmit={handleSubmit}
        className="sticky bottom-4 bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-1.5 pl-3.5 shadow-card flex items-center gap-2 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/15 transition-all"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about this lecture..."
          className="flex-1 py-2 bg-transparent border-0 font-body text-body-md placeholder:text-light-on-surface-variant/65 dark:placeholder:text-dark-on-surface-variant/65 focus:ring-0 focus:outline-none"
        />
        <Button
          type="submit"
          aria-label="Send question"
          disabled={askMutation.isPending || question.trim().length < 2 || remaining <= 0}
          className="px-3 py-2"
        >
          {askMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <ArrowUp className="w-4 h-4" />}
          <span className="hidden sm:inline">Ask</span>
        </Button>
      </form>
    </div>
  );
}
