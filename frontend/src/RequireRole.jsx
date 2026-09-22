import { Navigate } from "react-router-dom";
import { getToken, getUser } from "./api";

// Keeps signed-out visitors (and the wrong kind of user) away from a page.
function RequireRole({ role, children }) {
  const user = getUser();

  if (!getToken() || !user || user.role !== role) {
    return (
      <Navigate
        to={role === "employee" ? "/employee-login" : "/customer-login"}
        replace
      />
    );
  }

  return children;
}

export default RequireRole;
