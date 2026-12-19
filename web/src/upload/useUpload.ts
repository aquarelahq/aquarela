import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, uploadImages, type ImageInfo } from "../api";
import { sortByName, takeBatch } from "./files";

export type StopKind = "network" | "missing" | "storage" | "rejected" | "cancelled";
export type Failure = { file: string; code: string };

export type UploadView =
  | { phase: "idle" }
  | { phase: "sending"; done: number; total: number; cancelling: boolean }
  | { phase: "summary"; added: number; failed: Failure[]; stop: StopKind | null; unsent: number };

type Run = {
  pending: File[];
  total: number;
  done: number;
  added: number;
  failed: Failure[];
  stop: StopKind | null;
  cancelled: boolean;
  running: boolean;
};

const stopOf = (e: unknown): StopKind => {
  if (!(e instanceof ApiError)) return "network";
  if (e.status === 404) return "missing";
  if (e.status === 500) return "storage";
  return "rejected";
};

export function useUpload(projectId: string, onAdded: (images: ImageInfo[]) => void) {
  const [view, setView] = useState<UploadView>({ phase: "idle" });
  const run = useRef<Run | null>(null);
  const onAddedRef = useRef(onAdded);
  onAddedRef.current = onAdded;

  const pump = useCallback(async (r: Run) => {
    r.running = true;
    r.stop = null;
    setView({ phase: "sending", done: r.done, total: r.total, cancelling: r.cancelled });
    while (r.pending.length > 0 && !r.cancelled) {
      const batch = takeBatch(r.pending);
      try {
        const res = await uploadImages(projectId, batch);
        r.done += batch.length;
        r.added += res.added.length;
        r.failed.push(...res.failed.map((f) => ({ file: f.file, code: f.error.code })));
        onAddedRef.current(res.added);
        setView({ phase: "sending", done: r.done, total: r.total, cancelling: r.cancelled });
      } catch (e) {
        r.pending.unshift(...batch);
        r.stop = stopOf(e);
        break;
      }
    }
    r.running = false;
    if (!r.stop && r.cancelled && r.pending.length > 0) r.stop = "cancelled";
    const retriable = r.stop === "network" || r.stop === "cancelled";
    setView({ phase: "summary", added: r.added, failed: r.failed, stop: r.stop, unsent: r.pending.length });
    if (!retriable) run.current = null;
  }, [projectId]);

  const start = useCallback((files: File[]) => {
    if (files.length === 0) return;
    const sorted = sortByName(files);
    const current = run.current;
    if (current) {
      current.pending.push(...sorted);
      current.total += sorted.length;
      current.cancelled = false;
      if (!current.running) void pump(current);
      else setView({ phase: "sending", done: current.done, total: current.total, cancelling: false });
      return;
    }
    const fresh: Run = { pending: sorted, total: sorted.length, done: 0, added: 0, failed: [], stop: null, cancelled: false, running: false };
    run.current = fresh;
    void pump(fresh);
  }, [pump]);

  const cancel = useCallback(() => {
    const r = run.current;
    if (!r) return;
    r.cancelled = true;
    setView({ phase: "sending", done: r.done, total: r.total, cancelling: true });
  }, []);

  const retry = useCallback(() => {
    const r = run.current;
    if (!r || r.running) return;
    r.cancelled = false;
    void pump(r);
  }, [pump]);

  const dismiss = useCallback(() => {
    if (run.current?.running) return;
    run.current = null;
    setView({ phase: "idle" });
  }, []);

  useEffect(() => () => {
    if (run.current) run.current.cancelled = true;
    run.current = null;
  }, [projectId]);

  useEffect(() => {
    if (view.phase !== "sending") return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [view.phase]);

  return { view, start, cancel, retry, dismiss };
}
