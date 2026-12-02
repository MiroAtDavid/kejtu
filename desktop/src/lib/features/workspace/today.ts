// The rules of Home's Today page, kept apart from its layout: which period
// week to name, how the planner's free slots read as stretches, which open
// task a free stretch offers, what already happened on a day and how the week
// around today is marked.
import type { TaskRecord } from "$lib/api/wire.generated";
import { civilInstant, type RecordRow, type Semester } from "./workspace";
import { clockTime, dayInZone, onDay, type Occurrence } from "./calendar-view";

const MINUTE = 60000;
const DAY = 86400000;

export function addDays(day: string, count: number): string {
  return new Date(Date.parse(day + "T12:00:00Z") + count * DAY)
    .toISOString()
    .slice(0, 10);
}
function daysBetween(first: string, last: string): number {
  return Math.round(
    (Date.parse(last + "T12:00:00Z") - Date.parse(first + "T12:00:00Z")) / DAY,
  );
}

/** A short calendar day: "Nov 20", with the year only when it differs. */
export function shortDay(day: string, today: string): string {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    ...(day.slice(0, 4) !== today.slice(0, 4)
      ? { year: "numeric" as const }
      : {}),
    timeZone: "UTC",
  }).format(new Date(day + "T12:00:00Z"));
}

/** "55 min", "2 h", "2 h 20 min". */
export function span(minutes: number): string {
  const hours = Math.floor(minutes / 60),
    rest = minutes % 60;
  if (!hours) return `${rest} min`;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export type PeriodWeek = {
  title: string;
  week: number;
  weeks: number;
  /** The last day of a break that contains today. */
  breakUntil: string | null;
};

/** The week of a dated period (start and end both set) that contains today.
 *  Open-ended projects have no week; with several, the latest start wins. */
export function periodWeek(
  semesters: RecordRow<Semester>[],
  today: string,
): PeriodWeek | null {
  const running = semesters
    .filter(
      (row) =>
        !row.cancelled &&
        !!row.data.starts_on &&
        !!row.data.ends_on &&
        row.data.starts_on <= today &&
        today <= row.data.ends_on,
    )
    .sort((a, b) => b.data.starts_on!.localeCompare(a.data.starts_on!));
  const row = running[0];
  if (!row) return null;
  const start = row.data.starts_on!,
    end = row.data.ends_on!;
  const pause = (row.data.breaks ?? []).find(
    (item) => item.starts_on <= today && today <= item.ends_on,
  );
  return {
    title: row.data.title,
    week: Math.floor(daysBetween(start, today) / 7) + 1,
    weeks: Math.floor(daysBetween(start, end) / 7) + 1,
    breakUntil: pause?.ends_on ?? null,
  };
}

export type Slot = { starts_at: string; ends_at: string; timezone: string };
export type Window = { weekday: number; start: string; end: string };
export type Stretch = {
  starts_at: string;
  ends_at: string;
  minutes: number;
  /** The stretch runs to the end of the planner's hours for the day. */
  untilWindowEnd: boolean;
};

/** Free stretches from the planner's own suggestions (calendar.suggest): its
 *  slots join while nothing planned lies between them, and the
 *  last one runs on to the next commitment (less the buffer) or the end of the
 *  planner's hours. Only stretches of at least 30 minutes are kept. */
export function stretches(
  slots: Slot[],
  occurrences: Occurrence[],
  windows: Window[],
  day: string,
  zone: string,
  bufferMinutes: number,
): Stretch[] {
  const timed = occurrences
    .filter((item) => item.kind !== "deadline")
    .map((item) => ({
      start: Date.parse(item.starts_at),
      end: Date.parse(item.ends_at),
    }));
  const weekday = (new Date(day + "T12:00:00Z").getUTCDay() + 6) % 7;
  const hours = windows
    .filter((window) => window.weekday === weekday)
    .map((window) => ({
      start: Date.parse(civilInstant(`${day}T${window.start}`, zone)),
      end: Date.parse(civilInstant(`${day}T${window.end}`, zone)),
    }));
  const buffer = bufferMinutes * MINUTE;
  const windowAt = (time: number) =>
    hours.find((item) => item.start <= time && time < item.end);
  const joined: { start: number; end: number }[] = [];
  for (const slot of [...slots].sort(
    (a, b) => Date.parse(a.starts_at) - Date.parse(b.starts_at),
  )) {
    const start = Date.parse(slot.starts_at),
      end = Date.parse(slot.ends_at);
    const last = joined[joined.length - 1];
    // Within the same hours, time between two free slots with nothing
    // planned in between is free as well.
    if (
      last &&
      windowAt(start) === windowAt(last.start) &&
      !timed.some((item) => item.start < start && item.end > last.end)
    ) {
      last.end = end;
      continue;
    }
    joined.push({ start, end });
  }
  return joined
    .map(({ start, end }) => {
      const window = windowAt(start);
      const next = Math.min(
        ...timed
          .filter((item) => item.start >= end)
          .map((item) => item.start - buffer),
        window?.end ?? end,
      );
      const finish = Math.max(end, next);
      return {
        starts_at: new Date(start).toISOString(),
        ends_at: new Date(finish).toISOString(),
        minutes: Math.round((finish - start) / MINUTE),
        untilWindowEnd: !!window && finish === window.end,
      };
    })
    .filter((item) => item.minutes >= 30);
}

/** What a reservation in a stretch covers: up to an hour from its start. */
export function reservation(stretch: Stretch) {
  return {
    starts_at: stretch.starts_at,
    ends_at: new Date(
      Math.min(
        Date.parse(stretch.starts_at) + 60 * MINUTE,
        Date.parse(stretch.ends_at),
      ),
    ).toISOString(),
  };
}

const URGENCY = { high: 0, medium: 1, low: 2 } as const;
const urgencyRank = (task: TaskRecord) => URGENCY[task.urgency ?? "medium"];

/** Open tasks a free stretch may offer, in order: due today, carried over
 *  from an earlier day, due soonest, then undated; urgency breaks ties. Tasks
 *  already reserved today are left out. */
export function offerOrder(
  tasks: TaskRecord[],
  reserved: Set<string>,
  today: string,
): TaskRecord[] {
  const rank = (task: TaskRecord) =>
    !task.due ? 3 : task.due === today ? 0 : task.due < today ? 1 : 2;
  return tasks
    .filter((task) => task.outcome === "open" && !reserved.has(task.id))
    .sort(
      (a, b) =>
        rank(a) - rank(b) ||
        (rank(a) === 2 ? a.due!.localeCompare(b.due!) : 0) ||
        urgencyRank(a) - urgencyRank(b),
    );
}

/** One offered task per stretch, for at most two stretches. `turns` counts the
 *  "Another task" presses per stretch; each stretch skips what an earlier one
 *  offers. */
export function offers(
  candidates: TaskRecord[],
  count: number,
  turns: number[],
): { task: TaskRecord | null; choices: number }[] {
  const taken = new Set<string>();
  return Array.from({ length: Math.min(count, 2) }, (_, index) => {
    const left = candidates.filter((task) => !taken.has(task.id));
    if (!left.length) return { task: null, choices: 0 };
    const task = left[(turns[index] ?? 0) % left.length];
    taken.add(task.id);
    return { task, choices: left.length };
  });
}

/** "in 35 min", "until 11:45" while it runs, else "at 15:00". */
export function nextChip(item: Occurrence, now: Date, zone: string): string {
  const start = Date.parse(item.starts_at),
    at = now.getTime();
  if (start <= at) return `until ${clockTime(item.ends_at, zone)}`;
  const minutes = Math.ceil((start - at) / MINUTE);
  return minutes <= 60
    ? `in ${minutes} min`
    : `at ${clockTime(item.starts_at, zone)}`;
}

/** "Thu 26", or "Wed 2 Dec" in another month. */
function dayName(day: string, today: string): string {
  const parts = new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).formatToParts(new Date(day + "T12:00:00Z"));
  const part = (type: string) =>
    parts.find((item) => item.type === type)?.value ?? "";
  return [
    part("weekday"),
    part("day"),
    day.slice(0, 7) !== today.slice(0, 7) ? part("month") : "",
  ]
    .filter(Boolean)
    .join(" ");
}

