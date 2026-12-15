import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthModal } from './components/layout/AuthModal';
import { ToastViewport } from './components/common/ToastViewport';
import { ROUTES } from './config/constants';
import { useHydrateSession } from './hooks/useAuth';
import { LibraryPage } from './pages/LibraryPage';
import { ReviewPage } from './pages/ReviewPage';
import { WorkspacePage } from './pages/WorkspacePage';

export function App() {
  useHydrateSession();

  return (
    <BrowserRouter>
      <Routes>
        <Route path={ROUTES.WORKSPACE} element={<WorkspacePage />} />
        <Route path={ROUTES.LIBRARY} element={<LibraryPage />} />
        <Route path={ROUTES.REVIEW} element={<ReviewPage />} />
        <Route path="*" element={<Navigate to={ROUTES.WORKSPACE} replace />} />
      </Routes>
      <AuthModal />
      <ToastViewport />
    </BrowserRouter>
  );
}

export default App;
