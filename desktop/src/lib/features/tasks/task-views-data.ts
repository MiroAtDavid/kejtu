/** What Timeline and Board read besides the task list itself. Reads only. */
import { request } from "$lib/api/client";
import type { Arguments } from "$lib/api/wire.generated";
import type { Occurrence } from "../workspace/calendar-view";
import { civilInstant, workspaceRequest } from "../workspace/workspace";
import { dayText, reservedTime, type Reserved } from "./task-views";

/** The Calendar supplies at most 92 days at once. */
const RANGE = 90;
/** About two years; reserved time beyond that is not read. */
const RANGES = 8;
export async function readReserved(
  first: number,
  last: number,
  zone: string,
): Promise<Reserved[]> {
  // A session that crosses from one range into the next is supplied by both.
  const found = new Map<string, Occurrence>();
  const midnight = (day: number) => civilInstant(dayText(day) + "T00:00", zone);
  for (let part = 0; part < RANGES; part++) {
    const from = first + part * RANGE;
    if (from > last) break;
    const view = await workspaceRequest<{ occurrences: Occurrence[] }>(
      "calendar.view",
      {
        first: midnight(from),
        last: midnight(Math.min(from + RANGE, last + 1)),
        timezone: zone,
      },
    );
    for (const item of view.occurrences) found.set(item.id, item);
  }
  return reservedTime([...found.values()], zone);
}

/**
 * Finished tasks per group under the same filters: per module of one project,
 * or per project. Tasks in no group are the rest of the whole.
 */
export async function readFinished(
  filters: Arguments["tasks"],
  heads: string[],
  key: "project_id" | "section_id",
): Promise<Map<string, number>> {
  const count = async (extra: Arguments["tasks"] | object) => {
    const page = await request("tasks", {
      ...filters,
      ...extra,
      action: "list",
      outcome: "done",
      limit: 1,
      offset: 0,
    });
    if (!("items" in page)) throw new Error("Expected a task page.");
    return page.total;
  };
  const done = new Map<string, number>();
  let rest = await count({});
  for (const head of heads) {
    const finished = await count({ [key]: head });
    done.set(head, finished);
    rest -= finished;
  }
  done.set("", Math.max(0, rest));
  return done;
}
