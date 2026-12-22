import { BrowserRouter } from 'react-router-dom';
import { ToastViewport } from './components/common/ToastViewport';
import { AuthModal } from './components/layout/AuthModal';
import { useHydrateSession } from './hooks/useAuth';
import { AppRoutes } from './routes/AppRoutes';

export function App() {
  useHydrateSession();

  return (
    <BrowserRouter>
      <AppRoutes />
      <AuthModal />
      <ToastViewport />
    </BrowserRouter>
  );
}

export default App;