/** What the day record names: something that happened, with its moment. */
export type RecordEntry =
  | {
      kind: "conversation";
      at: string;
      last_at: string;
      conversation_id: string;
      title: string;
      /** The conversation began on this day; otherwise it was picked up again. */
      started: boolean;
      turns: number;
    }
  | { kind: "task"; at: string; task: TaskRecord }
  | {
      kind: "research";
      at: string;
      job_id: string;
      run_id: string;
      title: string;
      new: number;
      changed: number;
      headline: string;
    };
export type RecordDay = { day: string; entries: RecordEntry[] };

/** The Monday of the week that holds this day, as the planner counts weeks. */
export function weekStart(day: string): string {
  return addDays(day, -((new Date(day + "T12:00:00Z").getUTCDay() + 6) % 7));
}

export type Happened =
  | { type: "record"; at: number; entry: RecordEntry }
  | { type: "event"; at: number; item: Occurrence };

/** What already took place on a day, oldest first: its recorded entries and
 *  the calendar's commitments that have ended by `until`. A deadline is a
 *  moment, not something that took place, so it is not listed. */
export function happened(
  record: RecordDay[],
  occurrences: Occurrence[],
  day: string,
  zone: string,
  until: number,
): Happened[] {
  const entries = record.find((row) => row.day === day)?.entries ?? [];
  return [
    ...entries.map((entry) => ({
      type: "record" as const,
      at: Date.parse(entry.at),
      entry,
    })),
    ...onDay(occurrences, day, zone)
      .filter(
        (item) => item.kind !== "deadline" && Date.parse(item.ends_at) <= until,
      )
      .map((item) => ({
        type: "event" as const,
        at: Date.parse(item.starts_at),
        item,
      })),
  ].sort((a, b) => a.at - b.at);
}

