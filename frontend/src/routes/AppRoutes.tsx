import { Navigate, Route, Routes } from 'react-router-dom';
import { ROUTES } from '../config/constants';
import { LibraryPage } from '../pages/LibraryPage';
import { ReviewPage } from '../pages/ReviewPage';
import { WorkspacePage } from '../pages/WorkspacePage';

export function AppRoutes() {
  return (
    <Routes>
      <Route path={ROUTES.WORKSPACE} element={<WorkspacePage />} />
      <Route path={ROUTES.LIBRARY} element={<LibraryPage />} />
      <Route path={ROUTES.REVIEW} element={<ReviewPage />} />
      <Route path="*" element={<Navigate to={ROUTES.WORKSPACE} replace />} />
    </Routes>
  );
}
