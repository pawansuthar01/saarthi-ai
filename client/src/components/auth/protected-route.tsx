import { Navigate, useLocation } from 'react-router-dom';
import { getAuthUser, isAuthenticated } from '@/lib/auth';

interface RouteGuardProps {
  children: React.ReactNode;
}

export function ProtectedRoute({ children }: RouteGuardProps) {
  const location = useLocation();
  const authUser = getAuthUser<{ isNewUser?: boolean }>();

  if (!isAuthenticated()) {
    return <Navigate to="/auth" replace state={{ from: location.pathname }} />;
  }

  if (authUser?.isNewUser && location.pathname !== '/onboarding') {
    return <Navigate to="/onboarding" replace />;
  }

  return <>{children}</>;
}

export function PublicOnlyRoute({ children }: RouteGuardProps) {
  if (isAuthenticated()) {
    return <Navigate to="/chat" replace />;
  }

  return <>{children}</>;
}