/** The latest day before this one on which something was recorded. */
export function lastRecordedDay(
  record: RecordDay[],
  before: string,
): RecordDay | null {
  return (
    record
      .filter((row) => row.day < before && row.entries.length)
      .sort((a, b) => b.day.localeCompare(a.day))[0] ?? null
  );
}

/** "Yesterday · Monday 23 November", or the weekday and date of another day. */
export function recordedDayLabel(day: string, today: string): string {
  const date = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  }).format(new Date(day + "T12:00:00Z"));
  return daysBetween(day, today) === 1 ? `Yesterday · ${date}` : date;
}

export type WeekCell = {
  /** The day, or null for the one cell that stands for all of next week. */
  day: string | null;
  label: string;
  when: "past" | "today" | "ahead" | "next";
  /** Things that happened: recorded entries and commitments that have ended. */
  done: number;
  /** Exams and deadlines still ahead. */
  fixed: number;
  /** Open tasks due, beyond those a deadline already stands for. */
  open: number;
  /** The same in words, for a pointer and for screen readers. */
  summary: string;
};

const count = (value: number, one: string, many: string) =>
  value ? [`${value} ${value === 1 ? one : many}`] : [];

/** Monday to Sunday of the week that holds today, then one cell for next week.
 *  Past days show what happened; from today on, what is fixed and what is due. */
