<script lang="ts">
  import type { TaskRecord } from "$lib/api/wire.generated";
  import TaskGroupHead from "./TaskGroupHead.svelte";
  import {
    dayNumber,
    dueLabel,
    type Reserved,
    type TaskGroup,
  } from "./task-views";
  export let groups: TaskGroup[] = [];
  export let reserved: Reserved[] = [];
  export let finished: Map<string, number> | null = null;
  export let today: string;
  export let disabled = false;
  export let completionDisabled = false;
  export let onOpen: (task: TaskRecord) => void;
  export let onComplete: (task: TaskRecord, done: boolean) => void;

  /** Cards shown per column before the rest waits behind "more". */
  const SHOWN = 6;
  let unfolded = new Set<string>();
  $: done = groups.some((group) =>
    group.tasks.some((task) => task.outcome !== "open"),
  );
  // The card names the time reserved on the day it is due.
  $: times = new Map(
    [...reserved]
      .reverse()
      .map((item) => [`${item.taskId} ${item.day}`, item.time]),
  );
  $: timeOf = (task: TaskRecord) =>
    task.due ? times.get(`${task.id} ${dayNumber(task.due)}`) : undefined;
</script>

<div class="board">
  {#each groups as group (group.id)}
    {@const all = unfolded.has(group.id) || group.tasks.length <= SHOWN + 1}
    <section>
      <TaskGroupHead {group} {finished} {done} />
      <ul aria-label={group.title || undefined}>
        {#each all ? group.tasks : group.tasks.slice(0, SHOWN) as task (task.id)}
          {@const urgency = task.urgency ?? "medium"}
          {@const time = timeOf(task)}
          <li class="cp-card" data-task={task.id}>
            {#if task.outcome !== "cancelled"}<input
                type="checkbox"
                class="cp-tick"
                checked={task.outcome === "done"}
                disabled={disabled || completionDisabled}
                aria-label={`${task.outcome === "done" ? "Reopen" : "Complete"} ${task.title}`}
                on:change={(event) =>
                  onComplete(task, event.currentTarget.checked)}
              />{/if}
            <div class="card">
              <button
                class="task-row"
                class:done={task.outcome === "done"}
                {disabled}
                on:click={() => onOpen(task)}>{task.title}</button
              >
              <div class="facts">
                <span
                  >{dueLabel(task, today)}{#if time}{" · "}{time}{/if}</span
                >
                <span
                  class="cp-tag"
                  class:high={urgency === "high"}
                  aria-label={`Urgency: ${urgency}`}
                  >{urgency[0].toUpperCase() + urgency.slice(1)}</span
                >
              </div>
            </div>
          </li>
        {/each}
      </ul>
      {#if !all}<button
          class="cp-text more"
          on:click={() => (unfolded = new Set(unfolded).add(group.id))}
          >{group.tasks.length - SHOWN} more</button
        >{/if}
    </section>
  {/each}
</div>

<style>
  .board {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr));
    align-items: start;
    gap: 6px 16px;
  }
  section {
    min-width: 0;
  }
  ul {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 0;
    padding: 5px 0 0;
    list-style: none;
  }
  li {
    display: flex;
    gap: 10px;
    padding: 11px 12px 10px;
  }
  li:hover {
    border-color: var(--ke-border-strong);
  }
  .cp-tick {
    margin-top: 1px;
  }
  .card {
    flex: 1;
    min-width: 0;
  }
  .task-row {
    display: block;
    width: 100%;
    min-height: 18px;
    margin: 0;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--ke-text-primary);
    font-size: 12.5px;
    line-height: 18px;
    text-align: left;
    overflow-wrap: anywhere;
  }
  .task-row:hover:not(:disabled) {
    background: transparent;
  }
  .task-row.done {
    color: var(--ke-text-secondary);
    text-decoration: line-through;
  }
  .facts {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-top: 8px;
    color: var(--ke-text-tertiary);
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
  }
  .high {
    color: var(--ke-text-primary);
    font-weight: 600;
  }
  .more {
    margin-top: 8px;
  }
</style>
