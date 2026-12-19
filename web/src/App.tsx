import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas } from "./canvas/Canvas";
import type { Box, LabelClass, Tool } from "./canvas/types";
import { Link } from "./route";
import { ACCEPT } from "./upload/files";
import { UploadPanel } from "./upload/UploadPanel";
import { useUpload } from "./upload/useUpload";
import { HomeRail, Shell } from "./Shell";
import { ApiError, fileUrl, loadBoxes, loadProject, saveBoxes, setStatus, type ImageInfo, type OtherShape, type Project, type Status } from "./api";

const STATUS: Record<Status, string> = {
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  done: "Done",
};

function useImage(src: string) {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = src;
  }, [src]);
  return img;
}

function ImageIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="9" cy="10" r="1.6" />
      <path d="M4 18l5-5 4 4 3-3 4 4" />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

export function ProjectView({ projectId }: { projectId: string }) {
  const [project, setProject] = useState<Project | null>(null);
  const [classes, setClasses] = useState<LabelClass[]>([]);
  const [items, setItems] = useState<ImageInfo[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [missing, setMissing] = useState(false);
  const [unreachable, setUnreachable] = useState(false);
  const [boxes, setLocalBoxes] = useState<Box[]>([]);
  const [index, setIndex] = useState(0);
  const [tool, setTool] = useState<Tool>("box");
  const [activeClass, setActiveClass] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);
  const versions = useRef(new Map<string, number>());
  const others = useRef(new Map<string, OtherShape[]>());
  const queue = useRef<Promise<void>>(Promise.resolve());
  const currentId = useRef<string | undefined>(undefined);
  const picker = useRef<HTMLInputElement>(null);
  const wanted = useRef(new URLSearchParams(location.search).get("image"));

  const upload = useUpload(projectId, (added) => setItems((all) => [...all, ...added]));
  const choose = () => picker.current?.click();

  const noClasses = classes.length === 0;
  const activeTool: Tool = noClasses ? "select" : tool;

  const item: ImageInfo | undefined = items[index];
  currentId.current = item?.id;
  const image = useImage(item ? fileUrl(item.id) : "");

  useEffect(() => {
    setUnreachable(false);
    loadProject(projectId).then(
      (data) => {
        if (!data) setMissing(true);
        else {
          setProject(data.project);
          setClasses(data.classes);
          setItems(data.images);
          setActiveClass(data.classes[0]?.id ?? "");
          const at = data.images.findIndex((i) => i.id === wanted.current);
          if (at > 0) setIndex(at);
          if (wanted.current) history.replaceState(null, "", `/projects/${projectId}`);
          wanted.current = null;
        }
        setLoaded(true);
      },
      () => setUnreachable(true),
    );
  }, [projectId]);

  const applyServer = async (id: string) => {
    const server = await loadBoxes(id);
    versions.current.set(id, server.version);
    others.current.set(id, server.others);
    if (currentId.current === id) setLocalBoxes(server.boxes);
  };

  useEffect(() => {
    if (!item) return;
    setLocalBoxes([]);
    applyServer(item.id).catch(() => setUnreachable(true));
  }, [item?.id]);

  const setBoxes = (next: Box[]) => {
    if (!item) return;
    const id = item.id;
    setLocalBoxes(next);
    queue.current = queue.current.then(async () => {
      try {
        versions.current.set(id, await saveBoxes(id, versions.current.get(id) ?? 0, next, others.current.get(id) ?? []));
        setSaveFailed(false);
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) await applyServer(id);
        else setSaveFailed(true);
      }
    });
  };

  const changeStatus = (status: Status) => {
    if (!item) return;
    setItems((all) => all.map((it, i) => (i === index ? { ...it, status } : it)));
    setStatus(item.id, status);
  };

  const go = (d: number) => {
    if (items.length === 0) return;
    setSelectedId(null);
    setIndex((i) => Math.min(items.length - 1, Math.max(0, i + d)));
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
      if (e.key === "Escape") setSelectedId(null);
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const counts = useMemo(() => Object.fromEntries(classes.map((c) => [c.id, boxes.filter((b) => b.cls === c.id).length])), [classes, boxes]);

  if (missing) return <Shell rail={<HomeRail />}><div className="notice"><h2>Project not found</h2><Link to="/">Back to projects</Link></div></Shell>;
  if (unreachable) {
    return (
      <Shell rail={<HomeRail />}>
        <div className="notice">
          <Link to="/">Projects</Link>
          <p className="empty">Cannot reach the server. Check that aquarela is running and reload.</p>
        </div>
      </Shell>
    );
  }
  if (!item && !loaded) {
    return (
      <Shell rail={<HomeRail />}>
        <div className="notice">
          <Link to="/">Projects</Link>
          <p className="empty">Loading...</p>
        </div>
      </Shell>
    );
  }

  return (
    <Shell
      panel
      crumb={<><Link to="/">Projects</Link><s>/</s><b title={project?.name}>{project?.name}</b></>}
      action={
        <div className="actions">
          {item && (
            <button type="button" className="btn newbtn" onClick={choose}>
              <PlusIcon />
              Add images
            </button>
          )}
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
        {!item && (
          <div className="emptywrap">
            <div className="blank">
              <div className="ic"><ImageIcon /></div>
              <p>This project has no images yet.</p>
              <button type="button" className="btn primary newbtn" onClick={choose}>
                <PlusIcon />
                Add images
              </button>
              <p className="faint">JPEG, PNG, WebP or BMP</p>
            </div>
          </div>
        )}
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
                <button onClick={() => go(-1)} disabled={index === 0}>‹</button>
                <span>{index + 1} / {items.length}</span>
                <button onClick={() => go(1)} disabled={index === items.length - 1}>›</button>
              </div>
            }
          />
        )}
        <UploadPanel view={upload.view} onCancel={upload.cancel} onRetry={upload.retry} onClose={upload.dismiss} />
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
          upload.start(Array.from(e.target.files ?? []));
          e.target.value = "";
        }}
      />

      <aside>
        <section>
          <Link to="/" className="back"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M15 6l-6 6 6 6" /></svg>Projects</Link>
          <div className="field"><span>Project</span><b>{project?.name}</b></div>
        </section>
        {item && (
          <section>
            <h3>Image</h3>
            <div className="field"><span>Name</span><b>{item.name}</b></div>
            <label className="field">
              <span>Status</span>
              <select aria-label="Status" value={item.status} onChange={(e) => changeStatus(e.target.value as Status)}>
                {Object.entries(STATUS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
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
              <span className="n">{counts[c.id]}</span>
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
