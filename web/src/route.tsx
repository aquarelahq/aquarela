import { useEffect, useState, type AnchorHTMLAttributes, type MouseEvent } from "react";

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

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & { to: string };

export function Link({ to, onClick: userClick, children, ...rest }: LinkProps) {
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    userClick?.(e);
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    history.pushState(null, "", to);
    notifyRoute();
  };
  return <a {...rest} href={to} onClick={onClick}>{children}</a>;
}
