import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';
import { Button } from './Button';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = { hasError: false, message: '' };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected rendering error.' };
  }

  public componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI ErrorBoundary caught:', error, info);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center p-6 bg-light-surface dark:bg-dark-surface">
          <div className="max-w-md w-full bg-light-surface-container-low dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant rounded-xl p-6 shadow-xl flex flex-col items-center text-center gap-4">
            <AlertTriangle className="w-10 h-10 text-error" />
            <h2 className="font-headline text-headline-md">Something went wrong</h2>
            <p className="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {this.state.message}
            </p>
            <Button onClick={() => window.location.reload()}>
              <RotateCcw className="w-4 h-4" />
              Reload Studio
            </Button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
