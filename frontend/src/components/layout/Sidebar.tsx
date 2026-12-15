import { BookOpen, FileText, Layers, Library, PenTool, Video, X } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { ROUTES } from '../../config/constants';
import { useSourcesList } from '../../hooks/useSources';
import { useFlashcards } from '../../hooks/useStudyData';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import { SourceUploader } from '../ingestion/SourceUploader';

interface SidebarProps {
  showUploader?: boolean;
}

export function Sidebar({ showUploader = true }: SidebarProps) {
  const { data: sources = [] } = useSourcesList();
  const { dueQuery } = useFlashcards();
  const dueCount = dueQuery.data?.length ?? 0;

  const activeSourceId = useWorkspaceStore((s) => s.activeSourceId);
  const setActiveSourceId = useWorkspaceStore((s) => s.setActiveSourceId);
  const mobileOpen = useWorkspaceStore((s) => s.mobileSidebarOpen);
  const setMobileOpen = useWorkspaceStore((s) => s.setMobileSidebarOpen);

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center justify-between px-3.5 py-2.5 rounded-full font-label text-label-lg transition-colors duration-state-change ${
      isActive
        ? 'bg-primary text-on-primary shadow-md'
        : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container hover:text-light-on-surface dark:hover:text-dark-on-surface'
    }`;

  const railContent = (
    <div className="flex flex-col justify-between h-full">
      <div className="p-4 flex flex-col gap-5 overflow-y-auto">
        <div className="flex items-center justify-between px-1 pt-1">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-DEFAULT bg-primary text-on-primary shadow-md flex items-center justify-center shrink-0">
              <BookOpen className="w-5 h-5" />
            </div>
            <div className="flex flex-col">
              <span className="font-headline text-title-md">StudyNote AI</span>
              <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Adaptive Study Studio
              </span>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-full hover:bg-light-surface-container dark:hover:bg-dark-surface-container"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav aria-label="Primary" className="flex flex-col gap-1.5">
          <NavLink to={ROUTES.WORKSPACE} end className={navLinkClass} onClick={() => setMobileOpen(false)}>
            <span className="flex items-center gap-2.5">
              <PenTool className="w-4 h-4" />
              <span>Workspace</span>
            </span>
          </NavLink>
          <NavLink to={ROUTES.LIBRARY} className={navLinkClass} onClick={() => setMobileOpen(false)}>
            <span className="flex items-center gap-2.5">
              <Library className="w-4 h-4" />
              <span>Library</span>
            </span>
          </NavLink>
          <NavLink to={ROUTES.REVIEW} className={navLinkClass} onClick={() => setMobileOpen(false)}>
            <span className="flex items-center gap-2.5">
              <Layers className="w-4 h-4" />
              <span>Review Due</span>
            </span>
            <span className="inline-flex items-center justify-center px-2.5 py-0.5 rounded-full bg-accent-container text-on-accent-container font-label text-label-sm tabular-nums">
              {dueCount}
            </span>
          </NavLink>
        </nav>

        {showUploader && <SourceUploader />}

        <section className="flex flex-col gap-2">
          <div className="flex items-center justify-between px-1">
            <h2 className="font-label text-label-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
              My Lectures
            </h2>
            <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant tabular-nums">
              {sources.length}
            </span>
          </div>

          <div className="flex flex-col gap-2">
            {sources.slice(0, 6).map((src) => {
              const isSelected = src.id === activeSourceId;
              return (
                <button
                  key={src.id}
                  type="button"
                  onClick={() => {
                    setActiveSourceId(src.id);
                    setMobileOpen(false);
                  }}
                  className={`text-left rounded-md p-3 shadow-sm flex items-start gap-2.5 border transition-colors ${
                    isSelected
                      ? 'bg-primary-container/60 dark:bg-dark-surface-container border-primary'
                      : 'bg-light-surface-container-low/75 dark:bg-dark-surface-container-low/75 border-light-outline-variant dark:border-dark-outline-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container'
                  }`}
                >
                  {src.source_type === 'youtube' ? (
                    <Video className={`w-4 h-4 shrink-0 mt-0.5 ${isSelected ? 'text-primary' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`} />
                  ) : (
                    <FileText className={`w-4 h-4 shrink-0 mt-0.5 ${isSelected ? 'text-primary' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`} />
                  )}
                  <div className="flex flex-col min-w-0">
                    <span className="font-title text-title-md truncate">{src.title}</span>
                    <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant truncate">
                      {src.duration_or_pages || src.source_type} • {src.chunk_count} blocks
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      </div>

      <div className="p-4 border-t border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-between">
        <span className="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          Redis + Chroma Ready
        </span>
        <span className="inline-block w-2.5 h-2.5 rounded-full bg-quota-healthy shadow-sm" aria-label="Active" />
      </div>
    </div>
  );

  return (
    <>
      <aside className="no-print hidden lg:flex w-[280px] shrink-0 bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl shadow-lg flex-col min-h-[calc(100vh-2rem)] relative z-10">
        {railContent}
      </aside>

      {mobileOpen && (
        <div className="no-print fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-[290px] max-w-[85vw] bg-light-surface-container-low dark:bg-dark-surface-container-low border-r border-light-outline-variant dark:border-dark-outline-variant h-full shadow-2xl z-10">
            {railContent}
          </aside>
        </div>
      )}
    </>
  );
}
