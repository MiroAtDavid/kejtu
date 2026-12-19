import { invoke, isTauri } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";

export type ImageDrop = {
  kind: "over" | "drop" | "leave";
  x: number;
  y: number;
  token: string | null;
  count: number;
  error: string | null;
};

export function nativeImageInput(): boolean {
  return isTauri();
}

export function nativeClipboardFallback(): boolean {
  return isTauri() && /Linux/i.test(navigator.userAgent);
}

type ClipboardPaste = { kind: "text" | "image"; value: string };

/** Clipboard access is requested only by an explicit paste in the composer. */
export function readComposerClipboard(
  preferText: boolean,
): Promise<ClipboardPaste | null> {
  return invoke("read_composer_clipboard", { preferText });
}

/** Tokens originate in an actual OS drop; callers cannot supply a file path. */
export function droppedImage(
  token: string,
  index: number,
): Promise<string | null> {
  return invoke("read_dropped_image", { token, index });
}

export function listenImageDrops(
  handler: (drop: ImageDrop) => void,
): Promise<UnlistenFn> {
  if (!isTauri()) return Promise.resolve(() => {});
  return listen<ImageDrop>("kejtu-image-input", ({ payload }) =>
    handler(payload),
  );
}
