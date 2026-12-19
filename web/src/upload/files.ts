export const ACCEPT = ".jpg,.jpeg,.png,.webp,.bmp";

const MAX_FILES = 100;
const MAX_BYTES = 64 * 1024 * 1024;

export const sortByName = (files: File[]): File[] =>
  [...files].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" }) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));

export function takeBatch(pending: File[]): File[] {
  let count = 0;
  let bytes = 0;
  while (count < pending.length && count < MAX_FILES) {
    const size = pending[count]?.size ?? 0;
    if (count > 0 && bytes + size > MAX_BYTES) break;
    bytes += size;
    count += 1;
  }
  return pending.splice(0, count);
}

export const hasFiles = (dt: DataTransfer | null): boolean => !!dt && Array.from(dt.types).includes("Files");

const fileOf = (entry: FileSystemFileEntry) => new Promise<File>((resolve, reject) => entry.file(resolve, reject));

async function readAll(dir: FileSystemDirectoryEntry): Promise<FileSystemEntry[]> {
  const reader = dir.createReader();
  const all: FileSystemEntry[] = [];
  for (;;) {
    const chunk = await new Promise<FileSystemEntry[]>((resolve, reject) => reader.readEntries(resolve, reject));
    if (chunk.length === 0) return all;
    all.push(...chunk);
  }
}

async function walk(dir: FileSystemDirectoryEntry): Promise<File[]> {
  const found: File[] = [];
  for (const entry of await readAll(dir)) {
    if (entry.isDirectory) found.push(...(await walk(entry as FileSystemDirectoryEntry)));
    else if (entry.isFile) found.push(await fileOf(entry as FileSystemFileEntry));
  }
  return found;
}

export function collectDropped(dt: DataTransfer): Promise<File[]> {
  const direct: File[] = [];
  const folders: FileSystemDirectoryEntry[] = [];
  if (dt.items.length === 0) direct.push(...Array.from(dt.files));
  for (const item of Array.from(dt.items)) {
    if (item.kind !== "file") continue;
    const entry = item.webkitGetAsEntry?.() ?? null;
    if (entry?.isDirectory) {
      folders.push(entry as FileSystemDirectoryEntry);
      continue;
    }
    const file = item.getAsFile();
    if (file) direct.push(file);
  }
  return Promise.all(folders.map((f) => walk(f).catch(() => []))).then((nested) => [...direct, ...nested.flat()]);
}
