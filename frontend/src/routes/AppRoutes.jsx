import { Navigate, Route, Routes } from "react-router-dom";

import Loader from "../components/common/Loader";
import ProtectedRoute from "../components/ProtectedRoute";
import MainLayout from "../components/layout/MainLayout";

import { useAuth } from "../hooks/useAuth";

import AcceptInvite from "../pages/auth/AcceptInvite";
import ForgotPassword from "../pages/auth/ForgotPassword";
import Login from "../pages/auth/Login";
import Register from "../pages/auth/Register";
import ResetPassword from "../pages/auth/ResetPassword";
import VerifyEmail from "../pages/auth/VerifyEmail";
import VerifyOTP from "../pages/auth/VerifyOTP";

import BusinessData from "../pages/company-admin/BusinessData";
import ChatbotSettings from "../pages/company-admin/ChatbotSettings";
import CompanyAdminDashboard from "../pages/company-admin/CompanyAdminDashboard";
import CompanyAdminProfile from "../pages/company-admin/Profile";
import CompanyUsers from "../pages/company-admin/CompanyUsers";
import CreateUser from "../pages/company-admin/CreateUser";
import KnowledgeBase from "../pages/company-admin/KnowledgeBase";
import Reports from "../pages/company-admin/Reports";

import AddCompany from "../pages/super-admin/AddCompany";
import Companies from "../pages/super-admin/Companies";
import SuperAdminDashboard from "../pages/super-admin/SuperAdminDashboard";

import NotFound from "../pages/NotFound";
import AskCompanyAI from "../pages/user/AskCompanyAI";
import Chatbot from "../pages/user/Chatbot";
import UserDashboard from "../pages/user/UserDashboard";

import { ROLES } from "../utils/constants";
import { getDashboardPathByRole } from "../utils/helpers";

import RoleBasedRoute from "./RoleBasedRoute";
import { ROUTES } from "./routeConfig";


function RootRedirect() {
  const { user, isAuthenticated, isInitializing } = useAuth();

  if (isInitializing) {
    return <Loader label="Loading..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to={ROUTES.LOGIN} replace />;
  }

  return <Navigate to={getDashboardPathByRole(user?.role)} replace />;
}


const SUPER_ADMIN_NAV_ITEMS = [
  { label: "Dashboard", path: ROUTES.SUPER_ADMIN_DASHBOARD, icon: "📊" },
  { label: "Companies", path: ROUTES.SUPER_ADMIN_COMPANIES, icon: "🏢" },
  { label: "Add Company", path: ROUTES.SUPER_ADMIN_ADD_COMPANY, icon: "➕" },
];

const COMPANY_ADMIN_NAV_ITEMS = [
  { label: "Dashboard", path: ROUTES.COMPANY_ADMIN_DASHBOARD, icon: "📊" },
  { label: "Company Details & P/L", path: ROUTES.COMPANY_ADMIN_BUSINESS_DATA, icon: "💼" },
  { label: "Knowledge Base (RAG)", path: ROUTES.COMPANY_ADMIN_KNOWLEDGE, icon: "🧠" },
  { label: "Ask Company AI", path: ROUTES.USER_ASK_COMPANY_AI, icon: "✨" },
  { label: "Users", path: ROUTES.COMPANY_ADMIN_USERS, icon: "👥" },
  { label: "Add User", path: ROUTES.COMPANY_ADMIN_CREATE_USER, icon: "➕" },
  { label: "Chatbot Settings", path: ROUTES.COMPANY_ADMIN_CHATBOT, icon: "🤖" },
  { label: "Reports", path: ROUTES.COMPANY_ADMIN_REPORTS, icon: "📈" },
  { label: "Profile", path: ROUTES.COMPANY_ADMIN_PROFILE, icon: "👤" },
];

// Har Company Admin page ko protection + sidebar layout
function CompanyAdminPage({ title, children }) {
  return (
    <ProtectedRoute>
      <RoleBasedRoute allowedRoles={[ROLES.COMPANY_ADMIN]}>
        <MainLayout
          title={title}
          sidebarTitle="KANT AI"
          navItems={COMPANY_ADMIN_NAV_ITEMS}
        >
          {children}
        </MainLayout>
      </RoleBasedRoute>
    </ProtectedRoute>
  );
}


