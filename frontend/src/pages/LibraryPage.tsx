import { useState, type ChangeEvent } from 'react';
import { Download, Library, Loader2, Search, Sparkles, Trash2, Upload } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';
import { Navbar } from '../components/layout/Navbar';
import { Sidebar } from '../components/layout/Sidebar';
import { ROUTES } from '../config/constants';
import { useIngestSource, useSemanticSearch, useSourcesList } from '../hooks/useSources';
import { useWorkspaceBackup } from '../hooks/useStudyData';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { SourceType, WorkspaceBackupBundle } from '../models';

export function LibraryPage() {
  const navigate = useNavigate();
  const { data: sources = [] } = useSourcesList();
  const { deleteSource } = useIngestSource();
  const { exportBackup, importMutation } = useWorkspaceBackup();
  const setActiveSourceId = useWorkspaceStore((s) => s.setActiveSourceId);
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const [query, setQuery] = useState('');
  const [semanticMode, setSemanticMode] = useState(true);
  const [filter, setFilter] = useState<'all' | SourceType>('all');

  const semanticQuery = useSemanticSearch(query, semanticMode);
  const semanticHits = semanticQuery.data ?? [];

  const filtered = sources.filter((src) => {
    const matchesType = filter === 'all' || src.source_type === filter;
    const matchesText =
      !query.trim() ||
      src.title.toLowerCase().includes(query.toLowerCase()) ||
      src.subject.toLowerCase().includes(query.toLowerCase());
    return matchesType && matchesText;
  });

  const handleImportFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const bundle = JSON.parse(text) as WorkspaceBackupBundle;
      importMutation.mutate(bundle);
    } catch {
      pushToast('error', 'Could not parse JSON backup file.');
    }
    e.target.value = '';
  };

  return (
    <div className="min-h-screen flex gap-4 p-4 bg-light-surface dark:bg-dark-surface relative overflow-x-clip">
      <div className="pointer-events-none fixed -top-24 right-12 w-96 h-96 rounded-full bg-primary-container/50 dark:bg-primary/15 blur-3xl" aria-hidden="true" />
      <div className="pointer-events-none fixed bottom-0 left-1/3 w-96 h-96 rounded-full bg-accent-container/40 dark:bg-accent/15 blur-3xl" aria-hidden="true" />

      <Sidebar showUploader={false} />

      <div className="flex-1 min-w-0 flex flex-col gap-5 relative z-10">
        <Navbar sectionLabel="Library" titleLabel="Saved Study Library" />

        <main className="flex-1 px-2 flex flex-col gap-6 max-w-6xl w-full mx-auto">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="font-headline text-headline-lg">Saved Study Library</h1>
              <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Search inside lecture concepts using Hybrid Semantic Search or manage portable JSON backups.
              </p>
            </div>

            <div className="flex items-center gap-2.5">
              <Button variant="secondary" onClick={exportBackup}>
                <Download className="w-4 h-4 text-primary" />
                <span>Export JSON Backup</span>
              </Button>
              <label className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border border-light-outline-variant dark:border-dark-outline-variant shadow-sm font-label text-label-lg cursor-pointer hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
                <Upload className="w-4 h-4 text-primary" />
                <span>Import JSON</span>
                <input type="file" accept="application/json,.json" className="sr-only" onChange={handleImportFile} />
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2.5 w-full max-w-xl">
              <label className="relative flex items-center flex-1">
                <Search className="w-4 h-4 text-light-on-surface-variant dark:text-dark-on-surface-variant absolute left-3.5 pointer-events-none" />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={semanticMode ? 'Semantic search across lecture concepts (e.g. split-brain quorum)...' : 'Filter by lecture title or subject...'}
                  className="w-full pl-10 pr-4 py-2 rounded-full bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-md shadow-sm focus:border-primary focus:outline-none"
                />
              </label>
              <button
                type="button"
                onClick={() => setSemanticMode((v) => !v)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full border font-label text-label-md shrink-0 shadow-sm transition-colors ${
                  semanticMode
                    ? 'bg-accent-container text-on-accent-container border-accent/40'
                    : 'bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border-light-outline-variant dark:border-dark-outline-variant'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{semanticMode ? 'Semantic AI' : 'Title Filter'}</span>
              </button>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              {(
                [
                  { id: 'all', label: 'All' },
                  { id: 'youtube', label: 'YouTube' },
                  { id: 'pdf', label: 'PDF' },
                  { id: 'text', label: 'Pasted Text' },
                ] as const
              ).map((pill) => (
                <button
                  key={pill.id}
                  type="button"
                  onClick={() => setFilter(pill.id)}
                  className={`px-4 py-1.5 rounded-full font-label text-label-md border shadow-sm transition-colors ${
                    filter === pill.id
                      ? 'bg-primary text-on-primary border-primary'
                      : 'bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface-variant dark:text-dark-on-surface-variant'
                  }`}
                >
                  {pill.label}
                </button>
              ))}
            </div>
          </div>

          {semanticMode && query.trim().length >= 2 && (
            <section aria-label="Semantic search matches" className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-5 shadow-md flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-accent" />
                  <h2 className="font-title text-title-md">Semantic Concept Matches</h2>
                </div>
                {semanticQuery.isFetching && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
              </div>

              {!semanticQuery.isFetching && semanticHits.length === 0 ? (
                <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                  No matching lecture concepts found for "{query}".
                </p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {semanticHits.map((hit, idx) => (
                    <div
                      key={`${hit.source_id}-${idx}`}
                      className="rounded-lg border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface-container/60 dark:bg-dark-surface-container/60 p-3.5 flex flex-col justify-between gap-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-title text-title-md truncate">{hit.source_title}</span>
                        <span className="px-2 py-0.5 rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm shrink-0">
                          {hit.citation_label}
                        </span>
                      </div>
                      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant line-clamp-2">
                        {hit.snippet}
                      </p>
                      <div className="flex items-center justify-between pt-1">
                        <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                          {hit.search_mode.toUpperCase()} • score {hit.score}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveSourceId(hit.source_id);
                            navigate(ROUTES.WORKSPACE);
                          }}
                          className="font-label text-label-md text-primary hover:underline"
                        >
                          Jump to Lecture →
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {filtered.length === 0 ? (
            <EmptyState
              icon={<Library className="w-6 h-6" />}
              title="No Lectures Found"
              description="Ingest a lecture in Workspace or import a saved JSON backup to populate your library."
            />
          ) : (
            <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 items-stretch">
              {filtered.map((src) => (
                <article
                  key={src.id}
                  className="bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-5 shadow-md hover:shadow-xl hover:-translate-y-0.5 transition-[transform,box-shadow] flex flex-col justify-between gap-4"
                >
                  <div className="flex flex-col gap-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-label text-label-sm uppercase">
                        {src.source_type}
                      </span>
                      <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {new Date(src.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div>
                      <h2 className="font-title text-title-lg">{src.title}</h2>
                      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {src.subject} • {src.chunk_count} indexed blocks
                      </p>
                    </div>
                  </div>
                  <footer className="flex items-center justify-between pt-3 border-t border-light-outline-variant dark:border-dark-outline-variant">
                    <Button
                      onClick={() => {
                        setActiveSourceId(src.id);
                        navigate(ROUTES.WORKSPACE);
                      }}
                      className="px-3.5 py-1.5 text-label-md"
                    >
                      Open Workspace
                    </Button>
                    <button
                      type="button"
                      aria-label={`Delete ${src.title}`}
                      onClick={() => deleteSource.mutate(src.id)}
                      className="inline-flex items-center justify-center w-9 h-9 rounded-full border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-error"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </footer>
                </article>
              ))}
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
