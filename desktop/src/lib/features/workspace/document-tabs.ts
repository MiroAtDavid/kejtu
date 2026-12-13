import type { Source } from "./workspace";
import type { PreviewLink } from "./html-preview";
import type { GalleryLink } from "../chat/images";

export type ChatPane =
  | { kind: "images"; gallery: GalleryLink }
  | { kind: "browser"; visit?: { url: string } };

import type { ShellJob } from "$lib/api/wire.generated";

/** A user-selected group, not a subscription to every subsequent command. */
export type ShellLink = {
  conversation: string;
  revision: string;
  turn: string;
  jobs: ShellJob[];
};

export type OpenDocument = {
  id: number;
  file: string;
  lookupFile?: string;
  kind:
    "reader" | "md" | "docx" | "code" | "preview" | "shell" | ChatPane["kind"];
  chat?: string;
  gallery?: GalleryLink;
  visit?: { url: string };
  shell?: ShellLink;
  preview?: PreviewLink;
  label?: string;
  source?: Source;
  dirty: boolean;
};
export function reorderDocuments(
  ids: number[],
  id: number,
  target: number,
  after: boolean,
): number[] {
  if (id === target || !ids.includes(id) || !ids.includes(target)) return ids;
  const remaining = ids.filter((item) => item !== id);
  remaining.splice(remaining.indexOf(target) + Number(after), 0, id);
  return remaining;
}
