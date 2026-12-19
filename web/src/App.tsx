import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ACCEPT } from "./upload/files";
import { Canvas } from "./canvas/Canvas";
import type { Box, LabelClass, Tool } from "./canvas/types";
import { Link, navigate, replace } from "./route";
import { gridUrl, imageUrl, returnUrl, STATUS_LABEL, STATUSES, statusOf } from "./gridMemory";
import { loadMore, patchShapes, patchStatus, useImageList } from "./imageStore";
import { HomeRail, Shell } from "./Shell";
import { ApiError, fileUrl, loadBoxes, loadClasses, saveBoxes, setStatus, type OtherShape, type Project, type Status } from "./api";

function useImage(src: string) {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = src;
  }, [src]);
  return img;
}

const filterOf = (projectId: string) => statusOf(new URL(returnUrl(projectId), location.origin).search);

type Props = { project: Project; imageId: string; panel: ReactNode; onFiles: (files: File[]) => void };

export function ProjectView({ project, imageId, panel, onFiles }: Props) {
  const projectId = project.id;
  const [classes, setClasses] = useState<LabelClass[]>([]);
  const [unreachable, setUnreachable] = useState(false);
  const [boxes, setLocalBoxes] = useState<Box[]>([]);
  const [tool, setTool] = useState<Tool>("box");
  const [activeClass, setActiveClass] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);
  const [filter, setFilter] = useState<Status | null>(() => filterOf(projectId));
  const versions = useRef(new Map<string, number>());
  const others = useRef(new Map<string, OtherShape[]>());
  const queue = useRef<Promise<void>>(Promise.resolve());
  const currentId = useRef<string | undefined>(undefined);
  const picker = useRef<HTMLInputElement>(null);

  const noClasses = classes.length === 0;
  const activeTool: Tool = noClasses ? "select" : tool;

  const list = useImageList(projectId, filter);
  const index = list.items.findIndex((i) => i.id === imageId);
  const item = list.items[index];
  const absent = index < 0 && list.done && filter === null;
  currentId.current = item?.id;
  const image = useImage(item ? fileUrl(item.id) : "");

  const counts = project.image_counts;
  const total = filter ? counts[filter] : STATUSES.reduce((n, s) => n + counts[s], 0);
  const last = list.items.length - 1;

  useEffect(() => {
    loadClasses(projectId).then(
      (loaded) => {
        setClasses(loaded);
        setActiveClass(loaded[0]?.id ?? "");
      },
      () => setUnreachable(true),
    );
  }, [projectId]);

  useEffect(() => {
    if (list.failed) return;
    const behind = index < 0 ? !list.done : index >= last - 2 && !list.done;
    if (behind) void loadMore(projectId, filter, 1000);
    else if (index < 0 && list.done && filter !== null) setFilter(null);
  }, [projectId, filter, index, last, list.done, list.failed, list.items.length]);

  const applyServer = async (id: string) => {
    const server = await loadBoxes(id);
    versions.current.set(id, server.version);
    others.current.set(id, server.others);
    if (currentId.current === id) setLocalBoxes(server.boxes);
  };

  useEffect(() => {
    if (!item) return;
    setLocalBoxes([]);
    setSelectedId(null);
    applyServer(item.id).catch(() => setUnreachable(true));
  }, [item?.id]);

  const setBoxes = (next: Box[]) => {
    if (!item) return;
    const id = item.id;
    setLocalBoxes(next);
    queue.current = queue.current.then(async () => {
      try {
        const saved = await saveBoxes(id, versions.current.get(id) ?? 0, next, others.current.get(id) ?? []);
        versions.current.set(id, saved.version);
        patchShapes(projectId, id, saved.shapes);
        setSaveFailed(false);
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) await applyServer(id);
        else setSaveFailed(true);
      }
    });
  };

  const changeStatus = (status: Status) => {
    if (!item) return;
    patchStatus(projectId, item.id, status);
    setStatus(item.id, status);
  };

  const go = (d: number) => {
    const next = list.items[index + d];
    if (next) replace(imageUrl(projectId, next.id));
  };

  // Keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (document.activeElement instanceof HTMLInputElement) return;
      const k = e.key.toLowerCase();
      if (k === "v") setTool("select");
      if (k === "b" && !noClasses) setTool("box");
      const cls = classes.find((c) => c.key === e.key);
      if (cls) {
        setActiveClass(cls.id);
        if (selectedId) setBoxes(boxes.map((b) => (b.id === selectedId ? { ...b, cls: cls.id } : b)));
      }
      if ((e.key === "Delete" || e.key === "Backspace") && selectedId) {
        setBoxes(boxes.filter((b) => b.id !== selectedId));
        setSelectedId(null);
      }
      if (e.key === "Escape") {
        if (selectedId) setSelectedId(null);
        else navigate(returnUrl(projectId));
      }
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const perClass = useMemo(() => Object.fromEntries(classes.map((c) => [c.id, boxes.filter((b) => b.cls === c.id).length])), [classes, boxes]);

  const back = returnUrl(projectId);
  if (unreachable) {
    return (
      <Shell rail={<HomeRail />}>
        <div className="notice">
          <Link to="/">Projects</Link>
          <p className="empty">Cannot reach the server. Check that Aquarela is running and reload.</p>
        </div>
      </Shell>
    );
  }
  if (absent) {
    return (
      <Shell rail={<HomeRail />}>
        <div className="notice">
          <h2>This image is not in this project.</h2>
          <Link to={gridUrl(projectId, null)}>Back to {project.name}</Link>
        </div>
      </Shell>
    );
  }

  return (
    <Shell
      panel
      crumb={<><Link to="/">Projects</Link><s>/</s><Link to={back} className="here" title={project.name}>{project.name}</Link></>}
      action={
        <div className="actions">
          <button type="button" className="btn newbtn" onClick={() => picker.current?.click()}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Add images
          </button>
          <button className="btn primary">Export</button>
        </div>
      }
      rail={
        <>
          <button className={`tool ${activeTool === "select" ? "on" : ""}`} onClick={() => setTool("select")} title="Select (V)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 3l14 8-6 2-2 6z" /></svg>
            <kbd>V</kbd>
          </button>
          <button
            className={`tool ${activeTool === "box" ? "on" : ""}`}
            onClick={() => !noClasses && setTool("box")}
            aria-disabled={noClasses}
            title={noClasses ? "No classes in this project" : "Box (B)"}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="4" y="5" width="16" height="14" rx="1" /></svg>
            <kbd>B</kbd>
          </button>
        </>
      }
    >
      <main>
        {image && (
          <Canvas
            image={image}
            boxes={boxes}
            classes={classes}
            activeClass={activeClass}
            tool={activeTool}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onChange={setBoxes}
            below={
              <div className="pager">
                <button onClick={() => go(-1)} disabled={index <= 0} aria-label="Previous image">‹</button>
                <span>{index >= 0 ? index + 1 : "–"} / {Math.max(total, list.done ? list.items.length : 0)}</span>
                <button onClick={() => go(1)} disabled={index < 0 || index >= last} aria-label="Next image">›</button>
              </div>
            }
          />
        )}
        {panel}
      </main>
      <input
        ref={picker}
        type="file"
        multiple
        accept={ACCEPT}
        className="vh"
        tabIndex={-1}
        aria-label="Choose images"
        onChange={(e) => {
          onFiles(Array.from(e.target.files ?? []));
          e.target.value = "";
        }}
      />

      <aside>
        <section>
          <Link to="/" className="back"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M15 6l-6 6 6 6" /></svg>Projects</Link>
          <div className="field"><span>Project</span><b>{project.name}</b></div>
        </section>
        {item && (
          <section>
            <h3>Image</h3>
            <div className="field"><span>Name</span><b>{item.name}</b></div>
            <label className="field">
              <span>Status</span>
              <select aria-label="Status" value={item.status} onChange={(e) => changeStatus(e.target.value as Status)}>
                {Object.entries(STATUS_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
          </section>
        )}
        <section>
          <h3>Classes</h3>
          {noClasses && <p className="empty">No classes yet.</p>}
          {classes.map((c) => (
            <div key={c.id} className={`row ${c.id === activeClass ? "on" : ""}`} onClick={() => setActiveClass(c.id)}>
              <span className="dot" style={{ background: c.color }} />
              {c.name}
              <span className="n">{perClass[c.id]}</span>
              <kbd>{c.key}</kbd>
            </div>
          ))}
        </section>
        <section>
          <h3>Labels <span>{boxes.length}</span></h3>
          {saveFailed && <p className="empty error" role="alert">Could not save the labels. Reload the page to see what was saved.</p>}
          {boxes.length === 0 && (
            <p className="empty">{noClasses ? "This project has no classes yet, so boxes can't be drawn." : "Press B and drag on the image to draw a box."}</p>
          )}
          {boxes.map((b) => (
            <div key={b.id} className={`row ${b.id === selectedId ? "on" : ""}`} onClick={() => { setTool("select"); setSelectedId(b.id); }}>
              <span className="dot" style={{ background: classes.find((c) => c.id === b.cls)?.color }} />
              {classes.find((c) => c.id === b.cls)?.name}
              <span className="n">{Math.round(b.w)}×{Math.round(b.h)}</span>
            </div>
          ))}
        </section>
      </aside>
    </Shell>
  );
}
