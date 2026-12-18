import type { ReactNode } from "react";
import { Link } from "./route";

type ShellProps = {
  crumb?: ReactNode;
  rail: ReactNode;
  action?: ReactNode;
  panel?: boolean;
  children: ReactNode;
};

export function Shell({ crumb, rail, action, panel, children }: ShellProps) {
  return (
    <div className={`app${panel ? " with-panel" : ""}`}>
      <header>
        <Link to="/" className="logo"><i />Aquarela</Link>
        {crumb && <nav className="crumb" aria-label="Breadcrumb">{crumb}</nav>}
        <div className="spacer" />
        {action}
      </header>
      <nav className="tools" aria-label="Tools">{rail}</nav>
      {children}
    </div>
  );
}

export function HomeRail() {
  return (
    <Link to="/" className="tool on" aria-label="Projects home" aria-current="page">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M4 11l8-7 8 7v8a1 1 0 01-1 1h-4v-6H9v6H5a1 1 0 01-1-1z" />
      </svg>
    </Link>
  );
}
