import { workspaceRequest } from "$lib/features/workspace/workspace";

export const CHAT_FILE = Symbol("Open file in Kejtu");
export type OpenChatFile = (path: string, group?: string[]) => Promise<void>;
export const OPEN_DESIGN = Symbol("Open local design in Browser");
export type OpenDesign = (url: string) => boolean;
// Only the transcript offers visits from replies and saved sources.
export const CHAT_BROWSER = Symbol("Browse beside chat");
export type ChatBrowser = { readonly open: OpenDesign | undefined };

/** Match the local origins supported by the sidebar. The backend checks them again. */
export function localDesignUrl(url: string) {
  const match =
    /^http:\/\/(?:localhost|127\.0\.0\.1):(\d{4,5})(?:[/?#]|$)/i.exec(url);
  if (!match || url.length > 2048) return false;
  const port = Number(match[1]);
  return port >= 1024 && port <= 65535 && port !== 1431;
}

export function imagePath(path: string) {
  return /\.(?:png|jpe?g|gif|webp|bmp|avif)$/i.test(path);
}

/** A local path is passed to the reader on click. It is never a WebView URL. */
export function localFilePath(value: unknown): string | null {
  if (
    typeof value !== "string" ||
    !value ||
    value.length > 8192 ||
    /[?#]/.test(value)
  )
    return null;
  let path = value;
  if (/^file:/i.test(path)) {
    const match = /^file:\/\/(?:localhost)?(\/[^/].*)$/i.exec(path);
    if (!match) return null;
    path = match[1].replace(/^\/([A-Za-z]:\/)/, "$1");
  }
  try {
    path = decodeURIComponent(path);
  } catch {
    return null;
  }
  if (/^[A-Za-z]:[\\/]/.test(path)) path = path.replaceAll("\\", "/");
  else if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(path)) return null;
  if (
    !path.trim() ||
    path.startsWith("//") ||
    /[\u0000-\u001f\u007f\\]/.test(path) ||
    path.split("/").includes("..") ||
    path.endsWith("/") ||
    path === "." ||
    new TextEncoder().encode(path).length > 4096
  )
    return null;
  return path;
}

/** Select a renderer for a link the native reader already identified as text. */
export function linkedPreviewFormat(path: string) {
  if (/\.html?$/i.test(path)) return "html";
  if (/\.(md|markdown)$/i.test(path)) return "markdown";
  return "text";
}

type Details = { path: string; size: number; version: string };
export type FilePreview = Details &
  (
    | {
        kind: "text" | "binary";
        content: string;
        offset: number;
        next_offset: number | null;
      }
    | { kind: "image"; mime: string }
    | {
        kind: "pdf";
        image: { mime_type: string; data: string };
        page: number;
        pages: number;
      }
    | { kind: "word" }
  );
export type ModuleFile = Details & {
  kind: "module";
  module: string;
  relative: string;
  code: boolean;
};
export function previewFile(
  conversation: string,
  path: string,
  options: {
    page?: number;
    offset?: number;
    version_id?: string;
    prefer_module?: boolean;
  } = {},
) {
  return workspaceRequest<FilePreview | ModuleFile>("materials.link", {
    conversation_id: conversation,
    path,
    ...options,
  });
}
