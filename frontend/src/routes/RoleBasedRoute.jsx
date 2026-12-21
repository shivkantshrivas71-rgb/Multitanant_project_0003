import { Navigate, useLocation } from "react-router-dom";
import Loader from "../components/common/Loader";
import { useAuth } from "../hooks/useAuth";
import { getDashboardPathByRole, hasAllowedRole } from "../utils/helpers";

export default function RoleBasedRoute({ allowedRoles = [], children }) {
  const { user, isAuthenticated, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return <Loader label="Checking permissions..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (!hasAllowedRole(user, allowedRoles)) {
    return (
      <Navigate
        to={getDashboardPathByRole(user?.role)}
        replace
        state={{
          accessDenied: true,
          attemptedPath: location.pathname,
        }}
      />
    );
  }

  return children;
}
