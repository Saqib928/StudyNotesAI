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
    <div className="no-print fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/45 backdrop-blur-sm">
      <div className="w-full max-w-md bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-6 shadow-2xl flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Lock className="w-5 h-5 text-primary" />
            <h2 className="font-headline text-headline-md">
              {mode === 'register' ? 'Save Your Study Account' : 'Sign In to StudyNote AI'}
            </h2>
          </div>
          <button type="button" aria-label="Close modal" onClick={() => setOpen(false)} className="p-1 rounded-full hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          {mode === 'register'
            ? 'Keep your lectures, handwritten notes, and SM-2 flashcard progress linked to a username.'
            : 'Sign in to access saved lectures and merge any current guest study items.'}
        </p>

        <div className="grid grid-cols-2 gap-1 p-1 rounded-full bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant">
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`py-1.5 rounded-full font-label text-label-md transition-colors ${mode === 'register' ? 'bg-primary text-on-primary shadow-sm' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}
          >
            Create Account
          </button>
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`py-1.5 rounded-full font-label text-label-md transition-colors ${mode === 'login' ? 'bg-primary text-on-primary shadow-sm' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}
          >
            Sign In
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="font-label text-label-md">Username</span>
            <input
              type="text"
              required
              minLength={3}
              maxLength={32}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. saqib_ai"
              className="px-3.5 py-2 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-md focus:border-primary focus:outline-none"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-label-md">Password (min 6 chars)</span>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="px-3.5 py-2 rounded-DEFAULT bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant font-body text-body-md focus:border-primary focus:outline-none"
            />
          </label>
          <Button type="submit" disabled={isBusy} className="w-full mt-1">
            {isBusy ? 'Saving...' : mode === 'register' ? 'Save Account & Link Guest Data' : 'Sign In'}
          </Button>
        </form>
      </div>
    </div>
  );
}