export default function AppRoutes() {
  return (
    <Routes>

      {/* HOME */}
      <Route path={ROUTES.HOME} element={<RootRedirect />} />


      {/* PUBLIC AUTH ROUTES */}
      <Route path={ROUTES.LOGIN} element={<Login />} />
      <Route path={ROUTES.REGISTER} element={<Register />} />
      <Route path={ROUTES.VERIFY_EMAIL} element={<VerifyEmail />} />
      <Route path={ROUTES.VERIFY_OTP} element={<VerifyOTP />} />
      <Route path={ROUTES.FORGOT_PASSWORD} element={<ForgotPassword />} />
      <Route path={ROUTES.RESET_PASSWORD} element={<ResetPassword />} />
      <Route path={ROUTES.ACCEPT_INVITE} element={<AcceptInvite />} />
      <Route path={ROUTES.ACCEPT_INVITATION} element={<AcceptInvite />} />


      {/* SUPER ADMIN DASHBOARD */}
      <Route
        path={ROUTES.SUPER_ADMIN_DASHBOARD}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.SUPER_ADMIN]}>
              <MainLayout
                title="Super Admin Dashboard"
                sidebarTitle="KANT AI"
                navItems={SUPER_ADMIN_NAV_ITEMS}
              >
                <SuperAdminDashboard />
              </MainLayout>
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* SUPER ADMIN - COMPANIES LIST */}
      <Route
        path={ROUTES.SUPER_ADMIN_COMPANIES}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.SUPER_ADMIN]}>
              <MainLayout
                title="Companies"
                sidebarTitle="KANT AI"
                navItems={SUPER_ADMIN_NAV_ITEMS}
              >
                <Companies />
              </MainLayout>
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* SUPER ADMIN - ADD COMPANY */}
      <Route
        path={ROUTES.SUPER_ADMIN_ADD_COMPANY}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.SUPER_ADMIN]}>
              <MainLayout
                title="Add Company"
                sidebarTitle="KANT AI"
                navItems={SUPER_ADMIN_NAV_ITEMS}
              >
                <AddCompany />
              </MainLayout>
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* COMPANY ADMIN */}
      <Route
        path={ROUTES.COMPANY_ADMIN_DASHBOARD}
        element={
          <CompanyAdminPage title="Company Dashboard">
            <CompanyAdminDashboard />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_BUSINESS_DATA}
        element={
          <CompanyAdminPage title="Company Details & P/L">
            <BusinessData />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_KNOWLEDGE}
        element={
          <CompanyAdminPage title="Knowledge Base (RAG)">
            <KnowledgeBase />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_USERS}
        element={
          <CompanyAdminPage title="Company Users">
            <CompanyUsers />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_CREATE_USER}
        element={
          <CompanyAdminPage title="Add User">
            <CreateUser />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_CHATBOT}
        element={
          <CompanyAdminPage title="Chatbot Settings">
            <ChatbotSettings />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_REPORTS}
        element={
          <CompanyAdminPage title="Reports">
            <Reports />
          </CompanyAdminPage>
        }
      />
      <Route
        path={ROUTES.COMPANY_ADMIN_PROFILE}
        element={
          <CompanyAdminPage title="Profile">
            <CompanyAdminProfile />
          </CompanyAdminPage>
        }
      />


      {/* ASK COMPANY AI (RAG) - User & Company Admin */}
      <Route
        path={ROUTES.USER_ASK_COMPANY_AI}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.USER, ROLES.COMPANY_ADMIN]}>
              <AskCompanyAI />
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* USER CHATBOT */}
      <Route
        path={ROUTES.CHATBOT}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.USER]}>
              <Chatbot />
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* USER DASHBOARD */}
      <Route
        path={ROUTES.USER_DASHBOARD}
        element={
          <ProtectedRoute>
            <RoleBasedRoute allowedRoles={[ROLES.USER]}>
              <UserDashboard />
            </RoleBasedRoute>
          </ProtectedRoute>
        }
      />


      {/* NOT FOUND */}
      <Route path="*" element={<NotFound />} />

    </Routes>
  );
}