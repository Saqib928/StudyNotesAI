import { ChevronRight, LogOut, Menu, Moon, Sun, User } from 'lucide-react';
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
    <header className="no-print h-14 bg-light-surface/90 dark:bg-dark-surface/90 backdrop-blur-md border-b border-light-outline-variant dark:border-dark-outline-variant px-4 lg:px-7 flex items-center justify-between sticky top-0 z-20 gap-3">
      <div className="flex items-center gap-2 min-w-0">
        <button
          type="button"
          aria-label="Open navigation menu"
          onClick={() => setMobileSidebarOpen(true)}
          className="lg:hidden p-1.5 rounded-DEFAULT hover:bg-light-surface-container dark:hover:bg-dark-surface-container"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="hidden sm:flex items-center gap-1.5 text-light-on-surface-variant dark:text-dark-on-surface-variant truncate">
          <span className="font-label text-label-lg">{sectionLabel}</span>
          <ChevronRight className="w-3.5 h-3.5 shrink-0 opacity-60" />
          <span className="font-label text-label-lg text-light-on-surface dark:text-dark-on-surface font-medium truncate">
            {titleLabel}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-2.5">
        <QuotaProgressBar />

        <div className="hidden sm:block h-4 w-px bg-light-outline-variant dark:border-dark-outline-variant" />

        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Toggle dark and light theme"
          title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          className="inline-flex items-center justify-center w-8 h-8 rounded-DEFAULT text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container hover:text-light-on-surface dark:hover:text-dark-on-surface transition-colors"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        <div className="flex items-center gap-2">
          <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-DEFAULT text-light-on-surface-variant dark:text-dark-on-surface-variant font-label text-label-md">
            <User className="w-3.5 h-3.5 opacity-70" />
            {profile?.display_label || 'Guest'}
          </span>
          {profile?.is_guest !== false ? (
            <Button onClick={() => setAuthModalOpen(true)} className="px-3 py-1.5 text-label-md shrink-0">
              Sign In
            </Button>
          ) : (
            <Button variant="secondary" onClick={logout} className="px-2.5 py-1.5 text-label-md shrink-0">
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
