import { useEffect, useState, type MouseEvent, type ReactNode } from "react";

const notifyRoute = () => {
  window.dispatchEvent(new PopStateEvent("popstate"));
};

export function useRoute() {
  const [path, setPath] = useState(location.pathname);
  useEffect(() => {
    const onPop = () => setPath(location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  return path;
}

export function Link({ to, className, children }: { to: string; className?: string; children: ReactNode }) {
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    history.pushState(null, "", to);
    notifyRoute();
  };
  return <a href={to} className={className} onClick={onClick}>{children}</a>;
}
