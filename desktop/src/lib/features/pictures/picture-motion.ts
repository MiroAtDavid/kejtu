/**
 * A picture grows out of the place where it was clicked and shrinks back into
 * it. One copy above the page moves, by transform alone, so neither the page
 * nor the full original has to be laid out or decoded on the way.
 */
const TIMING = { duration: 300, easing: "cubic-bezier(0.2, 0, 0, 1)" };
/** A copy nobody receives leaves by itself. */
const WAIT = 1500;

type Box = { left: number; top: number; width: number; height: number };
export type Flight = {
  id: string;
  node: HTMLImageElement;
  box: Box;
  timer: ReturnType<typeof setTimeout>;
  target?: HTMLElement;
};
let flight: Flight | null = null;

function box(node: Element): Box {
  const { left, top, width, height } = node.getBoundingClientRect();
  return { left, top, width, height };
}
function place(node: HTMLElement, at: Box) {
  for (const side of ["left", "top", "width", "height"] as const)
    node.style[side] = at[side] + "px";
}
function pause(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms));
}
function still() {
  return (
    typeof Element.prototype.animate !== "function" ||
    !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
  );
}
function end(done: Flight | null) {
  if (!done) return;
  clearTimeout(done.timer);
  if (done.target) done.target.style.visibility = "";
  done.node.remove();
  if (flight === done) flight = null;
}
function fade(done: Flight) {
  clearTimeout(done.timer);
  if (flight === done) flight = null;
  done.node.animate([{ opacity: 1 }, { opacity: 0 }], 140).onfinish = () =>
    end(done);
}

/** Take the picture off the page where it is now. False: no motion here. */
export function lift(id: string, from: Element | null | undefined) {
  const before = flight;
  const image =
    from instanceof HTMLImageElement ? from : from?.querySelector("img");
  // Clicked again on the way: continue from where the copy is.
  const start =
    before?.id === id ? box(before.node) : from ? box(from) : undefined;
  if (still() || !image?.src || !start?.width || !start.height) {
    end(before);
    return false;
  }
  const node = document.createElement("img");
  node.src = before?.id === id ? before.node.src : image.src;
  node.alt = "";
  node.decoding = "sync";
  node.setAttribute("aria-hidden", "true");
  node.className = "picture-on-the-way";
  Object.assign(node.style, {
    position: "fixed",
    zIndex: "40",
    objectFit: "cover",
    borderRadius: "10px",
    pointerEvents: "none",
    transformOrigin: "0 0",
    willChange: "transform",
  });
  place(node, start);
  document.body.append(node);
  end(before);
  const next: Flight = {
    id,
    node,
    box: start,
    timer: setTimeout(() => fade(next), WAIT),
  };
  flight = next;
  return true;
}

/** The movement that is on its way to a new place, if there is one. */
export function expected(id: string) {
  return flight?.id === id ? flight : null;
}

/**
 * Bring the copy to where the picture belongs now, then show the real one.
 * Chat and Gallery can both show the same picture: a place that waited for an
 * earlier movement passes it as `own` and never takes over a later one.
 */
export async function land(
  id: string,
  target: HTMLElement | null | undefined,
  own?: Flight,
) {
  const current = flight;
  if (!current || current.id !== id || (own && own !== current)) return false;
  if (current.target) {
    current.target.style.visibility = "";
    current.target = undefined;
  }
  const to = target?.isConnected ? box(target) : undefined;
  if (
    !target ||
    !to?.width ||
    !to.height ||
    to.top >= innerHeight ||
    to.top + to.height <= 0
  ) {
    fade(current);
    return false;
  }
  clearTimeout(current.timer);
  current.target = target;
  target.style.visibility = "hidden";
  // Lay the copy out at its larger size, so it is never enlarged from a
  // small one.
  const from = current.box;
  const large = to.width >= from.width ? to : from;
  const at = (b: Box) =>
    `translate(${b.left - large.left}px, ${b.top - large.top}px) scale(${b.width / large.width}, ${b.height / large.height})`;
  place(current.node, large);
  const motion = current.node.animate(
    [{ transform: at(from) }, { transform: at(to) }],
    { ...TIMING, fill: "forwards" },
  );
  await Promise.race([
    motion.finished.catch(() => {}),
    pause(TIMING.duration + 500),
  ]);
  // The copy stays until the picture underneath can be painted.
  for (let step = 0; step < 60 && flight === current; step++) {
    const image =
      target instanceof HTMLImageElement ? target : target.querySelector("img");
    if (!target.isConnected || (image?.complete && image.naturalWidth)) break;
    await pause(16);
  }
  const arrived = flight === current;
  end(current);
  return arrived;
}
