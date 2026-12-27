/**
 * An item's own page takes the place of a list that may have been scrolled far
 * down: start the new page at the top of whatever scrolls it, where every
 * collection page starts.
 */
export function toPageTop(node: HTMLElement | undefined) {
  pageScroller(node)?.scrollTo?.({ top: 0 });
}
/** Whatever scrolls this page. */
export function pageScroller(node: HTMLElement | undefined): Element | null {
  if (!node) return null;
  let scroller = node.parentElement;
  while (
    scroller &&
    !/(auto|scroll)/.test(getComputedStyle(scroller).overflowY)
  )
    scroller = scroller.parentElement;
  return scroller ?? node.ownerDocument.scrollingElement;
}
