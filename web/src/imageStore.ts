import { useSyncExternalStore } from "react";
import { listImages, type GridImage, type Status } from "./api";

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

export function forgetProject(projectId: string) {
  const prefix = `${projectId}|`;
  for (const key of [...lists.keys()]) if (key.startsWith(prefix)) lists.delete(key);
}
