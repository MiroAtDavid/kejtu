import { invoke } from "@tauri-apps/api/core";
import { request } from "$lib/api/client";
import type {
  Picture,
  PictureProvider,
  PictureSettings,
} from "$lib/api/wire.generated";
import { queuedImage } from "../chat/images";
import { writable } from "svelte/store";

export const updated = writable<{ id: string; picture: Picture | null } | null>(
  null,
);
export const providerNames: Record<PictureProvider, string> = {
  google: "Google Gemini",
  openai: "OpenAI",
  openrouter: "OpenRouter",
};
export const examples: Record<PictureProvider, string[]> = {
  openrouter: [
    "google/gemini-nano-banana-2.1",
    "google/gemini-nano-banana-3",
    "google/gemini-3-pro-image",
  ],
  openai: ["gpt-image-2.5-flare", "gpt-image-2.5-sunburst", "gpt-image-2"],
  google: ["gemini-nano-banana-2.1", "gemini-nano-banana-3"],
};
export function message(e: unknown) {
  return e instanceof Error
    ? e.message
    : typeof e === "string"
      ? e
      : "This picture is unavailable.";
}
// For reading only: "google/gemini-nano-banana-2.1" is shown as
// "Gemini Nano Banana 2.1". Requests always carry the exact model.
export function modelName(model: string) {
  return model
    .slice(model.lastIndexOf("/") + 1)
    .split("-")
    .filter(Boolean)
    .map((word) =>
      word === "gpt" ? "GPT" : word.charAt(0).toUpperCase() + word.slice(1),
    )
    .join(" ");
}
export function price(cost: number) {
  return cost > 0 && cost < 0.01
    ? "$" + cost.toLocaleString("en-US", { maximumSignificantDigits: 1 })
    : "$" + cost.toFixed(2);
}
export function shape(p: Picture) {
  return (p.width || 1) / (p.height || 1);
}

// A chat card can be left and opened again while its picture is being made.
// The time shown is how long this window has seen the request run.
const running = new Map<string, number>();
export function runningFor(id: string, now = Date.now()) {
  if (!running.has(id)) running.set(id, now);
  const seconds = Math.max(0, Math.floor((now - running.get(id)!) / 1000));
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}

// All made versions around one picture, oldest first. Edits of the same
// original belong together even when one started from an older version.
export function versions(item: Picture, others: Iterable<Picture>, most = 6) {
  const known = new Map([...others, item].map((p) => [p.id, p]));
  const family = new Set([item.id]);
  for (let before = 0; before !== family.size;) {
    before = family.size;
    for (const p of known.values()) {
      if (!p.parent_id) continue;
      if (family.has(p.id) || family.has(p.parent_id)) {
        family.add(p.id);
        family.add(p.parent_id);
      }
    }
  }
  const list = [...known.values()]
    .filter((p) => family.has(p.id) && p.status === "ready")
    .sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
  const at = list.findIndex((p) => p.id === item.id);
  const from = Math.max(0, Math.min(at, list.length - most));
  return list.slice(from, from + most);
}

export function ready(settings: PictureSettings | null) {
  return (
    settings &&
    settings.mode !== "off" &&
    settings.connected.includes(settings.provider)
  );
}
export function description(p: Picture) {
  return p.status === "running"
    ? "Creating picture…"
    : p.status === "draft"
      ? "Review picture request"
      : p.status === "ready"
        ? "Created picture"
        : p.status === "interrupted"
          ? "Request interrupted"
          : "Picture unavailable";
}

// Sequential reads leave the shared native frame size and chat budget untouched.
export async function pixels(
  p: Picture,
  stillNeeded: () => boolean = () => true,
) {
  if (
    !p.bytes ||
    !p.sha256 ||
    !p.mime ||
    p.status !== "ready" ||
    p.bytes > 24 * 1024 * 1024
  )
    throw Error("No saved original.");
  const data = new Uint8Array(p.bytes);
  const parts: string[] = [];
  for (let offset = 0; offset < data.length;) {
    if (!stillNeeded()) throw Error("Picture view closed.");
    const part = await request("pictures.read", { identity: p.id, offset });
    const bytes = atob(part.data);
    if (
      !bytes.length ||
      part.next_offset !== offset + bytes.length ||
      part.next_offset > data.length ||
      (part.next_offset < data.length && bytes.length % 3 !== 0)
    )
      throw Error("Incomplete picture.");
    for (let i = 0; i < bytes.length; i++)
      data[offset + i] = bytes.charCodeAt(i);
    parts.push(part.data);
    offset = part.next_offset;
  }
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  if (
    Array.from(digest, (b) => b.toString(16).padStart(2, "0")).join("") !==
    p.sha256
  )
    throw Error("Picture integrity check failed.");
  return parts.join("");
}

