import { useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { getAuthUser, isAuthenticated, setAuthUser } from '@/lib/auth';
import { useProfile } from '@/hooks/use-profile';

interface RouteGuardProps {
  children: React.ReactNode;
}

export function ProtectedRoute({ children }: RouteGuardProps) {
  const location = useLocation();
  const authenticated = isAuthenticated();
  const authUser = getAuthUser<{ isNewUser?: boolean; isAdmin?: boolean }>();
  const { data: profile, isLoading: isProfileLoading } = useProfile(authenticated);
  const isAdmin = Boolean(authUser?.isAdmin || profile?.isAdmin);

  useEffect(() => {
    if (!profile || !authUser || authUser.isAdmin === Boolean(profile.isAdmin)) return;
    setAuthUser({ ...authUser, isAdmin: Boolean(profile.isAdmin), isNewUser: profile.isAdmin ? false : authUser.isNewUser });
  }, [authUser, profile]);

  if (!authenticated) {
    return <Navigate to="/auth" replace state={{ from: location.pathname }} />;
  }

  if (isProfileLoading && authUser?.isAdmin === undefined) {
    return null;
  }

  if (isAdmin && !location.pathname.startsWith('/admin')) {
    return <Navigate to="/admin" replace />;
  }

  if (!isAdmin && authUser?.isNewUser && location.pathname !== '/onboarding') {
    return <Navigate to="/onboarding" replace />;
  }

  if (!isAdmin && location.pathname.startsWith('/admin')) {
    return <Navigate to="/chat" replace />;
  }

  return <>{children}</>;
}

export function PublicOnlyRoute({ children }: RouteGuardProps) {
  if (isAuthenticated()) {
    const authUser = getAuthUser<{ isAdmin?: boolean }>();
    return <Navigate to={authUser?.isAdmin ? '/admin' : '/chat'} replace />;
  }

  return <>{children}</>;
}
