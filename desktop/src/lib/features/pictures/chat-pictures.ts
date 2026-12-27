import { writable, get } from "svelte/store";
import type { ChatPicture, Picture } from "$lib/api/wire.generated";
import { previewForChat } from "./pictures";

export const PICTURE_CHAT = Symbol("picture chat");
export type Choice =
  { action: "create" } | { action: "discuss" | "edit"; item: Picture };

// One owner per desktop window. The selection is never inferred from the
// last item in the collection, the open viewer, or the user's prose.
export function pictureChat(
  open: (id?: string) => void,
  settings: () => void,
  focus: () => void,
) {
  const available = writable(false);
  const choice = writable<Choice | null>(null);
  const viewer = writable<Picture | null>(null);
  const dock = writable<HTMLElement | null>(null);
  // Pictures the open conversation has shown, for the versions beside a
  // large picture. Never used to decide what is shared or edited.
  const seen = writable<ReadonlyMap<string, Picture>>(new Map());
  function show(id: string, item: Picture | null) {
    seen.update((old) => {
      const next = new Map(old);
      if (item) next.set(id, item);
      else next.delete(id);
      return next;
    });
  }
  // Only an edit approved here can move an ongoing discussion forward.
  // Browsing another version, reloading old cards or changing chat cannot.
  let pending: { id: string; source: Choice } | null = null;
  function approved(item: Picture) {
    const current = get(choice);
    if (
      item.turn_id &&
      current?.action === "discuss" &&
      current.item.id === item.parent_id
    ) {
      pending = { id: item.id, source: current };
      finished(item);
    }
  }
  function finished(item: Picture) {
    if (pending?.id !== item.id || item.status === "running") return;
    if (item.status === "ready" && pending.source === get(choice)) {
      choice.set({ action: "discuss", item });
    }
    pending = null;
  }
  // Chosen from the large view, the picture stays open while the message
  // about it is written.
  function choose(next: Choice | null, keepOpen = false) {
    pending = null;
    choice.set(next);
    if (!keepOpen) viewer.set(null);
    focus();
  }
  function accepted(sent?: ChatPicture) {
    if (!sent) return;
    const current = get(choice);
    if (sent.action === "create" && current?.action === "create")
      choice.set(null);
    if (
      sent.action === "edit" &&
      current?.action === "edit" &&
      current.item.id === sent.identity
    )
      choice.set({ action: "discuss", item: current.item });
  }
  function reset() {
    pending = null;
    choice.set(null);
    viewer.set(null);
    seen.set(new Map());
  }
  return {
    available,
    choice,
    viewer,
    dock,
    seen,
    show,
    open,
    settings,
    choose,
    reset,
    accepted,
    approved,
    finished,
  };
}
export type PictureChat = ReturnType<typeof pictureChat>;

export async function pictureArgument(
  selection: Choice | null,
  text: string,
  limit: number | null,
): Promise<ChatPicture | undefined> {
  if (!selection) return undefined;
  if (selection.action === "create") return { action: "create" };
  const item = selection.item;
  if (!item.sha256 || item.status !== "ready")
    throw Error("Select a finished picture.");
  const allowance = (limit ?? 0) - new TextEncoder().encode(text).length - 1;
  const preview = await previewForChat(item, allowance);
  return {
    action: selection.action,
    identity: item.id,
    sha256: item.sha256,
    preview,
  };
}
