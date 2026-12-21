import { NavLink } from "react-router-dom";

export default function Sidebar({ title = "NEXA AI", items = [] }) {
  return (
    <aside className="app-sidebar">
      <div className="sidebar-brand">
        <div className="sidebar-logo">🤖</div>
        <div>
          <h2>{title}</h2>
          <p>Multi-Tenant Chatbot</p>
        </div>
      </div>

      <nav className="sidebar-navigation">
        {items.map((item, index) => {
          const targetPath = item.path || item.to || "/";
          return (
            <NavLink
              key={targetPath || index}
              to={targetPath}
              end
              className={({ isActive }) =>
                `sidebar-link ${isActive ? "active" : ""}`.trim()
              }
            >
              <span>{item.icon || "●"}</span>
              {item.label || item.title}
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <h3>Build Smarter</h3>
        <p>Powering intelligent conversations for every business.</p>
      </div>
    </aside>
  );
}
