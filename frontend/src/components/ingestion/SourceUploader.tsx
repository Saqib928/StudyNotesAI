import { useState, type FormEvent } from 'react';
import { AlertTriangle, FileUp, Loader2, Zap } from 'lucide-react';
import { useIngestSource } from '../../hooks/useSources';
import { useQuotaStore } from '../../store/useQuotaStore';
import { useWorkspaceStore, type IngestMode } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';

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

  const tabs: { id: IngestMode; label: string }[] = [
    { id: 'youtube', label: 'YouTube' },
    { id: 'pdf', label: 'PDF' },
    { id: 'text', label: 'Paste' },
  ];

  return (
    <section className="bg-light-surface-container/75 dark:bg-dark-surface-container/75 backdrop-blur-md border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-3.5 flex flex-col gap-3 shadow-sm">
      <h2 className="font-title text-title-md text-light-on-surface dark:text-dark-on-surface">Add Lecture</h2>

      <div
        role="tablist"
        aria-label="Ingest source"
        className="grid grid-cols-3 gap-1 p-1 rounded-full bg-light-surface-container-low/90 dark:bg-dark-surface-container-low/90 border border-light-outline-variant dark:border-dark-outline-variant"
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={ingestMode === tab.id}
            onClick={() => setIngestMode(tab.id)}
            className={`py-1 px-1.5 rounded-full font-label text-label-md text-center transition-colors duration-state-change ${
              ingestMode === tab.id
                ? 'bg-primary text-on-primary shadow-sm'
                : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-2.5">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Optional lecture title..."
          className="w-full px-3 py-1.5 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm focus:border-primary focus:outline-none"
        />

        {ingestMode === 'youtube' && (
          <input
            type="url"
            required
            value={youtubeUrl}
            onChange={(e) => setYoutubeUrl(e.target.value)}
            placeholder="https://youtube.com/watch?v=..."
            className="w-full px-3 py-2 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm focus:border-primary focus:outline-none"
          />
        )}

        {ingestMode === 'pdf' && (
          <label className="flex items-center justify-center gap-2 px-3 py-3 rounded-DEFAULT border border-dashed border-light-outline dark:border-dark-outline bg-light-surface-container-low/80 dark:bg-dark-surface-container-low/80 cursor-pointer hover:border-primary">
            <FileUp className="w-4 h-4 text-primary shrink-0" />
            <span className="font-body text-body-sm truncate">{pdfFile ? pdfFile.name : 'Choose lecture PDF (max 10 MB)'}</span>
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
            placeholder="Paste lecture transcript or study notes (min 20 chars)..."
            className="w-full px-3 py-2 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm focus:border-primary focus:outline-none resize-y"
          />
        )}

        <Button type="submit" disabled={isLoading || remaining <= 0} className="w-full py-2">
          {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
          <span>{isLoading ? 'Indexing...' : 'Ingest Lecture'}</span>
        </Button>
      </form>

      {fallbackHint ? (
        <div className="flex items-start gap-2 px-2.5 py-2 rounded-DEFAULT bg-warning-container text-on-warning-container">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex flex-col gap-1 font-body text-body-sm leading-tight">
            <span>{fallbackHint}</span>
            <button type="button" onClick={() => setFallbackHint(null)} className="text-left underline font-medium">
              Dismiss
            </button>
          </div>
        </div>
      ) : (
        <div className="flex items-start gap-2 px-2.5 py-2 rounded-DEFAULT bg-warning-container/80 text-on-warning-container">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <p className="font-body text-body-sm leading-tight">
            YouTube captions off?{' '}
            <button type="button" onClick={() => setIngestMode('text')} className="underline font-medium">
              1-Click Paste Transcript
            </button>
          </p>
        </div>
      )}
    </section>
  );
}
