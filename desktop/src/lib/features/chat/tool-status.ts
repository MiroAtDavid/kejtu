import type { RecentTool } from "$lib/api/wire.generated";
import { readableName } from "$lib/features/settings/shelf-names";
import { actionLabel } from "./action-label";

const HOLD_MS = 3000;

function sameTool(a: RecentTool, b: RecentTool) {
  return (
    a.operation === b.operation &&
    a.action === b.action &&
    a.connection === b.connection &&
    a.skill === b.skill
  );
}

function label(tool: RecentTool) {
  if (tool.operation === "web_read" && tool.count > 1)
    return "Reading web pages…";
  return actionLabel(tool) ?? `${readableName(tool.operation)}…`;
}

/** The native stream repeats its rolling window on every poll. Pace only the
 * status text, and discard pending labels when their turn leaves the screen. */
export function toolStatus(show: (text: string | undefined) => void) {
  let owner = "";
  let previous: RecentTool[] = [];
  let pending: RecentTool[] = [];
  let current: RecentTool | undefined;
  let timer: ReturnType<typeof setTimeout>;

  function display(tool: RecentTool | undefined) {
    clearTimeout(timer);
    current = tool;
    show(tool && label(tool));
    if (tool) timer = setTimeout(() => display(pending.shift()), HOLD_MS);
  }
  function clear() {
    previous = [];
    pending = [];
    display(undefined);
  }

  function observe(turn: string, tools: RecentTool[]) {
    if (turn !== owner || !tools.length) {
      clear();
      owner = turn;
    }
    if (!tools.length) return;
    // Consecutive dispatches of the same tool grow the final group's count.
    // Older groups may slide off the front between two polls.
    let overlap = Math.min(previous.length, tools.length);
    while (
      overlap &&
      !previous
        .slice(-overlap)
        .every(
          (old, i) =>
            sameTool(old, tools[i]) &&
            (old.count === tools[i].count ||
              (i === overlap - 1 && old.count < tools[i].count)),
        )
    )
      overlap--;
    if (
      overlap &&
      tools[overlap - 1].count !== previous[previous.length - 1].count
    ) {
      const updated = tools[overlap - 1];
      if (pending.length) pending[pending.length - 1] = updated;
      else display(updated);
    }
    pending.push(...tools.slice(overlap));
    // Never build a backlog beyond the stream's own recent dispatch window.
    pending = pending.slice(-tools.length);
    previous = tools;
    if (!current && pending.length) display(pending.shift());
  }

  return { observe, clear };
}
