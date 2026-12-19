import type { Status } from "./api";

export const STATUSES: Status[] = ["todo", "in_progress", "in_review", "done"];

export const STATUS_LABEL: Record<Status, string> = {
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  done: "Done",
};

export function statusOf(search: string): Status | null {
  const value = new URLSearchParams(search).get("status");
  return STATUSES.find((s) => s === value) ?? null;
}

export const gridUrl = (projectId: string, status: Status | null) =>
  `/projects/${projectId}${status ? `?status=${status}` : ""}`;

export const imageUrl = (projectId: string, imageId: string) => `/projects/${projectId}/images/${imageId}`;

const returnKey = (projectId: string) => `aq-return:${projectId}`;
const lastKey = (projectId: string) => `aq-last:${projectId}`;
const topKey = (projectId: string, status: Status | null) => `aq-top:${projectId}|${status ?? "all"}`;

const read = (key: string) => {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
};
const write = (key: string, value: string) => {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    return;
  }
};

export const rememberReturn = (projectId: string, url: string) => write(returnKey(projectId), url);
export const returnUrl = (projectId: string) => read(returnKey(projectId)) ?? gridUrl(projectId, null);

export const rememberLast = (projectId: string, imageId: string) => write(lastKey(projectId), imageId);
export const lastViewed = (projectId: string) => read(lastKey(projectId));

export const rememberTop = (projectId: string, status: Status | null, top: number) => write(topKey(projectId, status), String(Math.round(top)));
export const savedTop = (projectId: string, status: Status | null) => {
  const n = Number(read(topKey(projectId, status)));
  return Number.isFinite(n) ? n : 0;
};

export function forgetMemory(projectId: string) {
  try {
    for (const key of Object.keys(sessionStorage)) {
      if (key === returnKey(projectId) || key === lastKey(projectId) || key.startsWith(`aq-top:${projectId}|`)) sessionStorage.removeItem(key);
    }
  } catch {
    return;
  }
}
