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

export function rememberReturn(projectId: string, url: string) {
  try {
    sessionStorage.setItem(returnKey(projectId), url);
  } catch {
    return;
  }
}

export function returnUrl(projectId: string) {
  try {
    return sessionStorage.getItem(returnKey(projectId)) ?? gridUrl(projectId, null);
  } catch {
    return gridUrl(projectId, null);
  }
}

export function forgetMemory(projectId: string) {
  try {
    sessionStorage.removeItem(returnKey(projectId));
  } catch {
    return;
  }
}
