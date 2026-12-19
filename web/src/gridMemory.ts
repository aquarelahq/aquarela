import type { Status } from "./api";

export const STATUS_LABEL: Record<Status, string> = {
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  done: "Done",
};

export const imageUrl = (projectId: string, imageId: string) => `/projects/${projectId}/images/${imageId}`;
