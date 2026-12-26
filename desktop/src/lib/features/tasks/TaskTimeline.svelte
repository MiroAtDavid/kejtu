<script lang="ts">
  // Tasks hung on their days. The dates stay at the top of the window while the
  // page scrolls; both move sideways together through one scroll owner (rows).
  import { onDestroy, tick } from "svelte";
  import type { TaskRecord } from "$lib/api/wire.generated";
  import {
    DAY_WIDTH,
    dayNumber,
    dayText,
    hoursLabel,
    namePlace,
    timelineDays,
    timelineRange,
    timelineRows,
    weekday,
    type NamePlace,
    type Reserved,
    type TaskGroup,
    type TimelineRow,
  } from "./task-views";
  import TaskGroupHead from "./TaskGroupHead.svelte";

  export let groups: TaskGroup[] = [];
  export let reserved: Reserved[] = [];
  /** Finished tasks per group; null while they are not known. */
  export let finished: Map<string, number> | null = null;
  export let today: string;
  export let zone: string;
  export let disabled = false;
  export let completionDisabled = false;
  export let onOpen: (task: TaskRecord) => void;
  export let onComplete: (task: TaskRecord, done: boolean) => void;
  /** Pixels between today and the left edge, kept while a task is open. Null
   *  shows today. */
  export let position: number | null = null;

  /** Undated tasks shown before the rest waits behind "more". */
  const SHOWN = 3;
  const TICK = 16;
  const INSET = (DAY_WIDTH - TICK) / 2;
  const HOUR = 8;
  const BAR = 34;

  let frame: HTMLDivElement, strip: HTMLDivElement, rows: HTMLDivElement;
  let room = 0;
  let from = 0;
  let at: number | null = position;
  let away: "" | "left" | "right" = "";
  let opened = new Set<number>();
  let unfolded = new Set<string>();

  $: now = dayNumber(today);
  $: tasks = groups.flatMap((group) => group.tasks);
  $: done = tasks.length > 0 && tasks.every((task) => task.outcome !== "open");
  $: range = timelineRange(tasks, today, zone);
  $: ids = new Set(tasks.map((task) => task.id));
  $: sessions = reserved.filter((item) => ids.has(item.taskId));
  $: hours = sessions.reduce(
    (sum, item) =>
      sum.set(item.day, (sum.get(item.day) ?? 0) + Math.max(0, item.minutes)),
    new Map<number, number>(),
  );
  $: perMinute = Math.min(HOUR / 60, BAR / Math.max(1, ...hours.values()));
  $: sections = groups.map((group) => ({
    group,
    rows: timelineRows(group.tasks, sessions, today, zone, range.first),
  }));
  $: layout = timelineDays(
    range.first,
    Math.max(
      range.last + 14,
      now + (done ? 14 : 56),
      range.first + Math.ceil(room / DAY_WIDTH) + 14,
    ),
    [
      ...hours.keys(),
      ...sections.flatMap((section) => section.rows.map((row) => row.day)),
    ],
    now,
    opened,
  );
  $: todayX = layout.at.get(now) ?? 0;
  $: if (position === null) at = null;
  $: void arrange(layout, room, position);

  const reduced = () =>
    !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  /** Open work starts with yesterday; finished work ends with today. */
  function home() {
    if (done) return Math.max(0, todayX - room * 0.7);
    return layout.at.get(now - 1) ?? todayX;
  }
  // New rows, an opened fold or a new width keep today where it was.
  async function arrange(..._changed: unknown[]) {
    await tick();
    if (!rows || !room) return;
    rows.scrollLeft = at === null ? home() : todayX + at;
    follow();
    settle();
  }
  let timer: ReturnType<typeof setTimeout> | undefined;
  function follow() {
    // Before the first arrangement a movement is only the browser revealing a
    // focused task; it must not replace the kept place.
    if (!rows || !strip || !room) return;
    const left = rows.scrollLeft;
    strip.scrollLeft = left;
    at = left - todayX;
    away =
      todayX + DAY_WIDTH <= left
        ? "left"
        : todayX >= left + room - DAY_WIDTH / 2
          ? "right"
          : "";
    clearTimeout(timer);
    timer = setTimeout(settle, 120);
  }
  /** Names take their places once the movement rests, never during it. */
  function settle() {
    clearTimeout(timer);
    if (!rows || !room) return;
    from = rows.scrollLeft;
    position = at;
  }
  function toToday() {
    rows.scrollTo?.({ left: home(), behavior: reduced() ? "auto" : "smooth" });
    rows.focus({ preventScroll: true });
  }
  function openFold(day: number) {
    opened = new Set(opened).add(day);
    // The field itself goes away; the keyboard stays in the timeline.
    rows.focus({ preventScroll: true });
  }

  // On the dates a wheel turns through time and a pointer drags it.
  function turn(event: WheelEvent) {
    if (event.ctrlKey) return;
    const sideways = Math.abs(event.deltaX) > Math.abs(event.deltaY);
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? room : 1;
    const before = rows.scrollLeft;
    rows.scrollLeft += (sideways ? event.deltaX : event.deltaY) * unit;
    // At either end the page scrolls on.
    if (rows.scrollLeft !== before) event.preventDefault();
  }
  let held: { x: number; left: number } | null = null;
  function grab(event: PointerEvent) {
    if (event.button !== 0 || (event.target as Element).closest("button"))
      return;
    held = { x: event.clientX, left: rows.scrollLeft };
    strip.setPointerCapture?.(event.pointerId);
  }
  function drag(event: PointerEvent) {
    if (held) rows.scrollLeft = held.left + held.x - event.clientX;
  }

  // The timeline runs on to the window's edge, past the page's own column.
  function reach(node: HTMLElement) {
    if (typeof ResizeObserver === "undefined") return;
    let scroller = node.parentElement;
    const between: HTMLElement[] = [];
    while (
      scroller &&
      !/(auto|scroll)/.test(getComputedStyle(scroller).overflowY)
    ) {
      between.push(scroller);
      scroller = scroller.parentElement;
    }
    const edge = scroller ?? document.documentElement;
    let frameId = 0;
    const measure = () => {
      cancelAnimationFrame(frameId);
      frameId = requestAnimationFrame(() => {
        if (!node.offsetParent) return;
        const start = node.getBoundingClientRect().left;
        const end = edge.getBoundingClientRect().left + edge.clientWidth;
        const width = Math.max(0, Math.floor(end - start));
        if (width !== room) room = width;
      });
    };
    const observer = new ResizeObserver(measure);
    for (const element of [edge, ...between]) observer.observe(element);
    measure();
    return {
      destroy() {
        observer.disconnect();
        cancelAnimationFrame(frameId);
      },
    };
  }
  onDestroy(() => clearTimeout(timer));

  let pen: CanvasRenderingContext2D | null | undefined;
  let family = "";
  const widths = new Map<string, number>();
  function textWidth(text: string, size: number) {
    const key = `${size}\n${text}`;
    const known = widths.get(key);
    if (known !== undefined) return known;
    pen ??= document.createElement("canvas").getContext("2d");
    if (!pen) return 0;
    family ||= getComputedStyle(frame).fontFamily;
    pen.font = `${size}px ${family}`;
    const width = Math.ceil(pen.measureText(text).width) + 1;
    widths.set(key, width);
    return width;
  }
  function placeOf(
    row: TimelineRow,
    x: number,
    left: number,
    width: number,
  ): NamePlace {
    // Nothing is measured before the timeline knows its own width.
    if (!width) return namePlace(x, 0, 0, 0);
    const name =
      textWidth(row.task.title, 12.5) +
      (row.note ? textWidth(row.note, 11) + 8 : 0);
    return namePlace(x, name, left, width);
  }
  const tail = (list: TimelineRow[]) =>
    list.filter((row) => row.label === "Anytime").length;
  function visible(list: TimelineRow[], all: boolean) {
    const undated = tail(list);
    // One hidden task would only trade a row for a row.
    return all || undated <= SHOWN + 1
      ? list
      : list.slice(0, list.length - undated + SHOWN);
  }
  const joined = (row: TimelineRow, next: TimelineRow | undefined) =>
    !!next &&
    next.day === row.day &&
    (next.label === "Anytime") === (row.label === "Anytime");
  const dayName = (day: number) =>
    new Intl.DateTimeFormat(undefined, {
      weekday: "short",
      timeZone: "UTC",
    }).format(new Date(dayText(day) + "T12:00:00Z"));
