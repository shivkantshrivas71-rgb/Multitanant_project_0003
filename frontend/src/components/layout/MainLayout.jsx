import { useLocation } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import Header from "./Header";
import Sidebar from "./Sidebar";

function CheckIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

function ShieldLockBadge() {
  return (
    <div className="auth-shield-badge" aria-hidden="true">
      <svg width="56" height="56" viewBox="0 0 64 64" fill="none">
        <defs>
          <linearGradient id="shieldGrad" x1="12" y1="8" x2="52" y2="56" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#38BDF8" />
            <stop offset="55%" stopColor="#2563EB" />
            <stop offset="100%" stopColor="#6366F1" />
          </linearGradient>
        </defs>
        <path
          d="M32 6L52 14V30C52 43.2 43.4 53.6 32 58C20.6 53.6 12 43.2 12 30V14L32 6Z"
          fill="url(#shieldGrad)"
        />
        <rect x="24" y="29" width="16" height="12" rx="3" fill="#FFFFFF" />
        <path
          d="M27 29V25.5C27 22.7 29.2 20.5 32 20.5C34.8 20.5 37 22.7 37 25.5V29"
          stroke="#FFFFFF"
          strokeWidth="2.8"
          strokeLinecap="round"
        />
        <circle cx="32" cy="35" r="1.6" fill="#2563EB" />
      </svg>
    </div>
  );
}

function RobotDashboardIllustration() {
  return (
    <div className="auth-illustration-wrap" aria-hidden="true">
      <svg viewBox="0 0 420 220" fill="none">
        <defs>
          <linearGradient id="deskGrad" x1="40" y1="165" x2="360" y2="210" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#1E40AF" />
            <stop offset="100%" stopColor="#3B82F6" />
          </linearGradient>
          <linearGradient id="cardGlass" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.08" />
          </linearGradient>
        </defs>
        <rect x="34" y="72" width="58" height="48" rx="12" fill="url(#cardGlass)" stroke="rgba(255,255,255,0.28)" />
        <circle cx="57" cy="91" r="6" fill="#BAE6FD" />
        <circle cx="71" cy="93" r="4.5" fill="#93C5FD" />
        <path d="M47 107c2-6 18-6 20 0" stroke="#E0F2FE" strokeWidth="3" strokeLinecap="round" />

        <rect x="268" y="22" width="84" height="64" rx="14" fill="url(#cardGlass)" stroke="rgba(255,255,255,0.3)" />
        <rect x="284" y="54" width="8" height="18" rx="3" fill="#93C5FD" />
        <rect x="298" y="46" width="8" height="26" rx="3" fill="#BAE6FD" />
        <rect x="312" y="38" width="8" height="34" rx="3" fill="#FFFFFF" />
        <rect x="326" y="44" width="8" height="28" rx="3" fill="#7DD3FC" />

        <rect x="318" y="102" width="66" height="68" rx="14" fill="url(#cardGlass)" stroke="rgba(255,255,255,0.3)" />
        <path d="M351 116l16 6v12c0 10-7 18-16 21-9-3-16-11-16-21v-12l16-6z" fill="#38BDF8" fillOpacity="0.35" stroke="#FFFFFF" strokeWidth="2" />
        <rect x="345" y="133" width="12" height="9" rx="2" fill="#FFFFFF" />
        <path d="M347.5 133v-2.5a3.5 3.5 0 0 1 7 0V133" stroke="#FFFFFF" strokeWidth="2" />

        <path d="M36 168h308l22 44H16l20-44z" fill="url(#deskGrad)" opacity="0.92" />
        <circle cx="195" cy="92" r="40" fill="#E0F2FE" />
        <rect x="163" y="68" width="64" height="44" rx="20" fill="#FFFFFF" />
        <rect x="172" y="77" width="46" height="26" rx="12" fill="#0F172A" />
        <circle cx="186" cy="89" r="3.6" fill="#38BDF8" />
        <circle cx="204" cy="89" r="3.6" fill="#38BDF8" />
        <path d="M189 97c3 2.5 9 2.5 12 0" stroke="#38BDF8" strokeWidth="2.4" strokeLinecap="round" />
        <rect x="150" y="78" width="12" height="26" rx="6" fill="#38BDF8" />
        <rect x="228" y="78" width="12" height="26" rx="6" fill="#38BDF8" />
        <path d="M158 76c4-24 70-24 74 0" stroke="#93C5FD" strokeWidth="6" strokeLinecap="round" />
        <rect x="162" y="118" width="66" height="46" rx="20" fill="#FFFFFF" />
        <circle cx="195" cy="141" r="9" fill="#DBEAFE" />
        <path d="M98 118h104l10 56H108l-10-56z" fill="#1E293B" stroke="#93C5FD" strokeWidth="2" />
        <circle cx="155" cy="146" r="14" fill="#2563EB" />
        <rect x="147" y="140" width="16" height="12" rx="5" fill="#FFFFFF" />
        <circle cx="152" cy="146" r="1.6" fill="#0F172A" />
        <circle cx="158" cy="146" r="1.6" fill="#0F172A" />
      </svg>
    </div>
  );
}

