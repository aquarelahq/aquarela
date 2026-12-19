import { useSyncExternalStore } from "react";
import { listImages, type GridImage, type ImageInfo, type Shape, type Status } from "./api";

export type ImageList = { items: GridImage[]; next: string | null; done: boolean; failed: boolean };

const EMPTY: ImageList = { items: [], next: null, done: false, failed: false };

const lists = new Map<string, ImageList>();
const loading = new Map<string, Promise<void>>();
const listeners = new Set<() => void>();

const keyOf = (projectId: string, status: Status | null) => `${projectId}|${status ?? "all"}`;

function publish(key: string, list: ImageList) {
  lists.set(key, list);
  for (const fn of listeners) fn();
}

function subscribe(fn: () => void) {
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}

export const useImageList = (projectId: string, status: Status | null): ImageList =>
  useSyncExternalStore(subscribe, () => lists.get(keyOf(projectId, status)) ?? EMPTY);

export function loadMore(projectId: string, status: Status | null, limit: number): Promise<void> {
  const key = keyOf(projectId, status);
  const running = loading.get(key);
  if (running) return running;
  const list = lists.get(key) ?? EMPTY;
  if (list.done) return Promise.resolve();
  const task = listImages(projectId, status, list.next, limit).then(
    (page) => {
      loading.delete(key);
      const known = new Set(list.items.map((i) => i.id));
      const fresh = page.items.filter((i) => !known.has(i.id));
      publish(key, { items: [...list.items, ...fresh], next: page.next, done: page.next === null, failed: false });
    },
    () => {
      loading.delete(key);
      publish(key, { ...list, failed: true });
    },
  );
  loading.set(key, task);
  return task;
}

export function retry(projectId: string, status: Status | null, limit: number) {
  const key = keyOf(projectId, status);
  const list = lists.get(key);
  if (list?.failed) publish(key, { ...list, failed: false });
  return loadMore(projectId, status, limit);
}

function mapProject(projectId: string, fn: (list: ImageList) => ImageList) {
  const prefix = `${projectId}|`;
  for (const [key, list] of lists) if (key.startsWith(prefix)) lists.set(key, fn(list));
  for (const l of listeners) l();
}

function patchImage(projectId: string, imageId: string, patch: Partial<GridImage>) {
  mapProject(projectId, (list) =>
    list.items.some((i) => i.id === imageId)
      ? { ...list, items: list.items.map((i) => (i.id === imageId ? { ...i, ...patch } : i)) }
      : list,
  );
}

export const patchStatus = (projectId: string, imageId: string, status: Status) => patchImage(projectId, imageId, { status });
export const patchShapes = (projectId: string, imageId: string, shapes: Shape[]) => patchImage(projectId, imageId, { shapes });

export function appendImages(projectId: string, added: ImageInfo[]) {
  const fresh: GridImage[] = added.map((i) => ({ ...i, shapes: [] }));
  const prefix = `${projectId}|`;
  for (const [key, list] of lists) {
    const status = key.slice(prefix.length);
    if (!key.startsWith(prefix) || !list.done || (status !== "all" && status !== "todo")) continue;
    const known = new Set(list.items.map((i) => i.id));
    lists.set(key, { ...list, items: [...list.items, ...fresh.filter((i) => !known.has(i.id))] });
  }
  for (const l of listeners) l();
}

export function forgetProject(projectId: string) {
  const prefix = `${projectId}|`;
  for (const key of [...lists.keys()]) if (key.startsWith(prefix)) lists.delete(key);
}
