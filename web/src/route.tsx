import { useEffect, useState, type AnchorHTMLAttributes, type MouseEvent } from "react";

const notifyRoute = () => {
  window.dispatchEvent(new PopStateEvent("popstate"));
};

export function navigate(to: string) {
  history.pushState(null, "", to);
  notifyRoute();
}

export function replace(to: string) {
  history.replaceState(null, "", to);
  notifyRoute();
}

export function useRoute() {
  const [href, setHref] = useState(location.pathname + location.search);
  useEffect(() => {
    const onPop = () => setHref(location.pathname + location.search);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const at = href.indexOf("?");
  return at < 0 ? { path: href, search: "" } : { path: href.slice(0, at), search: href.slice(at) };
}

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & { to: string };

export function Link({ to, onClick: userClick, children, ...rest }: LinkProps) {
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    userClick?.(e);
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(to);
  };
  return <a {...rest} href={to} onClick={onClick}>{children}</a>;
}
