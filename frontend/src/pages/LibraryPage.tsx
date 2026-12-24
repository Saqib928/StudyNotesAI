import { useState, type ChangeEvent } from 'react';
import { ArrowUpRight, Download, Library, Loader2, Search, Sparkles, Trash2, Upload } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';
import { Navbar } from '../components/layout/Navbar';
import { Sidebar } from '../components/layout/Sidebar';
import { ROUTES } from '../config/constants';
import { useIngestSource, useSemanticSearch, useSourcesList } from '../hooks/useSources';
import { useWorkspaceBackup } from '../hooks/useStudyData';
import type { SourceType, WorkspaceBackupBundle } from '../models';
import { useWorkspaceStore } from '../store/useWorkspaceStore';

const FILTER_PILLS: readonly { id: 'all' | SourceType; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'youtube', label: 'YouTube' },
  { id: 'pdf', label: 'PDF' },
  { id: 'text', label: 'Text' },
];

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
    <div className="min-h-screen flex bg-light-surface dark:bg-dark-surface">
      <Sidebar showUploader={false} />

      <div className="flex-1 min-w-0 flex flex-col">
        <Navbar sectionLabel="Library" titleLabel="Saved Lectures" />

        <main className="flex-1 px-4 sm:px-8 lg:px-10 py-8 flex flex-col gap-7 max-w-6xl w-full mx-auto">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="flex flex-col gap-1">
              <h1 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
                Study Library
              </h1>
              <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Search inside your lecture concepts or back up everything as a portable JSON file.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <Button variant="secondary" onClick={exportBackup} className="py-1.5">
                <Download className="w-3.5 h-3.5" />
                <span>Export</span>
              </Button>
              <label className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant shadow-subtle font-label text-label-lg cursor-pointer hover:bg-light-surface-container dark:hover:bg-dark-surface-container transition-colors">
                <Upload className="w-3.5 h-3.5" />
                <span>Import JSON</span>
                <input type="file" accept="application/json,.json" className="sr-only" onChange={handleImportFile} />
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 w-full max-w-lg">
              <label className="relative flex items-center flex-1">
                <Search className="w-4 h-4 text-light-on-surface-variant dark:text-dark-on-surface-variant absolute left-3 pointer-events-none" />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={semanticMode ? 'Search concepts across lectures...' : 'Filter by title or subject...'}
                  className="w-full pl-9 pr-3 py-2 rounded-DEFAULT bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-sm shadow-subtle focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
                />
              </label>
              <button
                type="button"
                onClick={() => setSemanticMode((v) => !v)}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-DEFAULT border font-label text-label-md shrink-0 transition-colors ${
                  semanticMode
                    ? 'bg-primary-container text-on-primary-container dark:bg-primary/20 dark:text-dark-on-surface border-primary/30'
                    : 'bg-light-surface-container-low dark:bg-dark-surface-container-low border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface-variant dark:text-dark-on-surface-variant'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{semanticMode ? 'Concept' : 'Title'}</span>
              </button>
            </div>

            <div className="inline-flex items-center p-0.5 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant">
              {FILTER_PILLS.map((pill) => (
                <button
                  key={pill.id}
                  type="button"
                  onClick={() => setFilter(pill.id)}
                  className={`px-3 py-1 rounded-sm font-label text-label-md transition-all ${
                    filter === pill.id
                      ? 'bg-light-surface-container-low dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface shadow-subtle font-medium'
                      : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
                  }`}
                >
                  {pill.label}
                </button>
              ))}
            </div>
          </div>

          {semanticMode && query.trim().length >= 2 && (
            <section
              aria-label="Semantic search matches"
              className="animate-fade-in bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-5 flex flex-col gap-3.5 shadow-subtle"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-primary" />
                  <h2 className="font-title text-title-md">Concept Matches</h2>
                </div>
                {semanticQuery.isFetching && <Loader2 className="w-4 h-4 animate-spin text-primary" />}
              </div>

              {!semanticQuery.isFetching && semanticHits.length === 0 ? (
                <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                  No matching lecture concepts found for “{query}”.
                </p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {semanticHits.map((hit, idx) => (
                    <div
                      key={`${hit.source_id}-${idx}`}
                      className="rounded-DEFAULT border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface p-3.5 flex flex-col justify-between gap-2.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-title text-title-md truncate">{hit.source_title}</span>
                        <span className="px-2 py-0.5 rounded-sm bg-light-surface-container-high/80 dark:bg-dark-surface-container-high font-mono text-[11px] shrink-0">
                          {hit.citation_label}
                        </span>
                      </div>
                      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant line-clamp-2">
                        {hit.snippet}
                      </p>
                      <div className="flex items-center justify-between pt-1">
                        <span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
                          {hit.search_mode} · {hit.score}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveSourceId(hit.source_id);
                            navigate(ROUTES.WORKSPACE);
                          }}
                          className="inline-flex items-center gap-1 font-label text-label-md text-primary hover:underline"
                        >
                          <span>Open</span>
                          <ArrowUpRight className="w-3.5 h-3.5" />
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
              icon={<Library className="w-5 h-5" />}
              title="No lectures here yet"
              description="Add a lecture in Workspace or import a saved JSON backup to build your library."
            />
          ) : (
            <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 items-stretch">
              {filtered.map((src) => (
                <article
                  key={src.id}
                  className="bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-5 shadow-subtle hover:border-light-outline/60 dark:hover:border-dark-outline transition-colors flex flex-col justify-between gap-5"
                >
                  <div className="flex flex-col gap-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="px-2 py-0.5 rounded-sm bg-light-surface-container dark:bg-dark-surface-container font-mono text-[10.5px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {src.source_type}
                      </span>
                      <span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {new Date(src.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <h2 className="font-headline text-[20px] leading-snug text-light-on-surface dark:text-dark-on-surface">
                        {src.title}
                      </h2>
                      <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                        {src.subject} · {src.chunk_count} sections
                      </p>
                    </div>
                  </div>

                  <footer className="flex items-center justify-between pt-3 border-t border-light-outline-variant/80 dark:border-dark-outline-variant">
                    <button
                      type="button"
                      onClick={() => {
                        setActiveSourceId(src.id);
                        navigate(ROUTES.WORKSPACE);
                      }}
                      className="inline-flex items-center gap-1 font-label text-label-lg text-primary dark:text-dark-on-surface font-medium hover:underline underline-offset-4"
                    >
                      <span>Open in Workspace</span>
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete ${src.title}`}
                      onClick={() => deleteSource.mutate(src.id)}
                      className="inline-flex items-center justify-center w-8 h-8 rounded-DEFAULT text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-error-container hover:text-error transition-colors"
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
