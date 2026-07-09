import type { ReactNode } from "react";

type LayoutProps = {
  activePage: "dashboard" | "lab";
  onNavigate: (page: "dashboard" | "lab") => void;
  children: ReactNode;
};

export function Layout({ activePage, onNavigate, children }: LayoutProps) {
  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <h1>AI Quant Research OS</h1>
          <p>Local-first A-share strategy research workspace</p>
        </div>
        <nav className="tabs" aria-label="Main navigation">
          <button className={activePage === "dashboard" ? "active" : ""} onClick={() => onNavigate("dashboard")}>
            Dashboard
          </button>
          <button className={activePage === "lab" ? "active" : ""} onClick={() => onNavigate("lab")}>
            Experiment Lab
          </button>
        </nav>
      </header>
      <main>{children}</main>
    </div>
  );
}
