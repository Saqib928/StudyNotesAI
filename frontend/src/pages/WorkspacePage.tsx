import { ArrowLeft, Layers, MessageSquare, PenTool } from 'lucide-react';
import { DoubtChat } from '../components/chat/DoubtChat';
import { FlashcardDeck } from '../components/flashcards/FlashcardDeck';
import { Navbar } from '../components/layout/Navbar';
import { Sidebar } from '../components/layout/Sidebar';
import { NotebookSheet } from '../components/notes/NotebookSheet';
import { useSourcesList } from '../hooks/useSources';
import { useWorkspaceStore, type WorkspaceTab } from '../store/useWorkspaceStore';

const WORKSPACE_TABS: { id: WorkspaceTab; label: string; icon: typeof PenTool }[] = [
  { id: 'notes', label: 'Study Notes', icon: PenTool },
  { id: 'chat', label: 'Doubt Solver', icon: MessageSquare },
  { id: 'flashcards', label: 'Flashcards', icon: Layers },
];

const QUICK_STEPS = [
  {
    step: '01',
    title: 'Add a lecture source',
    description: 'Paste a YouTube link, drop a PDF slide deck, or paste raw lecture text in the left sidebar.',
  },
  {
    step: '02',
    title: 'Review structured notes',
    description: 'Generate clean A4-ready handwritten sheets with highlighted exam terms and linked timestamps.',
  },
  {
    step: '03',
    title: 'Ask doubts & lock it in',
    description: 'Ask grounded questions with exact citations, then drill active-recall SM-2 flashcards.',
  },
];

export function WorkspacePage() {
  const { data: sources = [] } = useSourcesList();
  const activeSourceId = useWorkspaceStore((s) => s.activeSourceId);
  const activeTab = useWorkspaceStore((s) => s.activeTab);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);

  const activeSource = sources.find((s) => s.id === activeSourceId) || sources[0] || null;

  return (
    <div className="min-h-screen flex bg-light-surface dark:bg-dark-surface">
      <Sidebar showUploader />

      <div className="flex-1 min-w-0 flex flex-col">
        <Navbar sectionLabel="Workspace" titleLabel={activeSource?.title || 'Getting Started'} />

        <main className="flex-1 px-4 sm:px-8 lg:px-10 py-6 max-w-6xl w-full mx-auto flex flex-col gap-6">
          {!activeSource ? (
            <section className="animate-fade-in max-w-2xl mx-auto my-8 sm:my-14 flex flex-col gap-8">
              <div className="flex flex-col gap-3">
                <span className="font-mono text-mono-sm uppercase tracking-widest text-primary">
                  Welcome to StudyNote
                </span>
                <h1 className="font-headline text-[36px] sm:text-[42px] leading-[1.12] tracking-tight text-light-on-surface dark:text-dark-on-surface">
                  Turn dense lectures into calm, exam-ready notes.
                </h1>
                <p className="font-body text-[15px] leading-relaxed text-light-on-surface-variant dark:text-dark-on-surface-variant max-w-xl">
                  Built for focused revision — every summary, answer, and flashcard stays grounded in the exact
                  materials you upload.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-light-outline-variant dark:border-dark-outline-variant">
                {QUICK_STEPS.map((item) => (
                  <div key={item.step} className="pt-4 flex flex-col gap-1.5">
                    <span className="font-mono text-mono-sm text-accent">{item.step}</span>
                    <h2 className="font-title text-title-md text-light-on-surface dark:text-dark-on-surface">
                      {item.title}
                    </h2>
                    <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                ))}
              </div>

              <p className="hidden lg:inline-flex items-center gap-2 font-label text-label-lg text-light-on-surface-variant dark:text-dark-on-surface-variant">
                <ArrowLeft className="w-4 h-4 text-primary" />
                <span>Start by adding a YouTube URL, PDF, or text in the sidebar</span>
              </p>
            </section>
          ) : (
            <>
              <div className="no-print border-b border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-between gap-4 overflow-x-auto">
                <div role="tablist" aria-label="Workspace tools" className="flex items-center gap-6">
                  {WORKSPACE_TABS.map(({ id, label, icon: Icon }) => {
                    const isActive = activeTab === id;
                    return (
                      <button
                        key={id}
                        role="tab"
                        type="button"
                        aria-selected={isActive}
                        onClick={() => setActiveTab(id)}
                        className={`inline-flex items-center gap-2 pb-3 -mb-px border-b-2 font-label text-label-lg whitespace-nowrap transition-colors duration-state-change ${
                          isActive
                            ? 'border-primary text-light-on-surface dark:text-dark-on-surface font-semibold'
                            : 'border-transparent text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface'
                        }`}
                      >
                        <Icon className="w-4 h-4" />
                        <span>{label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="animate-fade-in">
                {activeTab === 'notes' && <NotebookSheet source={activeSource} />}
                {activeTab === 'chat' && <DoubtChat source={activeSource} />}
                {activeTab === 'flashcards' && <FlashcardDeck sourceId={activeSource.id} />}
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
