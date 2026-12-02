/**
 * One soft highlight for a navigation list or a group of filter chips.
 * The controls keep their own selection state; this only draws the shared
 * background so moving between choices shows where you went.
 * It follows controls that appear, disappear, wrap or scroll, and it never
 * moves focus, changes layout or blocks input.
 */
export function navIndicator(node: HTMLElement, selector: string) {
  const marker = document.createElement("span");
  marker.className = "nav-indicator";
  marker.setAttribute("aria-hidden", "true");
  node.prepend(marker);
  node.classList.add("has-nav-indicator");
  if (getComputedStyle(node).position === "static")
    node.style.position = "relative";

  const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)");
  const frame =
    window.requestAnimationFrame?.bind(window) ??
    ((callback: FrameRequestCallback) =>
      window.setTimeout(() => callback(performance.now()), 16));
  const cancelFrame =
    window.cancelAnimationFrame?.bind(window) ?? window.clearTimeout;
  let shown = false;
  let pending = 0;
  let observedTarget: HTMLElement | null = null;

  function place() {
    pending = 0;
    // A renderer can clear all children when a filtered list becomes empty.
    // Keep our decorative node attached when its rows return; the selected
    // rows stay transparent because this action owns their shared background.
    if (marker.parentNode !== node) {
      node.prepend(marker);
      shown = false;
    }
    const target = node.querySelector<HTMLElement>(selector);
    // A chip can change width without its group changing size (e.g. font metrics).
    if (sizes && target !== observedTarget) {
      if (observedTarget) sizes.unobserve(observedTarget);
      if (target) sizes.observe(target, { box: "border-box" });
      observedTarget = target;
    }
    // A hidden row (collapsed sidebar, compact layout) has no box to follow.
    if (!target || !target.getClientRects().length) {
      marker.style.opacity = "0";
      shown = false;
      return;
    }
    const host = node.getBoundingClientRect();
    const box = target.getBoundingClientRect();
    // Appearing (first paint, or after Home/Settings had no current row) jumps
    // into place and only fades in; moving between rows slides.
    const instant = !shown || reducedMotion?.matches;
    if (instant)
      marker.style.transition = reducedMotion?.matches
        ? "none"
        : "opacity var(--ke-motion-base) var(--ke-motion-ease)";
    marker.style.transform = `translate(${box.left - host.left - node.clientLeft + node.scrollLeft}px, ${box.top - host.top - node.clientTop + node.scrollTop}px)`;
    marker.style.width = `${box.width}px`;
    marker.style.height = `${box.height}px`;
    marker.style.borderRadius = getComputedStyle(target).borderRadius;
    marker.style.opacity = "1";
    if (instant) {
      void marker.offsetWidth;
      marker.style.transition = "";
    }
    shown = true;
  }
  function schedule() {
    if (pending) return;
    pending = frame(place);
  }

  // Only state and structure changes matter; the marker's own style writes are
  // not observed, so placing it never schedules another placement.
  const mutations = new MutationObserver(schedule);
  mutations.observe(node, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: [
      "class",
      "aria-current",
      "aria-pressed",
      "hidden",
      "disabled",
    ],
  });
  const sizes =
    typeof ResizeObserver === "undefined" ? null : new ResizeObserver(schedule);
  sizes?.observe(node);
  window.addEventListener("resize", schedule);
  place();

  return {
    update(next: string) {
      selector = next;
      schedule();
    },
    destroy() {
      if (pending) cancelFrame(pending);
      mutations.disconnect();
      sizes?.disconnect();
      window.removeEventListener("resize", schedule);
      marker.remove();
      node.classList.remove("has-nav-indicator");
    },
  };
}
