import { useEffect, useState, type ReactNode } from "react";
import { getProject, type Project } from "./api";
import { Grid } from "./Grid";
import { forgetProject } from "./imageStore";
import { HomeRail, Shell } from "./Shell";
import { Link } from "./route";

type State = { kind: "loading" } | { kind: "missing" } | { kind: "error" } | { kind: "ready"; project: Project };

function Notice({ children }: { children: ReactNode }) {
  return (
    <Shell rail={<HomeRail />}>
      <div className="notice">{children}</div>
    </Shell>
  );
}

export function ProjectScope({ projectId }: { projectId: string }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    getProject(projectId).then(
      (project) => setState(project ? { kind: "ready", project } : { kind: "missing" }),
      () => setState({ kind: "error" }),
    );
    return () => forgetProject(projectId);
  }, [projectId]);

  if (state.kind === "missing") return <Notice><h2>Project not found</h2><Link to="/">Back to projects</Link></Notice>;
  if (state.kind === "error") {
    return (
      <Notice>
        <Link to="/">Projects</Link>
        <p className="empty">Cannot reach the server. Check that Aquarela is running and reload.</p>
      </Notice>
    );
  }
  if (state.kind === "loading") {
    return (
      <Notice>
        <Link to="/">Projects</Link>
        <p className="empty">Loading...</p>
      </Notice>
    );
  }
  return <Grid project={state.project} />;
}
