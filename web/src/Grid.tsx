import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { loadClasses, type Project } from "./api";
import { imageUrl } from "./gridMemory";
import { loadMore, useImageList } from "./imageStore";
import { HomeRail, Shell } from "./Shell";
import { Link } from "./route";
import { Thumb } from "./Thumb";

const MIN_TILE = 160;
const GAP = 8;
const PAGE = 100;
const OVERSCAN = 2;

function ImageIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="9" cy="10" r="1.6" />
      <path d="M4 18l5-5 4 4 3-3 4 4" />
    </svg>
  );
}

type BodyProps = { projectId: string; total: number; colors: Map<string, string> | null };

function GridBody({ projectId, total, colors }: BodyProps) {
  const list = useImageList(projectId, null);
  const scroller = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [height, setHeight] = useState(0);
  const [scrollTop, setScrollTop] = useState(0);

  useLayoutEffect(() => {
    const box = scroller.current;
    const content = inner.current;
    if (!box || !content) return;
    const ro = new ResizeObserver(() => {
      setWidth(content.clientWidth);
      setHeight(box.clientHeight);
    });
    ro.observe(box);
    ro.observe(content);
    return () => ro.disconnect();
  }, []);

  const cols = Math.max(1, Math.floor((width + GAP) / (MIN_TILE + GAP)));
  const size = Math.max(1, (width - GAP * (cols - 1)) / cols);
  const rowH = size + GAP;
  const count = Math.max(total, list.items.length);
  const rows = Math.ceil(count / cols);

  const first = Math.max(0, Math.floor(scrollTop / rowH) - OVERSCAN);
  const last = Math.min(rows - 1, Math.ceil((scrollTop + height) / rowH) + OVERSCAN);
  const needed = Math.min(count, (last + 1) * cols + cols * Math.max(1, Math.ceil(height / rowH)));

  useEffect(() => {
    if (width === 0 || list.failed || list.done || list.items.length >= needed) return;
    void loadMore(projectId, null, PAGE);
  }, [projectId, width, list.failed, list.done, list.items.length, needed]);

  const frame = useRef(0);
  const onScroll = () => {
    if (frame.current) return;
    frame.current = requestAnimationFrame(() => {
      frame.current = 0;
      setScrollTop(scroller.current?.scrollTop ?? 0);
    });
  };

  const rendered: ReactNode[] = [];
  if (width > 0) {
    for (let r = first; r <= last; r += 1) {
      const tiles: ReactNode[] = [];
      for (let c = 0; c < cols; c += 1) {
        const i = r * cols + c;
        if (i >= count) break;
        const image = list.items[i];
        tiles.push(
          image ? (
            <Thumb key={image.id} image={image} href={imageUrl(projectId, image.id)} size={size} colors={colors} />
          ) : (
            <span key={`p${i}`} className="tile ghost" aria-hidden="true" />
          ),
        );
      }
      rendered.push(
        <div key={r} className="row8" style={{ top: r * rowH, height: size, gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
          {tiles}
        </div>,
      );
    }
  }

  return (
    <div className="gridscroll" ref={scroller} onScroll={onScroll} role="region" aria-label="Images">
      <div className="gridinner" ref={inner} style={{ height: rows * rowH - (rows > 0 ? GAP : 0) }}>
        {rendered}
      </div>
    </div>
  );
}

export function Grid({ project }: { project: Project }) {
  const [colors, setColors] = useState<Map<string, string> | null>(null);
  const counts = project.image_counts;
  const all = counts.todo + counts.in_progress + counts.in_review + counts.done;

  useEffect(() => {
    loadClasses(project.id).then(
      (classes) => setColors(new Map(classes.map((c) => [c.id, c.color]))),
      () => setColors(new Map()),
    );
  }, [project.id]);

  return (
    <Shell rail={<HomeRail />} crumb={<><Link to="/">Projects</Link><s>/</s><b title={project.name}>{project.name}</b></>}>
      <main className="gridpage">
        <h1 className="vh">{project.name}</h1>
        {all === 0 ? (
          <div className="emptywrap">
            <div className="blank">
              <div className="ic"><ImageIcon /></div>
              <p>This project has no images yet.</p>
            </div>
          </div>
        ) : (
          <GridBody projectId={project.id} total={all} colors={colors} />
        )}
      </main>
    </Shell>
  );
}
