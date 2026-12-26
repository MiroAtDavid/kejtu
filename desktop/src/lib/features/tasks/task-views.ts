/**
 * The Tasks page's Timeline and Board: which group a task stands in, which day
 * it hangs on and how the days are laid out. Civil days are whole numbers
 * (days since 1970-01-01), so no step here depends on a clock or a timezone.
 */
import type { TaskRecord } from "$lib/api/wire.generated";
import type { RecordRow, Course, Semester } from "../workspace/workspace";
import {
  clockTime,
  dayInZone,
  type Occurrence,
} from "../workspace/calendar-view";

export type TaskLayout = "list" | "timeline" | "board";
export const TASK_LAYOUTS: { value: TaskLayout; label: string }[] = [
  { value: "list", label: "List" },
  { value: "timeline", label: "Timeline" },
  { value: "board", label: "Board" },
];

const DAY_MS = 86_400_000;
export const dayNumber = (day: string) =>
  Math.round(Date.parse(day.slice(0, 10) + "T00:00:00Z") / DAY_MS);
export const dayText = (day: number) =>
  new Date(day * DAY_MS).toISOString().slice(0, 10);
/** Monday is 0. */
export const weekday = (day: number) => (((day + 3) % 7) + 7) % 7;
export const monday = (day: number) => day - weekday(day);

/** The day of a list or card: the due date, or what stands in for it. */
export function dateLabel(value: string, today: string) {
  if (value === today) return "Today";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    ...(value.slice(0, 4) !== today.slice(0, 4)
      ? { year: "numeric" as const }
      : {}),
  }).format(new Date(value + "T12:00:00"));
}
export function dueLabel(task: TaskRecord, today: string) {
  if (!task.due) return "Anytime";
  const earlier = task.outcome === "open" && task.due < today;
  return (earlier ? "From " : "") + dateLabel(task.due, today);
}

/** Calendar time reserved for one task. */
export type Reserved = {
  taskId: string;
  day: number;
  time: string;
  minutes: number;
};
export function reservedTime(
  occurrences: Occurrence[],
  zone: string,
): Reserved[] {
  return occurrences
    .filter((item) => item.task_id && item.kind !== "deadline" && !item.all_day)
    .map((item) => ({
      taskId: item.task_id!,
      day: dayNumber(dayInZone(item.starts_at, zone)),
      time: clockTime(item.starts_at, zone),
      minutes: Math.round(
        (Date.parse(item.ends_at) - Date.parse(item.starts_at)) / 60000,
      ),
    }))
    .sort((a, b) => a.day - b.day || a.time.localeCompare(b.time));
}
/** "2¼ h", to the nearest quarter and never less than one. */
export function hoursLabel(minutes: number) {
  const quarters = Math.max(1, Math.round(minutes / 15));
  const whole = Math.floor(quarters / 4);
  return `${whole || ""}${["", "¼", "½", "¾"][quarters % 4]} h`;
}

export type TaskGroup = { id: string; title: string; tasks: TaskRecord[] };
/**
 * One project reads by module, every project by project; tasks without one
 * come last. A task linked to several places stands in one of them only.
 */
export function taskGroups(
  tasks: TaskRecord[],
  projects: RecordRow<Semester>[],
  modules: RecordRow<Course>[],
  projectId: string,
  moduleId = "",
): TaskGroup[] {
  const heads = projectId
    ? modules.filter((row) => row.data.semester_id === projectId)
    : projects;
  const known = new Set(heads.map((row) => row.id));
  const placeOf = (task: TaskRecord) => {
    const places = task.placements ?? [];
    if (!projectId)
      return (
        places.find((place) => known.has(place.project_id ?? ""))?.project_id ??
        ""
      );
    if (moduleId && places.some((place) => place.section_id === moduleId))
      return moduleId;
    return (
      places.find(
        (place) =>
          place.project_id === projectId && known.has(place.section_id ?? ""),
      )?.section_id ?? ""
    );
  };
  const rows = new Map<string, TaskRecord[]>();
  for (const task of tasks) {
    const id = placeOf(task);
    const group = rows.get(id);
    if (group) group.push(task);
    else rows.set(id, [task]);
  }
  return [
    ...heads.map((row) => ({ id: row.id, title: row.data.title })),
    { id: "", title: projectId ? "No module" : "No project" },
  ].flatMap((head) => {
    const tasks = rows.get(head.id);
    return tasks ? [{ ...head, tasks }] : [];
  });
}

