import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { listProjects, type ProjectSummary } from "./api";
import { ProjectCard, FolderIcon, totalOf } from "./ProjectCard";
import { HomeRail, Shell } from "./Shell";

type State = { kind: "loading" } | { kind: "error" } | { kind: "ready"; projects: ProjectSummary[] };
type Sort = "edited" | "name" | "created";

const SORTS: [Sort, string][] = [
  ["edited", "Last edited"],
  ["name", "Name"],
  ["created", "Created"],
];

const COMMAND = "aquarela <folder>";
const num = (n: number) => n.toLocaleString("en-US");
const LEGEND = [
  ["d", "Done"],
  ["p", "In progress"],
  ["s", "In review"],
  ["t", "To do"],
] as const;

function sortProjects(projects: ProjectSummary[], sort: Sort): ProjectSummary[] {
  if (sort === "created") return projects;
  const copy = [...projects];
  if (sort === "name") return copy.sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase()));
  return copy.sort((a, b) => b.edited_at - a.edited_at);
}

function EmptyState() {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard.writeText(COMMAND).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    });
  };
  return (
    <div className="emptywrap">
      <div className="blank">
        <div className="ic"><FolderIcon /></div>
        <p>No projects yet. Point Aquarela at a folder of images to start one.</p>
        <div className="cmd">
          <s>$</s> <code>{COMMAND}</code>
          <button type="button" className="copy" onClick={copy}>{copied ? "Copied" : "Copy"}</button>
        </div>
      </div>
    </div>
  );
}

function Projects({ projects }: { projects: ProjectSummary[] }) {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("edited");
  const search = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const el = document.activeElement;
      if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement) return;
      e.preventDefault();
      search.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const images = useMemo(() => projects.reduce((n, p) => n + totalOf(p), 0), [projects]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const matching = q ? projects.filter((p) => p.name.toLowerCase().includes(q)) : projects;
    return sortProjects(matching, sort);
  }, [projects, query, sort]);

  const onSearchKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Escape") return;
    setQuery("");
    e.currentTarget.blur();
  };

  return (
    <div className="page">
      <div className="titlebar">
        <h1>Projects</h1>
        <span>{num(projects.length)} {projects.length === 1 ? "project" : "projects"} · {num(images)} {images === 1 ? "image" : "images"}</span>
        <span className="legend">
          {LEGEND.map(([k, text]) => <span key={k}><i className={k} />{text}</span>)}
        </span>
      </div>
      <div className="toolbar">
        <label className="search">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
          <input
            ref={search}
            type="search"
            placeholder="Search projects"
            aria-label="Search projects"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onSearchKey}
          />
          <kbd aria-hidden="true">/</kbd>
        </label>
        <label className="sort">
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            {SORTS.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
          </select>
        </label>
      </div>
      {shown.length === 0 ? (
        <p className="nomatch">No projects match "{query.trim()}".</p>
      ) : (
        <ul className="grid">{shown.map((p) => <ProjectCard key={p.id} p={p} />)}</ul>
      )}
      <p className="hint">Projects come from folders. Start another with <code>{COMMAND}</code></p>
    </div>
  );
}

export function Home() {
  const [state, setState] = useState<State>({ kind: "loading" });
  useEffect(() => {
    listProjects().then(
      (projects) => setState({ kind: "ready", projects }),
      () => setState({ kind: "error" }),
    );
  }, []);

  return (
    <Shell rail={<HomeRail />}>
      <main>
        {state.kind === "loading" && <p className="empty pad">Loading...</p>}
        {state.kind === "error" && <p className="empty pad">Cannot reach the server. Check that aquarela is running and reload.</p>}
        {state.kind === "ready" && (state.projects.length === 0 ? <EmptyState /> : <Projects projects={state.projects} />)}
      </main>
    </Shell>
  );
}
