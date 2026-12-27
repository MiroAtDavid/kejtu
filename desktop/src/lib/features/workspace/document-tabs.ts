import type { Source } from "./workspace";
import type { PreviewLink } from "./html-preview";
import type { GalleryLink } from "../chat/images";

export type ChatPane =
  | { kind: "pictures" }
  | { kind: "images"; gallery: GalleryLink }
  | { kind: "browser"; visit?: { url: string } };

export type OpenDocument = {
  id: number;
  file: string;
  lookupFile?: string;
  kind: "reader" | "md" | "docx" | "code" | "preview" | ChatPane["kind"];
  chat?: string;
  gallery?: GalleryLink;
  visit?: { url: string };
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
