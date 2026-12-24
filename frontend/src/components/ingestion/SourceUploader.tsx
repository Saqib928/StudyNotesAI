import { useState, type FormEvent } from 'react';
import { BookOpen, FileUp, Link2, Loader2, Type, AlertCircle } from 'lucide-react';
import { useIngestSource } from '../../hooks/useSources';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore, type IngestMode } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';

const SOURCE_TABS: { id: IngestMode; label: string; icon: typeof Link2 }[] = [
  { id: 'youtube', label: 'YouTube', icon: Link2 },
  { id: 'pdf', label: 'PDF', icon: FileUp },
  { id: 'text', label: 'Text', icon: Type },
];

export function SourceUploader() {
  const ingestMode = useWorkspaceStore((s) => s.ingestMode);
  const setIngestMode = useWorkspaceStore((s) => s.setIngestMode);
  const fallbackHint = useWorkspaceStore((s) => s.youtubeFallbackHint);
  const setFallbackHint = useWorkspaceStore((s) => s.setYoutubeFallbackHint);
  const remaining = useQuotaStore((s) => s.quota.remaining);

  const { ingestYoutube, ingestText, ingestPdf } = useIngestSource();
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [rawText, setRawText] = useState('');
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');

  const isLoading = ingestYoutube.isPending || ingestText.isPending || ingestPdf.isPending;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (remaining <= 0) return;

    if (ingestMode === 'youtube' && youtubeUrl.trim()) {
      ingestYoutube.mutate({ url: youtubeUrl.trim(), title: title.trim() || undefined });
    } else if (ingestMode === 'text' && rawText.trim().length >= 20) {
      ingestText.mutate({ text: rawText.trim(), title: title.trim() || undefined });
    } else if (ingestMode === 'pdf' && pdfFile) {
      ingestPdf.mutate({ file: pdfFile, title: title.trim() || undefined });
    }
  };

  return (
    <section className="rounded-md bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant p-3 flex flex-col gap-2.5 shadow-subtle">
      <div className="flex items-center justify-between px-0.5">
        <h2 className="font-label text-label-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
          Add Source
        </h2>
        <BookOpen className="w-3.5 h-3.5 text-light-on-surface-variant/70 dark:text-dark-on-surface-variant/70" />
      </div>

      <div
        role="tablist"
        aria-label="Ingest source"
        className="grid grid-cols-3 gap-0.5 p-0.5 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container"
      >
        {SOURCE_TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={ingestMode === id}
            onClick={() => setIngestMode(id)}
            className={`inline-flex items-center justify-center gap-1 py-1.5 rounded-sm font-label text-label-md transition-all duration-state-change ${
              ingestMode === id
                ? 'bg-light-surface-container-low dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface shadow-subtle'
                : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
            }`}
          >
            <Icon className="w-3 h-3" />
            <span>{label}</span>
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-2">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Title (optional)"
          className="w-full px-2.5 py-1.5 rounded-sm bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm placeholder:text-light-on-surface-variant/60 dark:placeholder:text-dark-on-surface-variant/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
        />

        {ingestMode === 'youtube' && (
          <input
            type="url"
            required
            value={youtubeUrl}
            onChange={(e) => setYoutubeUrl(e.target.value)}
            placeholder="Paste YouTube URL..."
            className="w-full px-2.5 py-2 rounded-sm bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm placeholder:text-light-on-surface-variant/60 dark:placeholder:text-dark-on-surface-variant/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
          />
        )}

        {ingestMode === 'pdf' && (
          <label className="flex flex-col items-center justify-center gap-1 px-3 py-3.5 rounded-sm border border-dashed border-light-outline/50 dark:border-dark-outline/60 bg-light-surface dark:bg-dark-surface cursor-pointer hover:border-primary transition-colors text-center">
            <FileUp className="w-4 h-4 text-primary shrink-0" />
            <span className="font-body text-body-sm truncate max-w-full">
              {pdfFile ? pdfFile.name : 'Drop or choose PDF'}
            </span>
            <span className="font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
              Up to 10 MB
            </span>
            <input
              type="file"
              accept="application/pdf,.pdf"
              className="sr-only"
              onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
            />
          </label>
        )}

        {ingestMode === 'text' && (
          <textarea
            required
            minLength={20}
            rows={4}
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Paste transcript or notes (20+ chars)..."
            className="w-full px-2.5 py-2 rounded-sm bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm placeholder:text-light-on-surface-variant/60 dark:placeholder:text-dark-on-surface-variant/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15 resize-y"
          />
        )}

        <Button type="submit" disabled={isLoading || remaining <= 0} className="w-full py-1.5">
          {isLoading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
          <span>{isLoading ? 'Processing...' : 'Add to Workspace'}</span>
        </Button>
      </form>

      {fallbackHint ? (
        <div className="flex items-start gap-2 px-2.5 py-2 rounded-sm bg-warning-container text-on-warning-container">
          <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
          <div className="flex flex-col gap-1 font-body text-[12px] leading-snug">
            <span>{fallbackHint}</span>
            <button type="button" onClick={() => setFallbackHint(null)} className="text-left underline font-medium">
              Dismiss
            </button>
          </div>
        </div>
      ) : (
        ingestMode === 'youtube' && (
          <p className="font-body text-[11.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant px-0.5 leading-snug">
            No captions?{' '}
            <button
              type="button"
              onClick={() => setIngestMode('text')}
              className="text-primary dark:text-dark-on-surface underline underline-offset-2 font-medium hover:opacity-80"
            >
              Paste transcript instead
            </button>
          </p>
        )
      )}
    </section>
  );
}