export type TimelineRow = {
  task: TaskRecord;
  /** The day its circle stands on. */
  day: number;
  /** Stands at a day nobody set as its due date. */
  loose: boolean;
  /** The words beside the first task of a day. */
  label: string;
  /** Days with reserved time between today (or the first day, for finished
   *  work) and `day`, oldest first. */
  before: { day: number; label: string; time: string }[];
  /** Said after the name: an earlier due date, reserved time on the day itself,
   *  then later sessions with their day. */
  note: string;
};
/** The days a set of tasks reaches over: open work starts with last week,
 *  finished work with the week the oldest of it was finished. */
export function timelineRange(
  tasks: TaskRecord[],
  todayText: string,
  zone: string,
) {
  const today = dayNumber(todayText);
  let first = monday(today) - 7;
  let last = today;
  for (const task of tasks) {
    if (task.outcome === "open") {
      const due = task.due ? dayNumber(task.due) : today;
      if (due > last) last = due;
    } else {
      const week = monday(dayNumber(dayInZone(task.updated_at, zone)));
      if (week < first) first = week;
    }
  }
  return { first, last };
}
function shortDay(day: number, today: number) {
  if (day === today) return "Today";
  const date = new Date(day * DAY_MS + DAY_MS / 2);
  const part = (options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(undefined, { ...options, timeZone: "UTC" }).format(
      date,
    );
  // Beyond three weeks a weekday and a number no longer say which month.
  const far = Math.abs(day - today) > 21;
  // Within the year around today the month alone is clear.
  const otherYear = Math.abs(day - today) > 300;
  return (
    `${part({ weekday: "short" })} ${date.getUTCDate()}` +
    (far ? ` ${part({ month: "short" })}` : "") +
    (otherYear ? ` ${date.getUTCFullYear()}` : "")
  );
}
/**
 * Where each task of a group hangs, in day order. Open work with an earlier
 * due date stays at today, as in the list. Undated work stands on its next
 * reserved day, else at today, after the dated tasks. Finished work stands on
 * the day of its last change, the newest first.
 */
export function timelineRows(
  tasks: TaskRecord[],
  reserved: Reserved[],
  todayText: string,
  zone: string,
  first: number,
): TimelineRow[] {
  const today = dayNumber(todayText);
  const rows = tasks.map((task) => {
    const mine = reserved.filter((item) => item.taskId === task.id);
    const due =
      task.due && Number.isFinite(dayNumber(task.due))
        ? dayNumber(task.due)
        : null;
    const next = mine.find((item) => item.day >= today);
    const open = task.outcome === "open";
    const day = !open
      ? dayNumber(dayInZone(task.updated_at, zone))
      : due !== null
        ? Math.max(due, today)
        : (next?.day ?? today);
    const loose = open && due === null;
    // Time reserved in the past shows in the day's hours only.
    const since = open ? Math.max(first, today) : first;
    const before = [
      ...new Map(
        mine
          .filter((item) => item.day < day && item.day >= since)
          .map((item) => [
            item.day,
            {
              day: item.day,
              label: shortDay(item.day, today),
              time: item.time,
            },
          ]),
      ).values(),
    ];
    return {
      task,
      day,
      loose,
      label:
        loose && !next
          ? "Anytime"
          : before.length
            ? before[0].label
            : shortDay(day, today),
      before,
      note: [
        ...(open && due !== null && due < today
          ? [dueLabel(task, todayText)]
          : []),
        ...mine
          .filter((item) => item.day >= day)
          .map((item) =>
            item.day === day
              ? item.time
              : `${shortDay(item.day, today)}, ${item.time}`,
          ),
      ].join(" · "),
    };
  });
  const anytime = (row: TimelineRow) => row.label === "Anytime";
  return rows.sort(
    (a, b) =>
      Number(anytime(a)) - Number(anytime(b)) ||
      (a.task.outcome === "open" ? a.day - b.day : b.day - a.day),
  );
}

export const DAY_WIDTH = 40;
export const WEEK_GAP = 6;
export const FOLD_WIDTH = 64;
/** Fewer empty weeks than this stay open: folding one would hide more than it saves. */
const FOLD_WEEKS = 2;
export type TimelineDay = { day: number; x: number };
export type TimelineFold = { day: number; weeks: number; x: number };
export type TimelineMonth = {
  key: string;
  label: string;
  x: number;
  width: number;
};
export type TimelineDays = {
  days: TimelineDay[];
  folds: TimelineFold[];
  months: TimelineMonth[];
  width: number;
  at: Map<number, number>;
};
/**
 * Day columns of one fixed width. Weeks with nothing in them fold into one
 * narrow field, but only between weeks that hold something, so the days a
 * reader knows never move closer together because a far task arrives.
 */
export function timelineDays(
  first: number,
  last: number,
  busy: Iterable<number>,
  today: number,
  opened: ReadonlySet<number> = new Set(),
): TimelineDays {
  const weeks = new Set([monday(today)]);
  for (const day of busy) if (day >= first) weeks.add(monday(day));
  const ordered = [...weeks].sort((a, b) => a - b);
  const end = Math.max(last, ...ordered.map((week) => week + 6));
  const result: TimelineDays = {
    days: [],
    folds: [],
    months: [],
    width: 0,
    at: new Map(),
  };
  const year = dayText(today).slice(0, 4);
  let x = 0;
  let next = 0;
  // An opened fold stays open up to the week that ends it.
  let openUntil = first;
  for (let day = first; day <= end;) {
    if (weekday(day) === 0) {
      while (next < ordered.length && ordered[next] < day) next++;
      const empty =
        next < ordered.length ? (ordered[next] - day) / 7 : Number.NaN;
      if (x) x += WEEK_GAP;
      if (opened.has(day)) openUntil = ordered[next] ?? day;
      if (empty >= FOLD_WEEKS && day >= openUntil) {
        result.folds.push({ day, weeks: empty, x });
        x += FOLD_WIDTH;
        day += empty * 7;
        continue;
      }
    }
    const text = dayText(day);
    const key = text.slice(0, 7);
    const month = result.months.at(-1);
    if (month?.key === key) month.width = x + DAY_WIDTH - month.x;
    else {
      const date = new Date(text + "T12:00:00Z");
      result.months.push({
        key,
        label: new Intl.DateTimeFormat(undefined, {
          month: "long",
          ...(date.getUTCMonth() === 0 ||
          (!result.months.length && key.slice(0, 4) !== year)
            ? { year: "numeric" as const }
            : {}),
          timeZone: "UTC",
        }).format(date),
        x,
        width: DAY_WIDTH,
      });
    }
    result.days.push({ day, x });
    result.at.set(day, x);
    x += DAY_WIDTH;
    day++;
  }
  result.width = x;
  return result;
}

const TICK = 16;
const NAME_GAP = 8;
const EDGE = 18;
/** Room beside a name for the words of its day. */
const LABEL_ROOM = 76;
export type NamePlace = {
  side: "right" | "left" | "before" | "after";
  /** The most room the name has, when it does not fit whole. */
  max: number | null;
};
/**
 * Where a name stands beside its circle at `x`, given what the window shows.
 * Right of it, as long as there is room; else left of it. A task whose day is
 * out of view keeps its name at that edge of the window.
 */
export function namePlace(
  x: number,
  width: number,
  from: number,
  room: number,
): NamePlace {
  if (!room) return { side: "right", max: null };
  const at = x - from;
  const whole = Math.max(0, room - EDGE);
  if (at < -TICK / 2) return { side: "before", max: whole };
  if (at > room - TICK) return { side: "after", max: whole };
  const right = room - EDGE - at - TICK - NAME_GAP;
  const left = at - NAME_GAP;
  if (width <= right) return { side: "right", max: null };
  if (width <= left && room - at - TICK >= LABEL_ROOM)
    return { side: "left", max: null };
  return right >= left
    ? { side: "right", max: Math.max(right, 0) }
    : { side: "left", max: Math.max(left, 0) };
}