// The picture looked at last stays ready, so opening it again, or resting the
// pointer on it first, costs nothing when it is clicked.
let last: { id: string; read: Promise<string> } | null = null;
export function original(p: Picture) {
  if (last?.id === p.id) return last.read;
  const read = queuedImage(
    async () => "data:" + p.mime + ";base64," + (await pixels(p)),
  );
  last = { id: p.id, read };
  read.catch(() => {
    if (last?.read === read) last = null;
  });
  return read;
}

// Small copies survive a change of page. Without them the wall would read and
// check every original again each time it comes back.
const SMALL = 36;
const small = new Map<string, string>();
export function keptThumbnail(p: Picture) {
  return p.sha256 ? small.get(p.id) : undefined;
}
updated.subscribe((event) => {
  if (!event || event.picture) return;
  small.delete(event.id);
  if (last?.id === event.id) last = null;
});

/** Every known version around one picture, with the parents it still has. */
export async function relatives(
  item: Picture,
  known: ReadonlyMap<string, Picture>,
  read: Map<string, Picture>,
) {
  let first = item;
  for (let step = 0; first.parent_id && step < 12; step++) {
    const id: string = first.parent_id;
    let parent = known.get(id) ?? read.get(id);
    if (!parent) {
      // A removed version ends the row there.
      parent = await request("pictures.get", { identity: id }).catch(
        () => undefined,
      );
      if (!parent) break;
      read.set(id, parent);
    }
    first = parent;
  }
  return versions(item, [...read.values(), ...known.values()]);
}

export async function saveOriginal(p: Picture) {
  return invoke("save_picture_copy", {
    name: "Kejtu-" + p.created_at.slice(0, 10) + "-" + p.id.slice(0, 6),
    data: await pixels(p),
  });
}

// The soft light behind a large picture is the picture itself, ten pixels
// wide and stretched. Nothing has to be blurred while the page scrolls.
export async function light(src: string) {
  const img = new Image();
  img.src = src;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 10;
  canvas.getContext("2d")?.drawImage(img, 0, 0, 10, 10);
  return canvas.toDataURL("image/png");
}

// Render only verified local bytes. A visual copy goes to the chat model
// for this request. Generation and saving always use the local original.
export function previewForChat(p: Picture, allowance: number) {
  return queuedImage(async () => {
    const img = new Image();
    img.src = "data:" + p.mime + ";base64," + (await pixels(p));
    await img.decode();
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    if (!ctx || !img.naturalWidth || !img.naturalHeight)
      throw Error("Could not read the selected picture.");
    for (const edge of [1024, 768, 512, 384, 256]) {
      const scale = Math.min(
        1,
        edge / Math.max(img.naturalWidth, img.naturalHeight),
      );
      canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const copy = canvas.toDataURL("image/jpeg", 0.88);
      if (
        copy.length <= Math.min(allowance, 1866692) &&
        copy.startsWith("data:image/")
      )
        return copy;
    }
    throw Error(
      "This message has no room for a picture preview. Shorten the message or remove the picture.",
    );
  });
}

export function thumbnail(p: Picture, alive: () => boolean) {
  return queuedImage(async () => {
    const kept = keptThumbnail(p);
    if (kept) return kept;
    const img = new Image();
    img.src = "data:" + p.mime + ";base64," + (await pixels(p, alive));
    await img.decode();
    if (!alive() || !img.naturalWidth || !img.naturalHeight)
      throw Error("Could not display this picture.");
    const canvas = document.createElement("canvas");
    const scale = Math.min(
      1,
      768 / Math.max(img.naturalWidth, img.naturalHeight),
    );
    canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
    const context = canvas.getContext("2d");
    if (!context) throw Error("Could not show a preview.");
    context.drawImage(img, 0, 0, canvas.width, canvas.height);
    const copy = canvas.toDataURL("image/png");
    small.set(p.id, copy);
    if (small.size > SMALL) small.delete(small.keys().next().value!);
    return copy;
  });
}
