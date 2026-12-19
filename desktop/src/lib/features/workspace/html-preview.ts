import { identity } from "$lib/api/client";
import { webUrl } from "$lib/api/web-links";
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
type SharedPage =
  PreviewImage | { quote: string; image?: string } | { url: string };
/** `quote` names words that will go in with the picture, so its room is
 *  counted after them. */
export type CapturePreview = (
  allowance: (path: string, quote?: string) => number,
) => Promise<SharedPage>;
export type ShowPreview = (capture: CapturePreview) => Promise<void>;

function captionedDraft(draft: string, path: string) {
  const parts = draftImages(draft);
  // A browser capture has no file path. Preserve the user's words verbatim.
  if (!path) return parts;
  const caption = "Preview of " + path;
  const text = parts.text ? parts.text + "\n\n" + caption : caption;
  return { text, images: parts.images };
}

// Quote every line, including anything resembling a draft image. Never
// infer a link, page title, or send intent from untrusted page text.
function quoted(text: string, quote: string) {
  const lines = quote.replace(/\r\n?/g, "\n").replace(/^/gm, "> ");
  // One empty line before the quote, however the draft ends: a quote leaves
  // the draft on a fresh line, and the next one would stack the gaps.
  const before = text.replace(/\n+$/, "");
  return (before ? before + "\n\n" : "") + lines + "\n\n";
}

export function previewImageAllowance(
  draft: string,
  path: string,
  maximum: number | null,
  quote = "",
) {
  if (maximum === null) return 0;
  const parts = quote ? draftImages(draft) : captionedDraft(draft, path);
  const text = quote ? quoted(parts.text, quote) : parts.text,
    images = parts.images;
  const existing = images.reduce((size, image) => size + image.length + 1, 0);
  return imageAllowance(text, 1, maximum - existing);
}

export function withPreviewImage(
  draft: string,
  frame: SharedPage,
  maximum: number | null,
) {
  if ("url" in frame) {
    if (!webUrl(frame.url) || !browserAddress(frame.url))
      throw Error("This page address cannot be shared.");
    const { text, images } = draftImages(draft);
    const next = withImages(
      (text ? text + "\n\n" : "") + frame.url + "\n\n",
      images,
    );
    if (maximum === null || new TextEncoder().encode(next).length > maximum)
      throw Error("This link won't fit in your draft.");
    return next;
  }
  if ("quote" in frame) {
    if (!frame.quote.trim() || frame.quote.length > 8000)
      throw Error("Select up to 8,000 characters on the page first.");
    const { text, images } = draftImages(draft);
    const words = quoted(text, frame.quote);
    if (frame.image) {
      // A part of the page the reader pointed at: its words, then how it looks.
      validateDraftImage(frame.image);
      images.push(frame.image);
      checkImageCapacity(
        words,
        images.map((image) => image.length),
        maximum,
      );
      return withImages(words, images);
    }
    const next = withImages(words, images);
    if (maximum === null || new TextEncoder().encode(next).length > maximum)
      throw Error("This selection won't fit in your draft. Select less text.");
    return next;
  }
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
// The search page needs no scripts, forms or background requests of its own,
// so it reads the same in the live view and in compatibility mode.
const SEARCH = "https://html.duckduckgo.com/html/?q=";

/** What the address field means: an address where it reads as one, otherwise
 *  the words themselves, looked up on the search page. */
export function browserDestination(input: string) {
  const raw = input.trim();
  if (!raw) return "";
  if (!/\s/.test(raw)) {
    // "scheme://" is an address or nothing. Never hand it to a search.
    if (
      /^[a-z][a-z0-9+.-]*:\/\//i.test(raw) ||
      /^(localhost|127\.0\.0\.1)(:\d+)?([/?#]|$)/i.test(raw) ||
      /^[^/?#:@]+\.[^\d\W][\w-]+(:\d+)?([/?#]|$)/iu.test(raw) ||
      /^\d{1,3}(\.\d{1,3}){3}(:\d+)?([/?#]|$)/.test(raw)
    )
      return browserAddress(raw);
  }
  const url = SEARCH + encodeURIComponent(raw);
  return url.length > 2048 ? "" : url;
}

/** The site a loaded address belongs to, as the resting address field shows
 *  it. An unencrypted public site keeps its scheme in view. */
export function browserSite(address: string) {
  try {
    const url = new URL(address);
    if (!["http:", "https:"].includes(url.protocol)) return "";
    const local = /^(localhost|127\.0\.0\.1)$/.test(url.hostname);
    return (url.protocol === "http:" && !local ? "http://" : "") + url.host;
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