</script>

<div
  class="timeline"
  bind:this={frame}
  use:reach
  style:width={room ? `${room}px` : null}
>
  <div class="dates">
    <!-- svelte-ignore a11y_no_static_element_interactions (A pointer shortcut; the rows below scroll with the keyboard.) -->
    <div
      class="strip"
      class:held
      bind:this={strip}
      on:wheel|nonpassive={turn}
      on:pointerdown={grab}
      on:pointermove={drag}
      on:pointerup={() => (held = null)}
      on:pointercancel={() => (held = null)}
    >
      <div class="days" style:width={`${layout.width}px`}>
        <div aria-hidden="true">
          {#each layout.months as month (month.key)}<div
              class="month"
              style:left={`${month.x}px`}
              style:width={`${month.width}px`}
            >
              <span>{month.label}</span>
            </div>{/each}
          {#each layout.days as { day, x } (day)}
            {@const reservedMinutes = hours.get(day) ?? 0}
            {@const bar = Math.max(3, Math.round(reservedMinutes * perMinute))}
            <div
              class="day"
              class:past={day < now}
              class:weekend={weekday(day) > 4}
              class:today={day === now}
              data-day={dayText(day)}
              style:left={`${x}px`}
            >
              <div class="tile">
                <span class="weekday">{dayName(day)}</span><span class="number"
                  >{new Date(dayText(day) + "T12:00:00Z").getUTCDate()}</span
                >
              </div>
              {#if reservedMinutes}<span
                  class="hours"
                  style:bottom={`${bar + 1}px`}
                  >{hoursLabel(reservedMinutes)}</span
                ><span class="bar" style:height={`${bar}px`}></span>{/if}
            </div>
          {/each}
        </div>
        {#each layout.folds as fold (fold.day)}<button
            class="fold"
            title="Show these weeks"
            style:left={`${fold.x}px`}
            on:click={() => openFold(fold.day)}
            >{fold.weeks.toLocaleString()} empty weeks</button
          >{/each}
      </div>
    </div>
    {#if away}<button class="to-today {away}" on:click={toToday}>Today</button
      >{/if}
  </div>
  <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users scroll the timeline sideways.) -->
  <div
    class="rows"
    bind:this={rows}
    on:scroll={follow}
    tabindex="0"
    role="region"
    aria-label="Task timeline"
  >
    <div class="track" style:width={`${layout.width}px`}>
      {#each sections as section (section.group.id)}
        {@const list = visible(section.rows, unfolded.has(section.group.id))}
        {@const hidden = section.rows.length - list.length}
        <section>
          <TaskGroupHead group={section.group} {finished} {done} pinned />
          <ul aria-label={section.group.title || undefined}>
            {#each list as row, index (row.task.id)}
              {@const x = (layout.at.get(row.day) ?? 0) + INSET}
              {@const start = row.before.length
                ? (layout.at.get(row.before[0].day) ?? 0) + INSET + TICK / 2
                : x}
              {@const place = placeOf(row, x, from, room)}
              {@const named =
                index === 0 ||
                list[index - 1].label !== row.label ||
                list[index - 1].day !== row.day}
              {@const edge = place.side === "before" || place.side === "after"}
              {@const beside =
                !room || start - 7 - from >= textWidth(row.label, 10.5)}
              <li data-task={row.task.id} class={place.side}>
                {#if joined(row, list[index + 1]) || (hidden && index === list.length - 1)}<span
                    class="join"
                    class:loose={row.label === "Anytime"}
                    style:left={`${x + TICK / 2 - 0.5}px`}
                    aria-hidden="true"
                  ></span>{/if}
                {#each row.before as item (item.day)}
                  {@const dot = (layout.at.get(item.day) ?? 0) + DAY_WIDTH / 2}
                  <span
                    class="lead"
                    style:left={`${dot}px`}
                    style:width={`${Math.max(0, x - dot)}px`}
                    aria-hidden="true"
                  ></span><span
                    class="spot"
                    role="img"
                    style:left={`${dot - 3.5}px`}
                    title={`Also reserved ${item.label}, ${item.time}`}
                    aria-label={`Also reserved ${item.label}, ${item.time}`}
                  ></span>
                {/each}
                {#if named && place.side === "right" && beside}<span
                    class="when"
                    style:right={`calc(100% - ${start - 7}px)`}
                    >{row.label}</span
                  >{/if}
                {#if row.task.outcome !== "cancelled"}<input
                    type="checkbox"
                    class="cp-tick"
                    class:loose={row.loose}
                    style:left={`${x}px`}
                    checked={row.task.outcome === "done"}
                    disabled={disabled || completionDisabled}
                    aria-label={`${row.task.outcome === "done" ? "Reopen" : "Complete"} ${row.task.title}`}
                    on:change={(event) =>
                      onComplete(row.task, event.currentTarget.checked)}
                  />{/if}
                <div
                  class="name"
                  style:left={place.side === "right"
                    ? `${x + TICK + 8}px`
                    : null}
                  style:right={place.side === "left"
                    ? `calc(100% - ${x - 8}px)`
                    : null}
                  style:max-width={place.max === null ? null : `${place.max}px`}
                >
                  <button
                    class="task-row"
                    class:done={row.task.outcome === "done"}
                    title={place.max === null ? undefined : row.task.title}
                    {disabled}
                    on:click={() => onOpen(row.task)}>{row.task.title}</button
                  >
                  {#if row.note}<span class="note">{row.note}</span>{/if}
                  {#if edge || (named && place.side === "right" && !beside)}<span
                      class="when">{row.label}</span
                    >{:else if !named}<span class="cp-sr">{row.label}</span
                    >{/if}
                </div>
                {#if named && place.side === "left"}<span
                    class="when"
                    style:left={`${x + TICK + 8}px`}>{row.label}</span
                  >{/if}
              </li>
            {/each}
            {#if hidden}
              {@const x = (layout.at.get(now) ?? 0) + INSET}
              {@const place = namePlace(x, 60, from, room)}
              <li class={place.side}>
                <div
                  class="name"
                  style:left={place.side === "right"
                    ? `${x + TICK + 8}px`
                    : null}
                  style:right={place.side === "left"
                    ? `calc(100% - ${x - 8}px)`
                    : null}
                >
                  <button
                    class="more"
                    on:click={() =>
                      (unfolded = new Set(unfolded).add(section.group.id))}
                    >{hidden} more</button
                  >
                </div>
              </li>
            {/if}
          </ul>
        </section>
      {/each}
    </div>
  </div>
</div>

<style>
  .timeline {
    --row: 30px;
    position: relative;
    min-width: 0;
  }
  .dates {
    position: sticky;
    top: 0;
    z-index: 3;
    background: var(--ke-surface);
  }
  .strip {
    height: 128px;
    overflow: hidden;
    border-bottom: 1px solid var(--ke-border-strong);
    cursor: grab;
    touch-action: pan-y;
    user-select: none;
    -webkit-user-select: none;
  }
  .strip.held {
    cursor: grabbing;
  }
  /* The days go on past the edge; they fade instead of being cut. */
  .dates::after {
    content: "";
    position: absolute;
    inset: 0 0 0 auto;
    width: 64px;
    background: linear-gradient(90deg, transparent, var(--ke-surface));
    pointer-events: none;
  }
  .days {
    position: relative;
    height: 100%;
  }
  .month {
    position: absolute;
    top: 0;
  }
  .month span {
    position: sticky;
    left: 0;
    display: inline-block;
    padding-left: 4px;
    color: var(--ke-text-primary);
    font: 400 15px/20px var(--ke-font-heading);
    white-space: nowrap;
  }
  .day {
    position: absolute;
    top: 28px;
    bottom: 0;
    width: 40px;
    color: var(--ke-text-primary);
    text-align: center;
  }
  .tile {
    display: flex;
    flex-direction: column;
    margin: 0 2px;
    padding: 4px 0 3px;
    border-radius: var(--ke-radius-md);
  }
  .weekday {
    color: var(--ke-text-tertiary);
    font-size: 10.5px;
    line-height: 14px;
  }
  .number {
    font: 400 21px/27px var(--ke-font-heading);
  }
  .weekend .number,
  .past .number {
    color: var(--ke-text-tertiary);
  }
  .past .tile {
    opacity: 0.7;
  }
  .today .tile {
    background: var(--ke-surface-inset);
  }
  .today .weekday,
  .today .number {
    color: var(--ke-text-primary);
  }
  .hours {
    position: absolute;
    inset-inline: 0;
    color: var(--ke-text-tertiary);
    font-size: 10.5px;
    line-height: 14px;
    white-space: nowrap;
  }
  .bar {
    position: absolute;
    inset: auto 9px 0;
    border-radius: 4px 4px 0 0;
    background: color-mix(
      in srgb,
      var(--ke-marker-blue) 45%,
      var(--ke-surface)
    );
  }
  .fold {
    position: absolute;
    top: 28px;
    width: 64px;
    height: 50px;
    padding: 0 4px;
    border-radius: var(--ke-radius-md);
    background: var(--ke-soft-fill);
    color: var(--ke-text-secondary);
    font-size: 11px;
    line-height: 15px;
  }
  .to-today {
    position: absolute;
    top: 37px;
    z-index: 1;
    min-height: 30px;
    box-shadow: 0 0 0 6px var(--ke-surface);
    color: var(--ke-text-primary);
    font-size: 11.5px;
  }
  .to-today.left {
    left: 0;
  }
  .to-today.right {
    right: 18px;
  }
  .rows {
    overflow-x: auto;
    overflow-y: hidden;
    overscroll-behavior-x: contain;
    scrollbar-width: none;
    padding-bottom: 4px;
  }
  .rows::-webkit-scrollbar {
    display: none;
  }
  .rows:focus {
    outline: none;
  }
  .rows:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 3px;
  }
  .track {
    /* A name may stand past the last day; it must not widen the rows beyond
       the dates, or the two would drift apart at the far end. */
    overflow: clip;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    position: relative;
    display: flex;
    height: var(--row);
  }
  .cp-tick {
    position: absolute;
    top: 7px;
    z-index: 1;
  }
  .cp-tick.loose {
    border-style: dashed;
  }
  .join {
    position: absolute;
    top: 23px;
    height: 14px;
    border-left: 1px solid var(--ke-border-strong);
  }
  .join.loose {
    border-left-style: dashed;
  }
  .lead {
    position: absolute;
    top: 15px;
    height: 1px;
    background: var(--ke-border-strong);
  }
  .spot {
    position: absolute;
    top: 11.5px;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--ke-marker-blue);
  }
  .name {
    position: absolute;
    display: flex;
    align-items: center;
    gap: 8px;
    height: var(--row);
    white-space: nowrap;
  }
  .left .name {
    z-index: 1;
    background: var(--ke-surface);
  }
  /* A task whose day is out of view waits at that edge with its date. */
  .before .name,
  .after .name {
    position: sticky;
    max-width: 100%;
    color: var(--ke-text-secondary);
  }
  .before .name {
    left: 0;
  }
  .before .when {
    order: -1;
  }
  .after .name {
    right: 18px;
    margin-left: auto;
  }
  .task-row,
  .more {
    min-width: 0;
    min-height: 24px;
    margin: 0;
    padding: 0;
    overflow: hidden;
    border: 0;
    background: transparent;
    color: var(--ke-text-primary);
    font-size: 12.5px;
    line-height: 20px;
    text-align: left;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .task-row:hover:not(:disabled),
  .more:hover:not(:disabled) {
    background: transparent;
    text-decoration: underline;
    text-decoration-color: var(--ke-border-strong);
    text-underline-offset: 3px;
  }
  .task-row.done {
    color: var(--ke-text-secondary);
  }
  .before .task-row,
  .after .task-row,
  .more {
    color: var(--ke-text-secondary);
  }
  .note {
    flex: none;
    color: color-mix(
      in srgb,
      var(--ke-marker-blue) 55%,
      var(--ke-text-primary)
    );
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }
  .when {
    flex: none;
    color: var(--ke-text-tertiary);
    font-size: 10.5px;
    line-height: var(--row);
    white-space: nowrap;
  }
  li > .when {
    position: absolute;
    top: 0;
  }
</style>
