import { BookOpen, Layers, MessageSquare, PenTool } from 'lucide-react';
import { DoubtChat } from '../components/chat/DoubtChat';
import { EmptyState } from '../components/common/EmptyState';
import { FlashcardDeck } from '../components/flashcards/FlashcardDeck';
import { Navbar } from '../components/layout/Navbar';
import { Sidebar } from '../components/layout/Sidebar';
import { NotebookSheet } from '../components/notes/NotebookSheet';
import { useSourcesList } from '../hooks/useSources';
import { useWorkspaceStore, type WorkspaceTab } from '../store/useWorkspaceStore';

export function WorkspacePage() {
  const { data: sources = [] } = useSourcesList();
  const activeSourceId = useWorkspaceStore((s) => s.activeSourceId);
  const activeTab = useWorkspaceStore((s) => s.activeTab);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);

  const activeSource = sources.find((s) => s.id === activeSourceId) || sources[0] || null;

  const tabs: { id: WorkspaceTab; label: string; icon: JSX.Element }[] = [
    { id: 'notes', label: 'Handwritten Notes', icon: <PenTool className="w-4 h-4" /> },
    { id: 'chat', label: 'Doubt Solver', icon: <MessageSquare className="w-4 h-4" /> },
    { id: 'flashcards', label: 'Flashcards', icon: <Layers className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen flex gap-4 p-4 bg-light-surface dark:bg-dark-surface relative overflow-x-clip">
      <div className="no-print pointer-events-none fixed -top-24 right-12 w-96 h-96 rounded-full bg-primary-container/50 dark:bg-primary/15 blur-3xl" aria-hidden="true" />
      <div className="no-print pointer-events-none fixed bottom-0 left-1/3 w-96 h-96 rounded-full bg-accent-container/40 dark:bg-accent/15 blur-3xl" aria-hidden="true" />

      <Sidebar showUploader />

      <div className="flex-1 min-w-0 flex flex-col gap-5 relative z-10">
        <Navbar sectionLabel="Workspace" titleLabel={activeSource?.title || 'Ready to Study'} />

        <main className="flex-1 px-1 sm:px-2 flex flex-col gap-5">
          {!activeSource ? (
            <EmptyState
              icon={<BookOpen className="w-6 h-6" />}
              title="Add Your First Lecture"
              description="Paste a YouTube lecture URL, upload a lecture PDF, or paste raw study notes from the left panel to generate handwritten notes, grounded Q&A, and SM-2 flashcards."
            />
          ) : (
            <>
              <div className="no-print">
                <div
                  role="tablist"
                  aria-label="Workspace tools"
                  className="inline-flex items-center p-1 rounded-full bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 border border-light-outline-variant dark:border-dark-outline-variant gap-1 shadow-sm flex-wrap"
                >
                  {tabs.map((tab) => (
                    <button
                      key={tab.id}
                      role="tab"
                      type="button"
                      aria-selected={activeTab === tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-full font-label text-label-lg transition-colors ${
                        activeTab === tab.id
                          ? 'bg-primary text-on-primary shadow-sm'
                          : 'text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
                      }`}
                    >
                      {tab.icon}
                      <span>{tab.label}</span>
                    </button>
                  ))}
                </div>
              </div>

              {activeTab === 'notes' && <NotebookSheet source={activeSource} />}
              {activeTab === 'chat' && <DoubtChat source={activeSource} />}
              {activeTab === 'flashcards' && <FlashcardDeck sourceId={activeSource.id} />}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
