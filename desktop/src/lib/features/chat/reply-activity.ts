import type { Inspection, Results, Turn } from "$lib/api/wire.generated";
import { readableName } from "$lib/features/settings/shelf-names";

export type Operation = Extract<Inspection, { kind: "tool_delivery" }>;
export type ReadInspection = (
  id: string,
  cursor: string | null,
  section?: "activity" | "context",
) => Promise<Results["turn.inspect"]>;

export function duration(ms: number) {
  if (ms < 1000) return "<1s";
  const seconds = Math.floor(ms / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  return minutes < 60
    ? `${minutes}m ${seconds % 60}s`
    : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}

export function worked(turn: Turn) {
  const ms =
    Date.parse(turn.finished_at ?? "") - Date.parse(turn.created_at ?? "");
  return Number.isFinite(ms) && ms >= 0
    ? `Worked for ${duration(ms)}`
    : "Activity";
}

function category(row: Operation) {
  if (row.name === "exec" || row.name === "process") return "commands";
  if (row.name === "web_read" || row.name === "web_search") return "web";
  return "tools";
}

// Group only adjacent operations. A public progress update always starts a
// new block, including when both sides of the update used the same tool.
export function groupActivity(rows: Operation[]) {
  const groups: { kind: string; rows: Operation[] }[] = [];
  for (const row of rows) {
    const kind = category(row);
    const last = groups.at(-1);
    if (!last || row.progress || last.kind !== kind)
      groups.push({ kind, rows: [row] });
    else last.rows.push(row);
  }
  return groups;
}

export function groupLabel(
  group: ReturnType<typeof groupActivity>[number],
  live: boolean,
) {
  const active = group.rows.some((row) => isRunning(row, live));
  if (group.kind === "commands") {
    if (active) return "Running commands";
    if (
      group.rows.some(
        (row) => row.name === "exec" && row.command_status === "completed",
      )
    )
      return "Ran commands";
    return "Commands";
  }
  return group.kind === "web" ? "Web activity" : "Tool calls";
}

function isRunning(row: Operation, live: boolean) {
  // A saved 'running' observation cannot establish current process liveness.
  return (
    Boolean(row.job && row.command_status === "running") ||
    (live && row.state === "started" && !row.command_status)
  );
}
// Archived workspace calls retain their original protocol name.
export function activityToolName(name: string) {
  return name === "university" ? "Projects" : name;
}

export function operationLabel(row: Operation, live: boolean) {
  if (row.name === "process")
    return row.number ? `Checked command ${row.number}` : "Command check";
  if (row.name !== "exec") return readableName(activityToolName(row.name));
  const name =
    row.command_hint ??
    { test: "tests", build: "build", git: "Git", other: "command" }[
      row.workload ?? "other"
    ];
  const number = row.number ?? row.ordinal;
  const subject =
    row.command_hint || name !== "command" ? name : `command ${number}`;
  if (isRunning(row, live)) return `Running ${subject}`;
  if (row.command_status === "timed_out") return `Timed out · ${subject}`;
  if (row.command_status === "stopped") return `Stopped · ${subject}`;
  if (
    row.command_status === "not_started" ||
    row.outcome === "not_executed" ||
    row.outcome === "rejected"
  )
    return `Didn’t run · ${subject}`;
  if (row.signal || row.exit_code) return `Command failed · ${subject}`;
  if (row.command_status === "completed") return `Ran ${subject}`;
  return `Command ${number}`;
}

export function receipt(row: Operation, live: boolean) {
  const result = row.signal
    ? `Signal ${row.signal}`
    : row.exit_code != null
      ? `Exit ${row.exit_code}`
      : row.command_status === "running"
        ? "Running at last check"
        : (row.command_status ??
          row.outcome ??
          (row.state === "started" && !live ? "No result recorded" : ""));
  return [
    result.replaceAll("_", " "),
    row.elapsed_ms != null ? duration(row.elapsed_ms) : "",
    row.state === "submitted"
      ? "Result sent to model"
      : row.state === "prepared"
        ? "Result prepared"
        : live
          ? "Started"
          : "",
  ]
    .filter(Boolean)
    .join(" · ");
}
