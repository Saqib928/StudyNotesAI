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
    `flex items-center justify-between px-2.5 py-2 rounded-DEFAULT font-label text-label-lg transition-colors duration-state-change ${
      isActive
        ? 'bg-light-surface-container-high/85 dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface font-semibold'
        : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container-high/50 dark:hover:bg-dark-surface-container hover:text-light-on-surface dark:hover:text-dark-on-surface'
    }`;

  const railContent = (
    <div className="flex flex-col justify-between h-full">
      <div className="p-3.5 flex flex-col gap-5 overflow-y-auto">
        <div className="flex items-center justify-between px-1 pt-0.5">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-DEFAULT bg-light-on-surface dark:bg-dark-on-surface text-light-surface-container-low dark:text-dark-surface flex items-center justify-center shrink-0">
              <BookOpen className="w-4 h-4" />
            </div>
            <div className="flex flex-col leading-tight">
              <span className="font-headline text-[17px] font-medium tracking-tight text-light-on-surface dark:text-dark-on-surface">
                StudyNote
              </span>
              <span className="font-body text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Personal Study Studio
              </span>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-DEFAULT hover:bg-light-surface-container-high dark:hover:bg-dark-surface-container"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav aria-label="Primary" className="flex flex-col gap-0.5">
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
            <span
              className={`inline-flex items-center justify-center min-w-[22px] px-1.5 py-0.5 rounded-full font-mono text-[11px] tabular-nums ${
                dueCount > 0
                  ? 'bg-accent-container text-on-accent-container'
                  : 'bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant dark:text-dark-on-surface-variant'
              }`}
            >
              {dueCount}
            </span>
          </NavLink>
        </nav>

        {showUploader && <SourceUploader />}

        <section className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between px-1">
            <h2 className="font-label text-label-sm uppercase tracking-wider text-light-on-surface-variant dark:text-dark-on-surface-variant">
              Recent Lectures
            </h2>
            <span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant tabular-nums">
              {sources.length}
            </span>
          </div>

          {sources.length === 0 ? (
            <p className="px-2 py-3 font-body text-[12px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80 italic">
              No lectures added yet.
            </p>
          ) : (
            <div className="flex flex-col gap-1">
              {sources.slice(0, 7).map((src) => {
                const isSelected = src.id === activeSourceId;
                return (
                  <button
                    key={src.id}
                    type="button"
                    onClick={() => {
                      setActiveSourceId(src.id);
                      setMobileOpen(false);
                    }}
                    className={`text-left rounded-DEFAULT px-2.5 py-2 flex items-start gap-2.5 transition-colors duration-state-change ${
                      isSelected
                        ? 'bg-primary-container/80 dark:bg-primary/20 text-on-primary-container dark:text-dark-on-surface border border-primary/20'
                        : 'border border-transparent hover:bg-light-surface-container-high/55 dark:hover:bg-dark-surface-container text-light-on-surface dark:text-dark-on-surface'
                    }`}
                  >
                    {src.source_type === 'youtube' ? (
                      <Video className={`w-3.5 h-3.5 shrink-0 mt-0.5 ${isSelected ? 'text-primary' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`} />
                    ) : (
                      <FileText className={`w-3.5 h-3.5 shrink-0 mt-0.5 ${isSelected ? 'text-primary' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`} />
                    )}
                    <div className="flex flex-col min-w-0">
                      <span className="font-body text-body-sm font-medium truncate">{src.title}</span>
                      <span className="font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant truncate">
                        {src.duration_or_pages || src.source_type} · {src.chunk_count} sections
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      </div>

      <div className="px-4 py-3 border-t border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-between text-light-on-surface-variant dark:text-dark-on-surface-variant">
        <span className="font-body text-[11.5px]">Grounded in your sources</span>
        <span className="inline-block w-1.5 h-1.5 rounded-full bg-quota-healthy" aria-hidden="true" />
      </div>
    </div>
  );

  return (
    <>
      <aside className="no-print hidden lg:flex w-[272px] shrink-0 bg-light-surface-container/65 dark:bg-dark-surface-container-low border-r border-light-outline-variant dark:border-dark-outline-variant flex-col h-screen sticky top-0 z-10">
        {railContent}
      </aside>

      {mobileOpen && (
        <div className="no-print fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-black/40 backdrop-blur-[2px]" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-[285px] max-w-[85vw] bg-light-surface dark:bg-dark-surface-container-low border-r border-light-outline-variant dark:border-dark-outline-variant h-full shadow-elevated z-10">
            {railContent}
          </aside>
        </div>
      )}
    </>
  );
}
