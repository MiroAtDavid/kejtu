import { isTauri } from "@tauri-apps/api/core";
import { localDesignUrl } from "$lib/features/chat/file-links";

export function nativePages() {
  return isTauri() && /Linux/i.test(navigator.userAgent);
}

// A fresh context is mandatory on a public/local or local port change. The
// backend validates the address again and owns the corresponding proxy.
export function browserScope(url: string) {
  return localDesignUrl(url) ? new URL(url).origin : "public";
}

// GTK siblings are not clipped by CSS. Yield to dialogs, menus and other
// tabs rather than drawing over a trusted control or accepting a stray click.
export function placement(node: HTMLElement, visible: boolean) {
  const hide = { action: "hide" } as const;
  if (
    !visible ||
    document.hidden ||
    !node.isConnected ||
    document.querySelector('dialog[open], [aria-modal="true"]:not([hidden])')
  )
    return hide;
  const box = node.getBoundingClientRect();
  const x = Math.ceil(box.left),
    y = Math.ceil(box.top);
  const right = Math.floor(box.right),
    bottom = Math.floor(box.bottom);
  if (
    x < 0 ||
    y < 0 ||
    right > innerWidth ||
    bottom > innerHeight ||
    right - x < 8 ||
    bottom - y < 8
  )
    return hide;
  // The shell captures the drag above editors and iframes. Keep the native
  // page painted but pass pointer events through it until capture ends.
  const shield = document.querySelector(
    ".journal-grid > .document-resize-shield",
  );
  for (const left of [x + 2, (x + right) / 2, right - 3]) {
    for (const top of [y + 2, (y + bottom) / 2, bottom - 3]) {
      const hit = shield
        ? document
            .elementsFromPoint(left, top)
            .find((element) => element !== shield)
        : document.elementFromPoint(left, top);
      if (!hit || !node.contains(hit)) return hide;
    }
  }
  for (const panel of document.querySelectorAll(
    'details[open] > :not(summary), [role="menu"], [role="listbox"], [role="dialog"], [popover]',
  )) {
    if (panel.contains(node)) continue;
    const r = panel.getBoundingClientRect();
    if (
      r.width &&
      r.height &&
      r.right > x &&
      r.bottom > y &&
      r.left < right &&
      r.top < bottom
    )
      return hide;
  }
  return {
    action: "place",
    resizing: !!shield,
    x,
    y,
    width: right - x,
    height: bottom - y,
    screen_width: innerWidth,
    screen_height: innerHeight,
  } as const;
}

// The reader's page size outlives a page and a session; it is theirs, not
// the site's. Kept beside the window, never sent anywhere.
const ZOOM = "kejtu.browser.zoom";
export function storedZoom() {
  try {
    const level = Number(localStorage.getItem(ZOOM));
    return level >= 0.5 && level <= 3 ? level : 1;
  } catch {
    return 1;
  }
}
export function storeZoom(level: number) {
  try {
    if (level === 1) localStorage.removeItem(ZOOM);
    else if (level >= 0.5 && level <= 3)
      localStorage.setItem(ZOOM, String(Math.round(level * 1000) / 1000));
  } catch {
    // Without storage the size simply lasts for this page.
  }
}

/** What the reader is told when the page asked for something this tab does
 *  not do. Said once, in plain words, where silence used to be. */
/** A visit ended because the address is not a page; trying again won't help. */
export class Refused extends Error {}

export function refusal(what: string) {
  if (what === "form")
    return "This page wanted to send a form. Nothing was sent: pages here are for reading.";
  if (what === "file")
    return "That is a file, not a page, so it wasn't opened here.";
  return "That link can't be opened in this tab.";
}
