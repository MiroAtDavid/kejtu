<script lang="ts">
  import "$lib/design/collection.css";
  import { onMount } from "svelte";
  import { request } from "$lib/api/client";
  import type { TaskRecord } from "$lib/api/wire.generated";
  import KejtuMark from "$lib/design/KejtuMark.svelte";
  import { greetDay } from "$lib/design/companion";
  import {
    civilInstant,
    workspaceRequest,
    type ConversationProject,
    type Event,
    type Workspace,
    type View,
  } from "./workspace";
  import {
    clockTime,
    dayInZone,
    onDay,
    type Occurrence,
  } from "./calendar-view";
  import { agendaZone } from "./upcoming";
  import {
    addDays,
    fixedAhead,
    happened,
    lastRecordedDay,
    nextChip,
    nowLine,
    offerOrder,
    offers,
    periodWeek,
    recordedDayLabel,
    reservation,
    shortDay,
    span,
    stretches,
    tomorrowNote,
    weekCells,
    weekStart,
    type Happened,
    type RecordDay,
    type Slot,
    type Stretch,
    type WeekCell,
    type Window,
  } from "./today";
  import type { FindingView } from "../tasks/research-view";

  export let workspace: Workspace;
  export let active = true;
  export let disabled = false;
  /** A change in either re-reads the day: a search has brought something in. */
  export let researchNew = 0;
  export let researchVersion = 0;
  /** The conversation list as the sidebar has it, newest first. */
  export let conversations: { id: string; label: string }[] = [];
  export let onOpen: (view: View, id?: string) => void = () => {};
  export let onResearch: (
    jobId?: string,
    view?: FindingView,
  ) => void = () => {};
  export let onConversation: (id: string) => void = () => {};
  export let onNewConversation: (
    projectId: string,
    moduleId: string,
  ) => void = () => {};
  /** Opens the Calendar's event editor with this reservation filled in;
   *  nothing is saved until it is saved there. */
  export let onReserve: (value: Partial<Event>) => void = () => {};
  /** Completes a task through the Tasks page, which owns the durable change.
   *  Resolves to "" once saved, or to what stopped it. */
  export let onComplete: (
    task: TaskRecord,
    done: boolean,
  ) => Promise<string> = async () => "Tasks are unavailable.";

  const MINUTE = 60000;
  let now = new Date(),
    mounted = false,
    seen = "",
    generation = 0;
  let loaded = false;
  let lineError = "",
    tasksError = "",
    freeError = "",
    recordError = "";
  /** This week's and next week's calendar, and the open tasks due in them. */
  let plans: Occurrence[] = [],
    due: TaskRecord[] = [],
    slots: Slot[] = [],
    windows: Window[] = [],
    tasks: TaskRecord[] = [],
    record: RecordDay[] = [];
  /** "Another task" presses for the first and second free stretch, and for
   *  the offer that has no hour of its own. */
  let turns = [0, 0],
    whenever = 0;
  let completing = new Set<string>(),
    completeError = "";
  let places: Record<string, string> = {};
  /** An earlier day of this week the page is turned to; null shows today. */
  let viewing: string | null = null;

  $: zone = agendaZone(
    $workspace.snapshot?.settings.availability.timezone,
    "UTC",
  );
  $: today = dayInZone(now, zone);
  $: courses = ($workspace.snapshot?.courses ?? []).filter((c) => !c.cancelled);
  $: semesters = ($workspace.snapshot?.semesters ?? []).filter(
    (s) => !s.cancelled,
  );
  const dayWords = (day: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(undefined, { ...options, timeZone: "UTC" }).format(
      new Date(day + "T12:00:00Z"),
    );
  $: date = new Intl.DateTimeFormat(undefined, {
    timeZone: zone,
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(now);
  $: period = periodWeek(semesters, today);
  $: periodLabel = period
    ? period.breakUntil
      ? `Break until ${shortDay(period.breakUntil, today)}`
      : `Week ${period.week} of ${period.weeks}`
    : "";

  // A re-read each quarter hour keeps free time from starting in the past.
  $: quarter = Math.floor(now.getTime() / (15 * MINUTE));
  $: key = `${today}:${zone}:${$workspace.snapshot?.revision}:${quarter}:${researchNew}:${researchVersion}`;
  $: if (mounted && active && $workspace.snapshot && seen !== key) {
    seen = key;
    void refresh();
  }
  // Coming back to Home shows today again.
  $: if (!active) {
    seen = "";
    viewing = null;
  }
  $: if (viewing && (viewing >= today || viewing < weekStart(today)))
    viewing = null;
  // Kejtu says hello once a day, on the first visit here. Wait for the saved
  // timezone so "today" is the same day the date above shows.
  $: if (mounted && active && $workspace.snapshot) greetDay(today);

  const courseTitle = (id: string | null | undefined) =>
    courses.find((row) => row.id === id)?.data.title ?? "";
  function placeOf(task: TaskRecord) {
    const place = task.placements?.[0];
    if (!place) return "";
    return (
      courseTitle(place.section_id) ||
      semesters.find((row) => row.id === place.project_id)?.data.title ||
      ""
    );
  }
  const kindLabel: Record<Event["kind"], string> = {
    class: "Class",
    study: "Study time",
    work: "Work",
    appointment: "Appointment",
    exam: "Exam",
    deadline: "Deadline",
  };
  function metaOf(item: Occurrence) {
    return [item.location || kindLabel[item.kind], courseTitle(item.course_id)]
      .filter(Boolean)
      .join(" · ");
  }

  async function refresh() {
    const token = ++generation;
    // Earlier rows stay in place while Home re-reads, so returning to it or
    // the quarter-hour re-read never blanks or shifts the page.
    const at = new Date();
    const day = dayInZone(at, zone);
    const monday = weekStart(day);
    const midnight = (value: string) => civilInstant(value + "T00:00", zone);
    const [calendarRead, spare, list, past] = await Promise.allSettled([
      // This week and the next in one read: today's line, the week's marks and
      // what ended on the earlier days.
      workspaceRequest<{ occurrences: Occurrence[]; deadlines: TaskRecord[] }>(
        "calendar.view",
        {
          first: midnight(monday),
          last: midnight(addDays(monday, 14)),
          timezone: zone,
        },
      ),
      // The planner's own free time for the rest of today, in half hours.
      workspaceRequest<{
        suggestions: Slot[];
        availability?: { windows: Window[] };
      }>("calendar.suggest", {
        first: at.toISOString(),
        last: midnight(addDays(day, 1)),
        minutes: 30,
        count: 20,
      }),
      request("tasks", {
        action: "list",
        outcome: "open",
        attention: "active",
        day,
        limit: 50,
      }),
      // What happened, from the week before this one so that a Monday still
      // finds the last day something was recorded.
      workspaceRequest<{ days: RecordDay[] }>("day.record", {
        first: midnight(addDays(monday, -7)),
        last: midnight(addDays(day, 1)),
        timezone: zone,
      }),
    ]);
    if (token !== generation) return;
    now = at;
    if (calendarRead.status === "fulfilled") {
      plans = calendarRead.value?.occurrences ?? [];
      due = (calendarRead.value?.deadlines ?? []).filter(
        (task) => task.attention === "active",
      );
      lineError = "";
    } else lineError = String(calendarRead.reason);
    if (spare.status === "fulfilled") {
      slots = spare.value?.suggestions ?? [];
      windows = spare.value?.availability?.windows ?? [];
      freeError = "";
    } else {
      slots = [];
      freeError = String(spare.reason);
    }
    if (list.status === "fulfilled" && "items" in list.value) {
      tasks = list.value.items;
      tasksError = "";
    } else
      tasksError =
        list.status === "rejected"
          ? String(list.reason)
          : "The task list could not be read.";
    if (past.status === "fulfilled") {
      record = past.value.days ?? [];
      recordError = "";
    } else recordError = String(past.reason);
    loaded = true;
    placedKey = "";
  }

  // Which project or module each conversation on the line is filed under.
  let placesToken = 0;
  async function readPlaces(ids: string[]) {
    const token = ++placesToken;
    const found: Record<string, string> = {};
    await Promise.all(
      ids.map(async (id) => {
        try {
          const link = await workspaceRequest<ConversationProject>(
            "conversation.project",
            { conversation_id: id },
          );
          found[id] =
            (link.module_available !== false && link.module_title) ||
            (link.available && link.title) ||
            "";
        } catch {
          found[id] = "";
        }
      }),
    );
    if (token === placesToken) places = found;
  }

  // Ahead on the line: what is still to come today, free stretches, deadlines.
  $: events = onDay(plans, today, zone);
  $: ahead = events
    .filter((item) =>
      item.kind === "deadline"
        ? Date.parse(item.starts_at) >= now.getTime()
        : Date.parse(item.ends_at) > now.getTime(),
    )
    .sort(
      (a, b) =>
        Number(b.all_day) - Number(a.all_day) ||
        Date.parse(a.starts_at) - Date.parse(b.starts_at),
    );
  $: highlight = ahead.find(
    (item) => item.kind !== "deadline" && !item.all_day,
  );
  $: free = stretches(
    slots.filter((slot) => Date.parse(slot.starts_at) >= now.getTime()),
    events,
    windows,
    today,
    zone,
    $workspace.snapshot?.settings.availability.buffer_minutes ?? 0,
  );
  $: reserved = new Set(
    events
      .filter((item) => item.kind === "study" && item.task_id)
      .map((item) => item.task_id!),
  );
  // A deadline on the line carries its open task; that task is then not
  // offered a second time.
  $: lineTasks = new Map(
    ahead
      .filter((item) => item.kind === "deadline" && item.task_id)
      .map((item) => [item.id, tasks.find((task) => task.id === item.task_id)])
      .filter((pair): pair is [string, TaskRecord] => !!pair[1]),
  );
  $: candidates = offerOrder(tasks, reserved, today);
  $: offered = offers(candidates, free.length, turns);
  type Ahead =
    | { type: "event"; at: number; item: Occurrence }
    | { type: "free"; at: number; stretch: Stretch; index: number };
  $: aheadRows = [
    ...ahead.map((item) => ({
      type: "event" as const,
      at: item.all_day ? 0 : Date.parse(item.starts_at),
      item,
    })),
    // Free time that offers nothing shows only beside something planned; an
    // empty day says so instead of listing its hours.
    ...free
      .map((stretch, index) => ({
        type: "free" as const,
        at: Date.parse(stretch.starts_at),
        stretch,
        index,
      }))
      .filter((row) => ahead.length || offered[row.index]?.task),
  ].sort((a, b) => a.at - b.at) as Ahead[];
  // With no free hour offering a task, one open task is offered without an
  // hour: never a list, and "Another task" turns to the next.
  $: lineOffers = aheadRows.some(
    (row) => row.type === "free" && offered[row.index]?.task,
  );
  $: loose = lineOffers
    ? null
    : (offers(
        candidates.filter(
          (task) => ![...lineTasks.values()].some((row) => row.id === task.id),
        ),
        1,
        [whenever],
      )[0] ?? null);

  // Behind on the line: what already happened today. A thin day also shows
  // the end of the last day something was recorded.
  $: earlier = happened(record, plans, today, zone, now.getTime());
  $: previous = earlier.length < 3 ? lastRecordedDay(record, today) : null;
  $: previousRows = previous
    ? happened(record, plans, previous.day, zone, now.getTime()).slice(-3)
    : [];
  $: turned = viewing
    ? happened(record, plans, viewing, zone, now.getTime())
    : [];
  // An unread calendar says nothing about the day; an unread task list is not
  // "nothing due".
  $: sentence = lineError
    ? ""
    : nowLine({
        planning: true,
        ahead: aheadRows.length > 0,
        earlier: earlier.length > 0 || events.length > 0,
        due:
          !!tasksError || tasks.some((task) => !!task.due && task.due <= today),
      });
  $: closing =
    loaded && !lineError && !ahead.length
      ? tomorrowNote(plans, dueTasks, today, zone)
      : "";

  // The week around today. Open tasks come from both reads, once each.
  $: dueTasks = [
    ...new Map([...tasks, ...due].map((task) => [task.id, task])).values(),
  ];
  $: cells = weekCells(today, record, plans, dueTasks, zone, now.getTime());
  $: named = fixedAhead(plans, today, zone);

  type Row =
    | { kind: "head"; key: string; label: string }
    | { kind: "talk"; key: string; id: string; label: string }
    | { kind: "past"; key: string; item: Happened }
    | { kind: "now"; key: string }
    | { kind: "event"; key: string; item: Occurrence }
    | { kind: "free"; key: string; stretch: Stretch; index: number }
    | { kind: "loose"; key: string; task: TaskRecord; choices: number }
    | {
        kind: "note";
        key: string;
        text: string;
        tone?: "error" | "muted";
        action?: "conversation";
      };
  const pastRow = (group: string, item: Happened): Row => ({
    kind: "past",
    key:
      group +
      (item.type === "event"
        ? "event:" + item.item.id
        : item.entry.kind === "conversation"
          ? "talk:" + item.entry.conversation_id
          : item.entry.kind === "task"
            ? "task:" + item.entry.task.id
            : "run:" + item.entry.run_id),
    item,
  });
  const marked = (row: Row) => row.kind !== "head" && row.kind !== "note";
  let display: Row[] = [];
  $: {
    const list: Row[] = [];
    if (recordError)
      list.push({
        kind: "note",
        key: "record-error",
        text: `What happened earlier could not be read. ${recordError}`,
        tone: "error",
      });
    if (viewing) {
      list.push(...turned.map((item) => pastRow("day:", item)));
      if (!turned.length && loaded && !recordError)
        list.push({
          kind: "note",
          key: "nothing",
          text: "Nothing was recorded on this day.",
        });
    } else {
      const shown = [...previousRows, ...earlier];
      // With no conversation on the page, the latest one stays within reach.
      const last = shown.some(
        (item) => item.type === "record" && item.entry.kind === "conversation",
      )
        ? null
        : conversations[0];
      if (last && loaded)
        list.push({
          kind: "talk",
          key: "last-talk",
          id: last.id,
          label: last.label,
        });
      if (previous && previousRows.length) {
        list.push({
          kind: "head",
          key: "head:previous",
          label: recordedDayLabel(previous.day, today),
        });
        list.push(...previousRows.map((item) => pastRow("previous:", item)));
        list.push({ kind: "head", key: "head:today", label: "Today" });
      }
      list.push(...earlier.map((item) => pastRow("today:", item)));
      list.push({ kind: "now", key: "now" });
      if (lineError && !events.length)
        list.push({
          kind: "note",
          key: "line-error",
          text: `Today’s plans could not be read. ${lineError}`,
          tone: "error",
        });
      else {
        for (const row of aheadRows)
          list.push(
            row.type === "free"
              ? {
                  kind: "free",
                  key: "free:" + row.stretch.starts_at,
                  stretch: row.stretch,
                  index: row.index,
                }
              : { kind: "event", key: "event:" + row.item.id, item: row.item },
          );
        if (freeError)
          list.push({
            kind: "note",
            key: "free-error",
            text: `Free time could not be read. ${freeError}`,
            tone: "muted",
          });
      }
      if (loose?.task)
        list.push({
          kind: "loose",
          key: "loose",
          task: loose.task,
          choices: loose.choices,
        });
      if (tasksError && !tasks.length)
        list.push({
          kind: "note",
          key: "tasks-error",
          text: `Your tasks could not be read. ${tasksError}`,
          tone: "error",
        });
      if (closing) list.push({ kind: "note", key: "tomorrow", text: closing });
      if (loaded && !conversations.length)
        list.push({
          kind: "note",
          key: "start",
          text: "No conversations yet.",
          action: "conversation",
        });
    }
    display = list;
  }
  // The rail runs from the first mark to the last and no further.
  $: firstMark = display.findIndex(marked);
  $: lastMark = display.findLastIndex(marked);

  $: talkIds = [
    ...new Set(
      display.flatMap((row) =>
        row.kind === "talk"
          ? [row.id]
          : row.kind === "past" &&
              row.item.type === "record" &&
              row.item.entry.kind === "conversation"
            ? [row.item.entry.conversation_id]
            : [],
      ),
    ),
  ].slice(0, 12);
  $: talkKey = talkIds.join(",");
  let placedKey = "";
  $: if (mounted && loaded && talkKey && talkKey !== placedKey) {
    placedKey = talkKey;
    void readPlaces(talkIds);
  }

  // Declared reactively: the rows must re-read when the sidebar's names or the
  // places arrive after the record itself.
  $: pastTitle = (item: Happened) => {
    if (item.type === "event") return item.item.title;
    const entry = item.entry;
    if (entry.kind === "task") return entry.task.title;
    if (entry.kind === "conversation")
      return (
        conversations.find((row) => row.id === entry.conversation_id)?.label ||
        entry.title ||
        "Conversation"
      );
    return `${entry.title}: ${entry.new ? `${entry.new} new` : `${entry.changed} changed`}`;
  };
  $: pastMeta = (item: Happened) => {
    if (item.type === "event") return metaOf(item.item);
    const entry = item.entry;
    if (entry.kind === "task")
      return ["Done", placeOf(entry.task)].filter(Boolean).join(" · ");
    if (entry.kind === "conversation")
      return ["Conversation", places[entry.conversation_id]]
        .filter(Boolean)
        .join(" · ");
    const more = entry.new + entry.changed - 1;
    return [
      "Research",
      entry.headline && more > 0
        ? `${entry.headline}, and ${more} more`
        : entry.headline,
    ]
      .filter(Boolean)
      .join(" · ");
  };
  function openPast(item: Happened) {
    if (item.type === "event") return;
    const entry = item.entry;
    if (entry.kind === "task")
      onOpen("tasks", "task-ref:" + entry.task.read_ref);
    else if (entry.kind === "conversation")
      onConversation(entry.conversation_id);
    else onResearch(entry.job_id);
  }
  function pick(cell: WeekCell) {
    if (cell.when === "past") viewing = cell.day;
    else if (cell.when === "today") viewing = null;
    else onOpen("overview");
  }

  function freeLabel(stretch: Stretch) {
    return stretch.untilWindowEnd
      ? `${span(stretch.minutes)} free, until ${clockTime(stretch.ends_at, zone)}`
      : `${span(stretch.minutes)} free`;
  }
  function reserve(stretch: Stretch, task: TaskRecord) {
    const place = task.placements?.length === 1 ? task.placements[0] : null;
    onReserve({
      kind: "study",
      title: task.title,
      task_id: task.id,
      course_id:
        place?.section_id && courseTitle(place.section_id)
          ? place.section_id
          : null,
      timezone: zone,
      ...reservation(stretch),
    });
  }
  function newConversation(item: Occurrence) {
    const course = courses.find((row) => row.id === item.course_id);
    if (course) onNewConversation(course.data.semester_id ?? "", course.id);
  }
  async function complete(task: TaskRecord, box: HTMLInputElement) {
    if (completing.has(task.id)) return;
    completing = new Set([...completing, task.id]);
    completeError = "";
    const message = await onComplete(task, box.checked).catch((caught) =>
      String(caught),
    );
    completing.delete(task.id);
    completing = completing;
    if (message) {
      completeError = message;
      box.checked = !box.checked;
    } else void refresh();
  }

  onMount(() => {
    mounted = true;
    const timer = setInterval(() => {
      if (active && !document.hidden) now = new Date();
    }, 60000);
    return () => {
      generation++;
      placesToken++;
      clearInterval(timer);
    };
  });
</script>

<section class="home today collection-page" aria-label="Home">
  <header class="cp-head today-head">
    <div>
      <h1 class="cp-title">
        {viewing ? dayWords(viewing, { weekday: "long" }) : "Today"}
      </h1>
      <p class="cp-status">
        {viewing ? dayWords(viewing, { day: "numeric", month: "long" }) : date}
      </p>
      <!-- Waiting reminders continue the date as one quiet line. -->
      <slot />
    </div>
    {#if period}
      <div class="period">
        <p>
          <strong>{periodLabel}</strong> · {period.title}
        </p>
        {#if period.weeks <= 30}<div class="ruler" aria-hidden="true">
            {#each Array.from({ length: period.weeks }, (_, i) => i) as i}<span
                class:past={i < period.week - 1}
                class:current={i === period.week - 1}
              ></span>{/each}
          </div>{/if}
      </div>
    {/if}
  </header>
  {#if completeError}<p class="cp-note" role="alert">{completeError}</p>{/if}

  <nav class="week" aria-label="This week">
    {#each cells as cell (cell.day ?? "next")}
      <button
        class="day"
        class:today={cell.when === "today"}
        class:shown={cell.day === (viewing ?? today)}
        {disabled}
        title={cell.summary}
        aria-label={cell.summary}
        aria-current={cell.day === (viewing ?? today) ? "date" : undefined}
        on:click={() => pick(cell)}
      >
        <span class="day-label">{cell.label}</span>
        <span class="marks" aria-hidden="true">
          {#each Array(Math.min(cell.done, 5)) as _}<i class="did"
            ></i>{/each}{#each Array(Math.min(cell.fixed, 3)) as _}<i
              class="fixed"
            ></i>{/each}{#each Array(Math.min(cell.open, 4)) as _}<i class="due"
            ></i>{/each}
        </span>
      </button>
    {/each}
  </nav>
  {#if named.length}<p class="named">{named.join(" — ")}</p>{/if}

  <section
    class="today-card"
    aria-label={viewing
      ? `${dayWords(viewing, { weekday: "long" })}’s line`
      : "Today’s line"}
  >
    <ol class="line">
      {#each display as row, position (row.key)}
        {@const start = position === firstMark && firstMark !== lastMark}
        {@const end = position === lastMark && firstMark !== lastMark}
        {@const off =
          position < firstMark || position > lastMark || firstMark === lastMark}
        {#if row.kind === "head"}
          <li class="line-row head" class:off>
            <span></span><span class="rail"></span>
            <div class="body"><h2>{row.label}</h2></div>
          </li>
        {:else if row.kind === "note"}
          <li class="line-row note" class:off>
            <span></span><span class="rail"></span>
            <div class="body">
              <span
                class:read-error={row.tone === "error"}
                class:muted={row.tone === "muted"}
                role={row.tone ? "status" : undefined}>{row.text}</span
              >
              {#if row.action === "conversation"}<button
                  {disabled}
                  on:click={() => onNewConversation("", "")}
                  >New conversation</button
                >{/if}
            </div>
          </li>
        {:else if row.kind === "talk"}
          <li class="line-row past" class:start class:end class:off>
            <time></time>
            <span class="rail"><span class="dot small"></span></span>
            <div class="body">
              <button
                class="past-link"
                {disabled}
                on:click={() => onConversation(row.id)}
                ><span class="title">{row.label}</span>{" "}<span class="meta"
                  >{["Last conversation", places[row.id]]
                    .filter(Boolean)
                    .join(" · ")}</span
                ></button
              >
            </div>
          </li>
        {:else if row.kind === "past"}
          {@const item = row.item}
          <li class="line-row past" class:start class:end class:off>
            <time class="soft"
              >{item.type === "event" && item.item.all_day
                ? "All day"
                : clockTime(new Date(item.at).toISOString(), zone)}</time
            >
            <span class="rail"><span class="dot small"></span></span>
            <div class="body">
              {#if item.type === "event"}
                <span class="title">{pastTitle(item)}</span>
                <span class="meta">{pastMeta(item)}</span>
              {:else}
                <button
                  class="past-link"
                  {disabled}
                  on:click={() => openPast(item)}
                  ><span class="title">{pastTitle(item)}</span>{" "}<span
                    class="meta">{pastMeta(item)}</span
                  ></button
                >
              {/if}
            </div>
          </li>
        {:else if row.kind === "now"}
          <li class="line-row now" class:start class:end class:off>
            <time>{clockTime(now.toISOString(), zone)}</time>
            <span class="rail"
              ><span class="face"><KejtuMark size={18} /></span></span
            >
            <div class="body">
              <p>
                <span class="now-label">Now</span
                >{#if loaded && sentence}{" "}<span class="now-says"
                    >{sentence}</span
                  >{/if}
              </p>
            </div>
          </li>
        {:else if row.kind === "free"}
          {@const offer = offered[row.index]}
          <li class="line-row free" class:start class:end class:off>
            <time class="soft">{clockTime(row.stretch.starts_at, zone)}</time>
            <span class="rail dashed"><span class="dot open"></span></span>
            <div class="body">
              <div class="slot">
                <div class="slot-text">
                  <p>{freeLabel(row.stretch)}</p>
                  {#if offer?.task}<strong title={offer.task.title}
                      >{offer.task.title}</strong
                    >{/if}
                </div>
                {#if offer?.task}
                  {@const range = reservation(row.stretch)}
                  <div class="slot-actions">
                    <button
                      {disabled}
                      aria-label={`Reserve ${clockTime(range.starts_at, zone)}–${clockTime(range.ends_at, zone)} for ${offer.task.title}`}
                      on:click={() =>
                        offer.task && reserve(row.stretch, offer.task)}
                      >Reserve {clockTime(range.starts_at, zone)}–{clockTime(
                        range.ends_at,
                        zone,
                      )}</button
                    >
                    {#if offer.choices > 1}<button
                        class="cp-text"
                        {disabled}
                        on:click={() => {
                          turns[row.index]++;
                          turns = turns;
                        }}>Another task</button
                      >{/if}
                  </div>
                {/if}
              </div>
            </div>
          </li>
        {:else if row.kind === "loose"}
          {@const task = row.task}
          {@const place = placeOf(task)}
          <li class="line-row loose" class:start class:end class:off>
            <time></time>
            <span class="rail dashed"><span class="dot open"></span></span>
            <div class="body">
              <div class="slot">
                <input
                  type="checkbox"
                  class="cp-tick"
                  disabled={disabled || completing.has(task.id)}
                  aria-label={`Complete ${task.title}`}
                  on:change={(event) =>
                    void complete(task, event.currentTarget)}
                />
                <div class="slot-text">
                  <p>Whenever you like{place ? ` · ${place}` : ""}</p>
                  <button
                    class="carried-title"
                    {disabled}
                    title={task.title}
                    on:click={() =>
                      onOpen("tasks", "task-ref:" + task.read_ref)}
                    >{task.title}</button
                  >
                </div>
                {#if row.choices > 1}<div class="slot-actions">
                    <button
                      class="cp-text"
                      {disabled}
                      on:click={() => whenever++}>Another task</button
                    >
                  </div>{/if}
              </div>
            </div>
          </li>
        {:else if row.item.kind === "deadline"}
          {@const task = lineTasks.get(row.item.id)}
          <li class="line-row deadline" class:start class:end class:off>
            <time>{clockTime(row.item.starts_at, zone)}</time>
            <span class="rail"><span class="dot diamond"></span></span>
            <div class="body">
              <strong title={row.item.title}>{row.item.title}</strong>
              <span class="meta">{metaOf(row.item)}</span>
              {#if task}<div class="carried">
                  <input
                    type="checkbox"
                    class="cp-tick"
                    disabled={disabled || completing.has(task.id)}
                    aria-label={`Complete ${task.title}`}
                    on:change={(event) =>
                      void complete(task, event.currentTarget)}
                  />
                  <button
                    class="carried-title"
                    {disabled}
                    on:click={() =>
                      onOpen("tasks", "task-ref:" + task.read_ref)}
                    >{task.title}</button
                  >
                  {#if task.urgency === "high"}<span class="cp-tag">High</span
                    >{/if}
                </div>{/if}
            </div>
          </li>
        {:else if row.item === highlight}
          {@const item = row.item}
          <li class="line-row next" class:start class:end class:off>
            <time
              >{clockTime(item.starts_at, zone)}<span
                >{clockTime(item.ends_at, zone)}</span
              ></time
            >
            <span class="rail"><span class="dot filled"></span></span>
            <div class="body">
              <div class="next-card">
                <div class="next-title">
                  <strong title={item.title}>{item.title}</strong>
                  <span class="chip">{nextChip(item, now, zone)}</span>
                </div>
                <span class="meta">{metaOf(item)}</span>
                {#if item.course_id && courseTitle(item.course_id)}
                  <div class="next-actions">
                    <button {disabled} on:click={() => newConversation(item)}
                      >New conversation</button
                    >
                    <button
                      {disabled}
                      on:click={() =>
                        onOpen("semesters", "module:" + item.course_id)}
                      >Open module</button
                    >
                  </div>
                {/if}
              </div>
            </div>
          </li>
        {:else}
          <li class="line-row event" class:start class:end class:off>
            <time
              >{row.item.all_day
                ? "All day"
                : clockTime(
                    row.item.starts_at,
                    zone,
                  )}{#if !row.item.all_day}<span
                  >{clockTime(row.item.ends_at, zone)}</span
                >{/if}</time
            >
            <span class="rail"><span class="dot"></span></span>
            <div class="body">
              <strong title={row.item.title}>{row.item.title}</strong>
              <span class="meta">{metaOf(row.item)}</span>
            </div>
          </li>
        {/if}
      {/each}
    </ol>
  </section>
</section>

<style>
  .today.collection-page {
    margin: 0 auto;
    padding: 0 0 24px;
    container: today / inline-size;
  }
  p,
  h2,
  ol {
    margin: 0;
  }
  ol {
    list-style: none;
    padding: 0;
  }
  .today-head {
    margin-bottom: 20px;
  }
  .today-head > div:first-child {
    min-width: 0;
  }
  .period {
    text-align: right;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
  }
  .period strong {
    color: var(--ke-text-primary);
    font-weight: 500;
  }
  .ruler {
    display: flex;
    justify-content: flex-end;
    gap: 3px;
    margin-top: 7px;
  }
  .ruler span {
    width: 9px;
    height: 3px;
    border-radius: 2px;
    background: var(--ke-border);
  }
  .ruler .past {
    background: var(--ke-text-tertiary);
    opacity: 0.55;
  }
  .ruler .current {
    background: var(--ke-accent);
  }

  /* The week: one cell a day, with small marks for what happened (filled),
     what is fixed (diamond) and what is due (open). */
  .week {
    display: flex;
    gap: 4px;
  }
  .collection-page .day {
    flex: 1 1 0;
    min-width: 0;
    min-height: 0;
    padding: 8px 2px 9px;
    border: 0;
    border-radius: var(--ke-radius-md);
    background: var(--ke-surface-sidebar);
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
    line-height: 1.35;
    text-align: center;
  }
  .collection-page .day:hover:not(:disabled) {
    background: var(--ke-control-bg-hover);
    color: var(--ke-text-primary);
  }
  .collection-page .day.today {
    color: var(--ke-text-primary);
    font-weight: 600;
  }
  .collection-page .day.shown {
    background: var(--ke-control-bg);
    color: var(--ke-text-primary);
  }
  .day-label {
    display: block;
    overflow: hidden;
    white-space: nowrap;
  }
  .marks {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 3px;
    min-height: 9px;
    margin-top: 6px;
  }
  .marks i {
    flex: none;
    box-sizing: border-box;
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }
  .marks .did {
    width: 6px;
    height: 6px;
    background: var(--ke-text-tertiary);
  }
  .marks .due {
    border: 1.4px solid var(--ke-text-secondary);
  }
  .marks .fixed {
    margin: 0 2px;
    border-radius: 0;
    transform: rotate(45deg);
    border: 1.4px solid var(--ke-accent);
  }
  .named {
    margin: 8px 4px 0;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
  }

  .today-card {
    min-width: 0;
    margin-top: 16px;
    padding: 18px 20px 4px 16px;
    border-radius: var(--ke-radius-lg);
    background: var(--ke-surface-sidebar);
  }
  h2 {
    padding-top: 1px;
    color: var(--ke-text-secondary);
    font: 600 var(--ke-text-2xs) / 1.6 var(--ke-font-ui);
  }
  .meta,
  .muted {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
  }
  .read-error {
    color: var(--ke-danger);
    font-size: var(--ke-text-2xs);
    overflow-wrap: anywhere;
  }

  /* The line: a time column, the rail, then the row itself. */
  .line-row {
    display: grid;
    grid-template-columns: 46px 20px minmax(0, 1fr);
    column-gap: 10px;
  }
  .line-row time {
    padding-top: 1px;
    font-size: var(--ke-text-2xs);
    font-weight: 500;
    line-height: 1.35;
    font-variant-numeric: tabular-nums;
  }
  .line-row time span {
    display: block;
    font-weight: 400;
    color: var(--ke-text-tertiary);
  }
  .line-row time.soft {
    font-weight: 400;
    color: var(--ke-text-tertiary);
  }
  .now time {
    font-weight: 600;
    color: var(--ke-accent);
  }
  .rail {
    position: relative;
  }
  .rail::before {
    content: "";
    position: absolute;
    left: 8.5px;
    top: 0;
    bottom: 0;
    border-left: 1.5px solid var(--ke-border);
  }
  .rail.dashed::before {
    border-left-style: dashed;
    border-left-color: var(--ke-border-strong);
  }
  /* The rail runs from the first mark to the last and no further. */
  .start .rail::before {
    top: 9px;
  }
  .now.start .rail::before {
    top: 18px;
  }
  .end .rail::before {
    bottom: auto;
    height: 8px;
  }
  .next.end .rail::before,
  .free.end .rail::before,
  .loose.end .rail::before {
    height: 18px;
  }
  .off .rail::before {
    display: none;
  }
  .face {
    position: absolute;
    left: 0;
    top: 0;
    display: grid;
    place-items: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--ke-surface-sidebar);
    color: var(--ke-text-secondary);
  }
  .dot {
    position: absolute;
    left: 6px;
    top: 5px;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--ke-text-secondary);
  }
  .dot.small {
    left: 6.5px;
    top: 6px;
    width: 6px;
    height: 6px;
    background: var(--ke-text-tertiary);
  }
  .dot.filled {
    left: 5px;
    top: 15px;
    width: 9px;
    height: 9px;
    background: var(--ke-accent);
  }
  .dot.open {
    left: 5.5px;
    top: 15px;
    width: 8px;
    height: 8px;
    box-sizing: border-box;
    border: 1.5px solid var(--ke-border-strong);
    background: var(--ke-surface-sidebar);
  }
  .dot.diamond {
    left: 5.5px;
    width: 8px;
    height: 8px;
    box-sizing: border-box;
    border-radius: 0;
    transform: rotate(45deg);
    border: 1.5px solid var(--ke-accent);
    background: var(--ke-surface-sidebar);
  }
  .body {
    min-width: 0;
    padding-bottom: 14px;
  }
  .head .body {
    padding-bottom: 10px;
  }
  .past .body {
    padding-bottom: 11px;
  }
  .body > strong,
  .next-title strong,
  .slot-text strong {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: var(--ke-text-sm);
    font-weight: 500;
  }
  .body > .meta,
  .body > .title,
  .past-link .title,
  .past-link .meta {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* What happened reads as a record: plain text that opens what it names. */
  .collection-page .past-link {
    display: block;
    width: 100%;
    min-height: 0;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-sm, 6px);
    background: transparent;
    color: var(--ke-text-primary);
    text-align: left;
    font-size: var(--ke-text-xs);
    line-height: 1.45;
  }
  .collection-page .past-link:hover:not(:disabled) {
    background: transparent;
  }
  .collection-page .past-link:hover:not(:disabled) .title {
    text-decoration: underline;
    text-underline-offset: 2px;
  }
  .past .title {
    padding-top: 1px;
    line-height: 1.45;
  }
  .now-label {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
    font-weight: 600;
  }
  .now-says {
    margin-left: 12px;
  }
  .now .body p {
    padding-top: 1px;
    line-height: 1.35;
  }
  .note .body {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
  }
  .note .body > span:not(.read-error, .muted) {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
  }
  .next time,
  .free time {
    padding-top: 11px;
  }
  .next-card {
    padding: 11px 14px 12px;
    border-radius: var(--ke-radius-md);
    background: var(--ke-surface);
  }
  .next-title {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    min-width: 0;
  }
  .chip {
    flex: none;
    color: var(--ke-accent);
    font-size: var(--ke-text-2xs);
    font-weight: 600;
    white-space: nowrap;
  }
  .next-card > .meta {
    display: block;
    margin: 1px 0 10px;
  }
  .next-actions,
  .slot-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .slot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
    padding: 9px 12px 10px 14px;
    border: 1.5px dashed var(--ke-border-strong);
    border-radius: var(--ke-radius-md);
  }
  .slot-text {
    flex: 1 1 200px;
    min-width: 0;
  }
  .slot-text p {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-2xs);
  }
  .loose .slot {
    align-items: flex-start;
    gap: 8px 10px;
  }
  .loose .slot :global(.cp-tick) {
    margin-top: 3px;
  }
  .loose .slot-actions {
    align-self: center;
  }
  .slot-actions {
    flex: none;
  }
  .slot-actions :global(button) {
    white-space: nowrap;
  }
  .carried {
    display: flex;
    align-items: center;
    gap: 9px;
    margin-top: 7px;
    padding: 4px 10px;
    border-radius: var(--ke-radius-md);
    background: var(--ke-surface);
  }
  .collection-page .carried-title {
    flex: 1;
    min-width: 0;
    min-height: 32px;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--ke-text-primary);
    text-align: left;
    font-size: var(--ke-text-xs);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .collection-page .carried-title:hover:not(:disabled) {
    background: transparent;
  }
  .collection-page .slot-text .carried-title {
    display: block;
    width: 100%;
    min-height: 0;
    font-size: var(--ke-text-sm);
    font-weight: 500;
    line-height: 1.45;
  }

  @container today (max-width: 560px) {
    .period {
      text-align: left;
    }
    .ruler {
      justify-content: flex-start;
    }
  }
</style>