export function AuthSplitLayout({ title, subtitle, children }) {
  return (
    <div className="auth-split-wrapper">
      <aside className="auth-left-panel">
        <div>
          <div className="auth-brand">
            <svg width="42" height="42" viewBox="0 0 64 64" fill="none" aria-hidden="true">
              <rect x="6" y="6" width="52" height="52" rx="16" fill="rgba(255,255,255,0.18)" />
              <rect x="17" y="21" width="30" height="24" rx="10" fill="#FFFFFF" />
              <circle cx="27" cy="32" r="2.2" fill="#1D4ED8" />
              <circle cx="37" cy="32" r="2.2" fill="#1D4ED8" />
            </svg>
            <div className="auth-brand-text">
              AI Chatbot
              <span>Admin Panel</span>
            </div>
          </div>

          <div className="auth-hero-content">
            <h1 className="auth-hero-title">
              Smart AI Chatbot
              <br />
              Management Platform
            </h1>
            <p className="auth-hero-subtitle">
              Manage your companies, users and AI chatbot from a powerful admin
              dashboard.
            </p>
            <ul className="auth-feature-list">
              <li>
                <span className="auth-feature-check">
                  <CheckIcon />
                </span>
                Multi-Tenant Support
              </li>
              <li>
                <span className="auth-feature-check">
                  <CheckIcon />
                </span>
                Advanced Analytics
              </li>
              <li>
                <span className="auth-feature-check">
                  <CheckIcon />
                </span>
                Secure &amp; Scalable
              </li>
            </ul>
          </div>
        </div>

        <RobotDashboardIllustration />

        <div className="auth-left-footer">Build • Manage • Grow</div>
      </aside>

      <main className="auth-right-panel">
        <section className="auth-card">
          <ShieldLockBadge />
          <h2 className="auth-card-title">{title}</h2>
          <p className="auth-card-subtitle">{subtitle}</p>

          {children}

          <div className="auth-security-badge">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M12 2L19 5V11C19 16.2 15.9 20.6 12 22C8.1 20.6 5 16.2 5 11V5L12 2Z"
                fill="#10B981"
              />
              <path
                d="M9.5 12L11.2 13.7L15 9.8"
                stroke="#FFFFFF"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <div>
              <strong>Your data is safe with us</strong>
              <span>Enterprise-grade security</span>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

export default function MainLayout({
  title,
  sidebarTitle,
  navItems,
  children,
}) {
  const { user } = useAuth();
  const location = useLocation();

  return (
    <div className="app-shell">
      <Sidebar title={sidebarTitle} items={navItems} />
      <div className="app-main">
        <Header title={title} />
        <main className="page-content">
          {location.state?.accessDenied && (
            <div className="alert alert-warning" role="alert">
              Access denied: role <strong>{user?.role}</strong> cannot access{" "}
              <code>{location.state.attemptedPath}</code>.
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
