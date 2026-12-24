import { useState, type FormEvent } from 'react';
import { Lock, X } from 'lucide-react';
import { useAuthActions } from '../../hooks/useAuth';
import { useWorkspaceStore } from '../../store/useWorkspaceStore';
import { Button } from '../common/Button';

export function AuthModal() {
  const open = useWorkspaceStore((s) => s.authModalOpen);
  const setOpen = useWorkspaceStore((s) => s.setAuthModalOpen);
  const { loginMutation, registerMutation } = useAuthActions();

  const [mode, setMode] = useState<'register' | 'login'>('register');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');

  if (!open) return null;

  const isBusy = loginMutation.isPending || registerMutation.isPending;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim() || password.length < 6) return;
    if (mode === 'register') {
      registerMutation.mutate({ username: username.trim(), password });
    } else {
      loginMutation.mutate({ username: username.trim(), password });
    }
  };

  return (
    <div className="no-print fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/45 backdrop-blur-[2px]">
      <div className="animate-fade-in w-full max-w-md bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-lg p-6 shadow-elevated flex flex-col gap-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2 text-primary">
              <Lock className="w-4 h-4" />
              <span className="font-label text-label-sm uppercase tracking-wider">Study Account</span>
            </div>
            <h2 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
              {mode === 'register' ? 'Keep your notes across devices' : 'Welcome back'}
            </h2>
          </div>
          <button
            type="button"
            aria-label="Close modal"
            onClick={() => setOpen(false)}
            className="p-1.5 rounded-DEFAULT text-light-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant leading-relaxed">
          {mode === 'register'
            ? 'Save your lectures, generated study sheets, and spaced-repetition progress to a personal login.'
            : 'Sign in to resume your saved lectures and merge any current guest work.'}
        </p>

        <div className="grid grid-cols-2 gap-0.5 p-0.5 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container">
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`py-1.5 rounded-sm font-label text-label-md transition-all ${
              mode === 'register'
                ? 'bg-light-surface-container-low dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface shadow-subtle'
                : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'
            }`}
          >
            Create Account
          </button>
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`py-1.5 rounded-sm font-label text-label-md transition-all ${
              mode === 'login'
                ? 'bg-light-surface-container-low dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface shadow-subtle'
                : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'
            }`}
          >
            Sign In
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <label className="flex flex-col gap-1.5">
            <span className="font-label text-label-md">Username</span>
            <input
              type="text"
              required
              minLength={3}
              maxLength={32}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. aarav_cs"
              className="px-3 py-2 rounded-DEFAULT bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-md focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="font-label text-label-md">Password</span>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 6 characters"
              className="px-3 py-2 rounded-DEFAULT bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-md focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
            />
          </label>
          <Button type="submit" disabled={isBusy} className="w-full mt-1 py-2.5">
            {isBusy ? 'Saving...' : mode === 'register' ? 'Create Account & Save Work' : 'Sign In'}
          </Button>
        </form>
      </div>
    </div>
  );
}
