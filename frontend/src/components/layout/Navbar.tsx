import { ChevronRight, LogOut, Menu, Moon, Sun } from 'lucide-react';
import { useAuthActions } from '../../hooks/useAuth';
import { useAuthStore } from '../../store/useAuthStore';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';
import { QuotaProgressBar } from '../common/QuotaProgressBar';

interface NavbarProps {
  sectionLabel: string;
  titleLabel: string;
}

export function Navbar({ sectionLabel, titleLabel }: NavbarProps) {
  const profile = useAuthStore((s) => s.profile);
  const theme = useAuthStore((s) => s.theme);
  const toggleTheme = useAuthStore((s) => s.toggleTheme);
  const setAuthModalOpen = useWorkspaceStore((s) => s.setAuthModalOpen);
  const setMobileSidebarOpen = useWorkspaceStore((s) => s.setMobileSidebarOpen);
  const { logout } = useAuthActions();

  return (
    <header className="no-print h-14 bg-light-surface-container-low/85 dark:bg-dark-surface-container-low/85 backdrop-blur-xl border border-light-outline-variant dark:border-dark-outline-variant rounded-xl shadow-md px-4 lg:px-5 flex items-center justify-between sticky top-4 z-20 gap-3">
      <div className="flex items-center gap-2 min-w-0">
        <button
          type="button"
          aria-label="Open navigation menu"
          onClick={() => setMobileSidebarOpen(true)}
          className="lg:hidden p-1.5 rounded-full hover:bg-light-surface-container dark:hover:bg-dark-surface-container"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="hidden sm:flex items-center gap-2 text-light-on-surface-variant dark:text-dark-on-surface-variant truncate">
          <span className="font-label text-label-md">{sectionLabel}</span>
          <ChevronRight className="w-4 h-4 shrink-0" />
          <span className="font-label text-label-md text-light-on-surface dark:text-dark-on-surface truncate">
            {titleLabel}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        <QuotaProgressBar />

        <div className="hidden sm:block h-4 w-px bg-light-outline-variant dark:bg-dark-outline-variant" />

        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Toggle dark and light theme"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface hover:bg-light-surface-container-high dark:hover:bg-dark-surface-container-high transition-colors"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          <span className="hidden md:inline font-label text-label-md">{theme === 'dark' ? 'Light' : 'Dark'}</span>
        </button>

        <div className="flex items-center gap-2">
          <span className="hidden md:inline px-3 py-1 rounded-full bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant dark:text-dark-on-surface-variant font-mono text-mono-sm">
            {profile?.display_label || 'Guest'}
          </span>
          {profile?.is_guest !== false ? (
            <Button onClick={() => setAuthModalOpen(true)} className="px-3.5 py-1.5 text-label-md shrink-0">
              Save Account
            </Button>
          ) : (
            <Button variant="secondary" onClick={logout} className="px-3 py-1.5 text-label-md shrink-0">
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
