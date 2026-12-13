import { identity } from "$lib/api/client";
import {
  checkImageCapacity,
  draftImages,
  imageAllowance,
  validateDraftImage,
  withImages,
} from "$lib/features/chat/images";
import { workspaceRequest } from "./workspace";

export const PREVIEW_CHAT = Symbol("html-preview-chat");
export const PREVIEW_REFRESH = Symbol("refresh displayed project design");
export type PreviewImage = { path: string; image: string };
export type CapturePreview = (
  allowance: (path: string) => number,
) => Promise<PreviewImage>;
export type ShowPreview = (capture: CapturePreview) => Promise<void>;

function captionedDraft(draft: string, path: string) {
  const parts = draftImages(draft);
  // A browser capture has no file path. Preserve the user's words verbatim.
  if (!path) return parts;
  const caption = "Preview of " + path;
  const text = parts.text ? parts.text + "\n\n" + caption : caption;
  return { text, images: parts.images };
}

export function previewImageAllowance(
  draft: string,
  path: string,
  maximum: number | null,
) {
  if (maximum === null) return 0;
  const { text, images } = captionedDraft(draft, path);
  const existing = images.reduce((size, image) => size + image.length + 1, 0);
  return imageAllowance(text, 1, maximum - existing);
}

export function withPreviewImage(
  draft: string,
  frame: PreviewImage,
  maximum: number | null,
) {
  validateDraftImage(frame.image);
  const { text, images } = captionedDraft(draft, frame.path);
  images.push(frame.image);
  checkImageCapacity(
    text,
    images.map((image) => image.length),
    maximum,
  );
  return withImages(text, images);
}

export type PreviewFrame = {
  width: number;
  height: number;
  path: string;
  image?: string;
  url?: string;
  back?: boolean;
  forward?: boolean;
};
export function browserSession() {
  const session = identity();
  return (data: PreviewEvent) =>
    workspaceRequest<PreviewFrame>("browser.control", { session, data });
}

export function browserAddress(input: string) {
  const raw = input.trim();
  if (!raw || /[\s\\]/.test(raw)) return "";
  const address = /^(localhost|127\.0\.0\.1):\d+/i.test(raw)
    ? "http://" + raw
    : /^[a-z][a-z0-9+.-]*:/i.test(raw)
      ? raw
      : "https://" + raw;
  try {
    const url = new URL(address);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.href.length > 2048
    )
      return "";
    return url.href;
  } catch {
    return "";
  }
}
export type PreviewEvent = { action: string; [key: string]: string | number };

// Only combine adjacent input that hasn't reached Chromium yet. Never move
// input across a click, a navigation, a change of viewport or a change of target.
export function mergePreviewInput(pending: PreviewEvent, next: PreviewEvent) {
  if (pending.action !== next.action) return false;
  switch (next.action) {
    case "resize":
      Object.assign(pending, next);
      return true;
    case "text": {
      const text = String(pending.text) + next.text;
      if (text.length > 256) return false;
      pending.text = text;
      return true;
    }
    case "scroll": {
      if (pending.x !== next.x || pending.y !== next.y) return false;
      const dx = Number(pending.dx) + Number(next.dx);
      const dy = Number(pending.dy) + Number(next.dy);
      if (
        Math.abs(dx) > 16384 ||
        Math.abs(dy) > 16384 ||
        Number(pending.dx) * Number(next.dx) < 0 ||
        Number(pending.dy) * Number(next.dy) < 0
      )
        return false;
      pending.dx = dx;
      pending.dy = dy;
      return true;
    }
    case "pointer":
      if (pending.phase !== "move" || next.phase !== "move") return false;
      Object.assign(pending, next);
      return true;
    default:
      return false;
  }
}

export type PreviewLink = {
  conversation: string;
  path: string;
  version: string;
};

export function previewSession(
  courseId: string,
  file: string,
  link?: PreviewLink,
) {
  const session = identity();
  return (data: PreviewEvent) =>
    workspaceRequest<PreviewFrame>("materials.preview", {
      ...(link
        ? { conversation_id: link.conversation }
        : { course_id: courseId }),
      path: link?.path ?? file,
      session,
      data,
    });
}