export function weekCells(
  today: string,
  record: RecordDay[],
  occurrences: Occurrence[],
  due: TaskRecord[],
  zone: string,
  now: number,
): WeekCell[] {
  const monday = weekStart(today);
  const ahead = (day: string) => {
    const fixed = onDay(occurrences, day, zone).filter(
      (item) =>
        (item.kind === "exam" || item.kind === "deadline") &&
        Date.parse(item.starts_at) >= now,
    );
    const covered = new Set(fixed.map((item) => item.task_id).filter(Boolean));
    return {
      fixed: fixed.length,
      open: due.filter(
        (task) =>
          task.outcome === "open" && task.due === day && !covered.has(task.id),
      ).length,
    };
  };
  const long = (day: string) =>
    new Intl.DateTimeFormat(undefined, {
      weekday: "long",
      day: "numeric",
      month: "long",
      timeZone: "UTC",
    }).format(new Date(day + "T12:00:00Z"));
  const cells: WeekCell[] = Array.from({ length: 7 }, (_, index) => {
    const day = addDays(monday, index);
    const when = day < today ? "past" : day === today ? "today" : "ahead";
    const done =
      when === "ahead"
        ? 0
        : happened(record, occurrences, day, zone, now).length;
    const next = when === "past" ? { fixed: 0, open: 0 } : ahead(day);
    const words = [
      ...count(done, "thing happened", "things happened"),
      ...count(next.fixed, "exam or deadline", "exams or deadlines"),
      ...count(next.open, "task due", "tasks due"),
    ];
    return {
      day,
      label: dayName(day, day),
      when,
      done,
      ...next,
      summary: `${long(day)}: ${words.join(", ") || "nothing"}`,
    };
  });
  const later = Array.from({ length: 7 }, (_, index) =>
    ahead(addDays(monday, 7 + index)),
  );
  const fixed = later.reduce((sum, item) => sum + item.fixed, 0),
    open = later.reduce((sum, item) => sum + item.open, 0);
  const words = [
    ...count(fixed, "exam or deadline", "exams or deadlines"),
    ...count(open, "task due", "tasks due"),
  ];
  cells.push({
    day: null,
    label: "Next week",
    when: "next",
    done: 0,
    fixed,
    open,
    summary: `Next week: ${words.join(", ") || "nothing fixed"}`,
  });
  return cells;
}

/** Exams and deadlines after today, up to the end of next week, by name:
 *  "Thu 26 · Genetics quiz, 09:00". Open tasks stay marks; only what is fixed
 *  is spelled out. */
export function fixedAhead(
  occurrences: Occurrence[],
  today: string,
  zone: string,
  limit = 3,
): string[] {
  const last = addDays(weekStart(today), 13);
  return [...occurrences]
    .filter((item) => item.kind === "exam" || item.kind === "deadline")
    .map((item) => ({ item, day: dayInZone(item.starts_at, zone) }))
    .filter(({ day }) => day > today && day <= last)
    .sort((a, b) => Date.parse(a.item.starts_at) - Date.parse(b.item.starts_at))
    .slice(0, limit)
    .map(({ item, day }) => {
      const what =
        item.kind === "deadline"
          ? /\bdue$/i.test(item.title)
            ? item.title
            : `${item.title} due`
          : item.all_day
            ? item.title
            : `${item.title}, ${clockTime(item.starts_at, zone)}`;
      return `${dayName(day, today)} · ${what}`;
    });
}

/** One closing line about tomorrow, for a day with nothing more ahead. */
export function tomorrowNote(
  occurrences: Occurrence[],
  due: TaskRecord[],
  today: string,
  zone: string,
): string {
  const day = addDays(today, 1);
  const items = onDay(occurrences, day, zone);
  const planned = items.filter((item) => item.kind !== "deadline");
  if (planned.length) {
    const first = planned[0];
    const when = first.all_day
      ? ", all day"
      : ` at ${clockTime(first.starts_at, zone)}`;
    const more = planned.length - 1;
    return `Tomorrow: ${first.title}${when}${more ? ` and ${more} more` : ""}.`;
  }
  const deadlines = items.filter((item) => item.kind === "deadline");
  const covered = new Set(
    deadlines.map((item) => item.task_id).filter(Boolean),
  );
  const waiting =
    deadlines.length +
    due.filter(
      (task) =>
        task.outcome === "open" && task.due === day && !covered.has(task.id),
    ).length;
  if (waiting)
    return waiting === 1
      ? "Tomorrow: one thing is due."
      : `Tomorrow: ${waiting} things are due.`;
  return "Tomorrow: nothing fixed.";
}

/** What Kejtu says beside "Now" when the line has nothing more ahead. */
export function nowLine(state: {
  planning: boolean;
  ahead: boolean;
  earlier: boolean;
  due: boolean;
}): string {
  if (!state.planning || state.ahead) return "";
  if (state.earlier) return "Nothing else is planned today.";
  if (state.due) return "Nothing is planned today.";
  return "Nothing is planned and nothing is due. The day is yours.";
}
