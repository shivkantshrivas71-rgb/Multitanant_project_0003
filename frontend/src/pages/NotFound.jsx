import { Link } from "react-router-dom";
import { AuthSplitLayout } from "../components/layout/MainLayout";

export default function NotFound() {
  return (
    <AuthSplitLayout
      title="Page Not Found"
      subtitle="The page you requested does not exist."
    >
      <div style={{ textAlign: "center", marginBottom: "20px" }}>
        <Link to="/login" className="btn btn-primary-gradient">
          → Go to Sign In
        </Link>
      </div>
    </AuthSplitLayout>
  );
}
