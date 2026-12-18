import { useEffect, useState } from "react";
import { listProjects, type ProjectSummary, type Status } from "./api";
import { Link } from "./route";

const STATUSES: [Status, string][] = [
  ["todo", "To do"],
  ["in_progress", "In progress"],
  ["in_review", "In review"],
  ["done", "Done"],
];

type State = { kind: "loading" } | { kind: "error" } | { kind: "ready"; projects: ProjectSummary[] };

export function Home() {
  const [state, setState] = useState<State>({ kind: "loading" });
  useEffect(() => {
    listProjects().then(
      (projects) => setState({ kind: "ready", projects }),
      () => setState({ kind: "error" }),
    );
  }, []);

  return (
    <div className="app">
      <header>
        <div className="logo"><i />Aquarela</div>
      </header>
      <div className="home">
        <h2>Projects</h2>
        {state.kind === "loading" && <p className="empty">Loading...</p>}
        {state.kind === "error" && <p className="empty">Cannot reach the server. Check that aquarela is running and reload.</p>}
        {state.kind === "ready" && state.projects.length === 0 && (
          <p className="empty">No projects yet. Create one with <code>aquarela &lt;folder&gt;</code>.</p>
        )}
        {state.kind === "ready" && state.projects.map((p) => {
          const total = STATUSES.reduce((n, [s]) => n + p.image_counts[s], 0);
          return (
            <Link key={p.id} to={`/projects/${p.id}`} className="project">
              <span className="info">
                <b>{p.name}</b>
                <span className="path">{p.path}</span>
              </span>
              <span className="total">{total} images</span>
              {STATUSES.map(([s, label]) => (
                <span key={s} className="count">{label}<b>{p.image_counts[s]}</b></span>
              ))}
            </Link>
          );
        })}
      </div>
    </div>
  );
}
