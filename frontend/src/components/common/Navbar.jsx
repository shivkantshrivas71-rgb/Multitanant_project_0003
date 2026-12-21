import { useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import { formatRoleLabel } from "../../utils/helpers";
import Button from "./Button";

export default function Navbar({ title }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <header className="navbar">
      <h1 className="navbar-title">{title}</h1>
      <div className="navbar-right">
        <span className="role-pill">{formatRoleLabel(user?.role)}</span>
        <span style={{ fontSize: "0.9rem", color: "#475569" }}>
          {user?.full_name}
        </span>
        <Button variant="secondary" onClick={handleLogout}>
          Logout
        </Button>
      </div>
    </header>
  );
}
