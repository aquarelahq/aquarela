import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, createClass, loadClasses, patchClass, type Project } from "./api";
import type { LabelClass } from "./canvas/types";
import { ClassRow } from "./classes/ClassRow";
import { Link } from "./route";
import { HomeRail, ProjectTabs, Shell } from "./Shell";

const UNREACHABLE = "Cannot reach the server. Check that Aquarela is still running.";
const FAILED = "Could not save the change. Reload the page and try again.";
const taken = (name: string) => `A class named "${name}" already exists.`;

function failureText(e: unknown): string {
  if (!(e instanceof ApiError)) return UNREACHABLE;
  return FAILED;
}

export function ClassesPage({ project }: { project: Project }) {
  const projectId = project.id;
  const [classes, setClasses] = useState<LabelClass[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [name, setName] = useState("");
  const [addError, setAddError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const reload = useCallback(() => {
    loadClasses(projectId).then(
      (loaded) => { setClasses(loaded); setLoadFailed(false); },
      () => setLoadFailed(true),
    );
  }, [projectId]);

  useEffect(reload, [reload]);

  const rename = async (cls: LabelClass, text: string): Promise<string | null> => {
    const next = text.trim();
    if (!next) return "Enter a name.";
    if (next === cls.name) return null;
    try {
      const updated = await patchClass(projectId, cls.id, { name: next });
      setClasses((all) => all && all.map((c) => (c.id === updated.id ? updated : c)));
      return null;
    } catch (e) {
      return e instanceof ApiError && e.code === "name_taken" ? taken(next) : failureText(e);
    }
  };

  const add = async (e: FormEvent) => {
    e.preventDefault();
    const next = name.trim();
    if (!next) return setAddError("Enter a name.");
    setAdding(true);
    setAddError(null);
    try {
      const created = await createClass(projectId, next);
      setClasses((all) => [...(all ?? []), created]);
      setName("");
    } catch (err) {
      setAddError(err instanceof ApiError && err.code === "name_taken" ? taken(next) : failureText(err));
    } finally {
      setAdding(false);
    }
  };

  return (
    <Shell
      rail={<HomeRail />}
      crumb={<><Link to="/">Projects</Link><s>/</s><b title={project.name}>{project.name}</b></>}
      tabs={<ProjectTabs projectId={projectId} current="classes" />}
    >
      <main className="gridpage">
        <div className="page classes">
          <h1 className="vh">Classes of {project.name}</h1>
          <form className="addclass" onSubmit={add} noValidate>
            <input type="text" aria-label="New class name" aria-invalid={addError !== null} placeholder="New class name" autoComplete="off" value={name} onChange={(e) => { setName(e.target.value); setAddError(null); }} />
            <button type="submit" className="btn primary" disabled={adding}>Add class</button>
          </form>
          {addError && <p className="err" role="alert">{addError}</p>}
          {loadFailed && (
            <p className="empty error" role="alert">
              {UNREACHABLE} <button type="button" className="btn" onClick={reload}>Retry</button>
            </p>
          )}
          {classes && classes.length === 0 && <p className="empty">No classes yet.</p>}
          {classes && classes.length > 0 && (
            <table className="ctable">
              <thead>
                <tr><th><span className="vh">Color</span></th><th scope="col">Name</th><th scope="col">Labels</th></tr>
              </thead>
              <tbody>
                {classes.map((c) => <ClassRow key={c.id} cls={c} onRename={(text) => rename(c, text)} />)}
              </tbody>
            </table>
          )}
        </div>
      </main>
    </Shell>
  );
}
