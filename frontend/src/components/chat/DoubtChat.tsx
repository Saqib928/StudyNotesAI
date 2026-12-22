import { useState, type FormEvent } from 'react';
import { AlertTriangle, Loader2, Send, ShieldCheck, Sparkles, Zap } from 'lucide-react';
import { useDoubtChat } from '../../hooks/useStudyData';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import type { SourceSummary } from '../../models';
import { Button } from '../common/Button';
import { buildYoutubeTimestampUrl } from '../notes/highlightText';

export function DoubtChat({ source }: { source: SourceSummary }) {
  const allowGeneralAi = useWorkspaceStore((s) => s.allowGeneralAi);
  const setAllowGeneralAi = useWorkspaceStore((s) => s.setAllowGeneralAi);
  const remaining = useQuotaStore((s) => s.quota.remaining);

  const { historyQuery, askMutation } = useDoubtChat(source.id);
  const [question, setQuestion] = useState('');

  const messages = historyQuery.data ?? [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = question.trim();
    if (trimmed.length < 2 || askMutation.isPending || remaining <= 0) return;
    askMutation.mutate(
      { question: trimmed, allowGeneralAi },
      { onSuccess: () => setQuestion('') },
    );
  };

  return (
    <div className="flex flex-col gap-5 max-w-4xl w-full mx-auto">
      <div className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl shadow-sm px-5 py-3.5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-accent-container text-on-accent-container font-label text-label-sm shadow-sm">
            <ShieldCheck className="w-4 h-4" />
            {allowGeneralAi ? 'Lecture + General AI Enabled' : 'Grounded in Lecture Only'}
          </span>
          <span className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Answers cite exact timestamps and PDF pages.
          </span>
        </div>

        <label className="inline-flex items-center gap-2.5 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={allowGeneralAi}
            onChange={(e) => setAllowGeneralAi(e.target.checked)}
            className="w-4 h-4 rounded text-primary focus:ring-primary"
          />
          <span className="font-label text-label-md">Allow General AI (outside lecture)</span>
        </label>
      </div>

      <section aria-label="Doubt solver conversation" className="flex flex-col gap-4 min-h-[340px]">
        {messages.length === 0 && (
          <div className="text-center py-12 font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Ask any doubt about <strong>{source.title}</strong>. Off-topic questions trigger the strict lecture guardrail.
          </div>
        )}

        {messages.map((msg) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-xl bg-primary text-on-primary rounded-xl rounded-br-sm px-5 py-3.5 shadow-md">
                  <p className="font-body text-body-md">{msg.content}</p>
                </div>
              </div>
            );
          }

          if (msg.guardrail_triggered) {
            return (
              <div key={msg.id} className="flex justify-start">
                <article className="max-w-2xl bg-warning-container border border-warning text-on-warning-container rounded-xl p-4 shadow-md flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
                  <div className="flex flex-col gap-1">
                    <p className="font-title text-title-md">{msg.content}</p>
                    <p className="font-body text-body-sm">
                      Toggle <strong>Allow General AI (outside lecture)</strong> above if you want a general explanation.
                    </p>
                  </div>
                </article>
              </div>
            );
          }

          return (
            <div key={msg.id} className="flex justify-start">
              <article className="max-w-2xl bg-light-surface-container-low/90 dark:bg-dark-surface-container-low/90 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-5 shadow-lg flex flex-col gap-3">
                <header className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-accent" />
                    <span className="font-title text-title-md">StudyNote AI</span>
                  </div>
                  {msg.general_ai_mode ? (
                    <span className="px-2.5 py-0.5 rounded-full bg-warning-container text-on-warning-container font-mono text-mono-sm">
                      Outside Lecture Mode
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm">
                      <Zap className="w-3 h-3" />
                      Lecture Grounded
                    </span>
                  )}
                </header>

                <p className="font-body text-body-md whitespace-pre-wrap">{msg.content}</p>

                {msg.citations.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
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
                          className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm shadow-sm hover:-translate-y-0.5 transition-transform"
                        >
                          {cite}
                        </a>
                      ) : (
                        <span
                          key={idx}
                          className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm"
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
        className="bg-light-surface-container-low/90 dark:bg-dark-surface-container-low/90 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-full p-2 pl-4 shadow-lg flex items-center gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a doubt about this lecture..."
          className="flex-1 px-2 py-1.5 bg-transparent border-0 font-body text-body-md focus:ring-0 focus:outline-none"
        />
        <Button type="submit" disabled={askMutation.isPending || question.trim().length < 2 || remaining <= 0}>
          {askMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          <span>Send</span>
        </Button>
      </form>
    </div>
  );
}
