<script lang="ts">
  import { onDestroy } from "svelte";
  import type { Turn } from "$lib/api/wire.generated";
  import CommandOutput from "$lib/features/development/CommandOutput.svelte";
  import ActivityFold from "./ActivityFold.svelte";
  import ConnectionResults from "$lib/features/settings/ConnectionResults.svelte";
  import WebSources from "$lib/features/web/WebSources.svelte";
  import {
    activityToolName,
    duration,
    groupActivity,
    groupLabel,
    operationLabel,
    receipt,
    type Operation,
    type ReadInspection,
  } from "./reply-activity";

  export let turn: Turn;
  export let readInspection: ReadInspection;
  export let shellRevision = "";
  export let paused = false;
  export let narration = "";
  export let onInspect: () => void;

  let rows: Operation[] = [];
  let groupsOpen: Record<number, boolean> = {};
  let rowsOpen: Record<number, boolean> = {};
  let error = false;
  let loaded = false;
  let generation = 0;
  let timer: ReturnType<typeof setTimeout>;
  let identity = "";
  let owner = "";
  let grant = "";
  let hidden = typeof document !== "undefined" && document.hidden;
  $: visible = !hidden;
  $: live = turn.status === "running";
  $: groups = groupActivity(rows);
  // The text stream can arrive before an operation is reserved. Keep that
  // public update visible even if the activity page is late or unavailable.
  $: lastProgress = rows.findLast((row) => row.progress);
  $: inList =
    !!lastProgress?.progress &&
    (lastProgress.progress === narration ||
      (lastProgress.progress.endsWith("…") &&
        narration.startsWith(lastProgress.progress.slice(0, -1))));
  $: key = [turn.id, turn.status, shellRevision, paused, visible].join(":");
  $: if (key !== identity) {
    identity = key;
    if (owner !== turn.id || grant !== shellRevision) {
      rows = [];
      loaded = false;
      rowsOpen = {};
      groupsOpen = {};
      owner = turn.id;
      grant = shellRevision;
    }
    restart();
  }

  function restart() {
    clearTimeout(timer);
    generation++;
    if (visible && !paused) void read(generation);
  }

  async function read(
    token: number,
    cursor: string | null = null,
    prefix: Operation[] = [],
  ) {
    const id = turn.id;
    error = false;
    try {
      // The service pages operations alone. Consume all pages on expansion,
      // then poll only from the first page with unsettled operations.
      const seen = new Set<string>();
      let next = cursor;
      let current = prefix;
      let refresh = cursor;
      let stable = prefix;
      let pending = false;
      do {
        const page = await readInspection(id, next, "activity");
        if (token !== generation) return;
        const batch = page.items.filter(
          (item): item is Operation => item.kind === "tool_delivery",
        );
        if (!pending) {
          refresh = next;
          stable = current;
          pending = batch.some(
            (row) =>
              row.state !== "submitted" ||
              (row.job && row.command_status === "running"),
          );
        }
        current = current.concat(batch);
        next = page.next_cursor;
        if (next && (seen.has(next) || !batch.length)) throw Error();
        if (next) seen.add(next);
        // Keep open rows mounted through a multi-page terminal refresh.
        if (!next || current.length >= rows.length) rows = current;
        loaded = true;
      } while (next);
      if (
        turn.status === "running" ||
        rows.some((row) => row.job && row.command_status === "running")
      )
        timer = setTimeout(() => void read(token, refresh, stable), 1000);
    } catch {
      if (token === generation) error = true;
    }
  }

  onDestroy(() => {
    generation++;
    clearTimeout(timer);
  });
</script>

<svelte:document on:visibilitychange={() => (hidden = document.hidden)} />

<div class="timeline" role="region" aria-label="Reply activity">
  {#each groups as group (group.rows[0].ordinal)}
    {@const first = group.rows[0]}
    {@const single = group.rows.length === 1}
    {@const open = !!groupsOpen[first.ordinal]}
    {#if first.progress}<p class="progress">
        {first === lastProgress && inList ? narration : first.progress}
      </p>{/if}
    {#if !single}
      <button
        class="line"
        type="button"
        aria-expanded={open}
        on:click={() => {
          onInspect();
          groupsOpen[first.ordinal] = !open;
        }}>{groupLabel(group, live)}</button
      >
    {/if}
    <ActivityFold open={single || open}>
      <div class:nested={!single}>
        {#each group.rows as row (row.ordinal)}
          {@const inspecting = !!rowsOpen[row.ordinal]}
          <button
            type="button"
            class="line operation"
            aria-expanded={inspecting}
            on:click={() => {
              onInspect();
              // A single command can become the first row in a group on the next poll.
              const next = !inspecting;
              rowsOpen[row.ordinal] = next;
              if (single) groupsOpen[first.ordinal] = next;
            }}
          >
            <span>{operationLabel(row, live)}</span>
            {#if !inspecting && row.elapsed_ms != null}<span class="time"
                >{duration(row.elapsed_ms)}</span
              >{/if}
          </button>
          <ActivityFold open={inspecting}>
            <div class="detail">
              {#if row.job && shellRevision}
                {#key `${shellRevision}:${row.job.number}`}
                  <CommandOutput
                    conversation={turn.conversation_id}
                    turn={turn.id}
                    revision={shellRevision}
                    job={row.job}
                  />
                {/key}
              {:else}
                <p>
                  <code>{activityToolName(row.name)}</code> · {receipt(
                    row,
                    live,
                  )}
                </p>
              {/if}
            </div>
          </ActivityFold>
        {/each}
      </div>
    </ActivityFold>
  {/each}
  {#if narration && !inList}<p class="progress">{narration}</p>{/if}
  {#if error}
    <p role="status">
      Couldn’t load activity. <button
        class="retry"
        type="button"
        on:click={restart}>Retry</button
      >
    </p>
  {:else if paused}
    <p role="status">Activity updates paused.</p>
  {:else if !loaded}
    <p role="status">Loading activity…</p>
  {:else if live && !rows.length}
    <p>No tools used yet.</p>
  {/if}
  {#if !live && rows.some((row) => row.name === "web_search" || row.name === "web_read")}
    <WebSources turnId={turn.id} />
  {/if}
  {#if !live && rows.some((row) => row.name === "mcp_call")}
    <ConnectionResults turnId={turn.id} />
  {/if}
</div>

<style>
  .timeline {
    min-width: 0;
    font-size: var(--ke-text-xs);
    line-height: 1.65;
    color: var(--ke-text-tertiary);
    overflow-wrap: anywhere;
  }
  p {
    margin: 0.3rem 0;
  }
  .progress {
    white-space: pre-wrap;
    color: var(--ke-text-secondary);
    font-size: var(--ke-chat-answer-size);
    margin-block: 0.65rem 0.35rem;
  }
  .progress:first-child {
    margin-top: 0;
  }
  .nested {
    margin: 0.2rem 0 0.35rem 0.2rem;
    padding-inline-start: 0.9rem;
    border-left: 1px solid var(--ke-border);
  }
  button {
    background: none;
    color: inherit;
    border: 0;
    font: inherit;
    cursor: pointer;
    padding: 0;
  }
  .line {
    display: flex;
    align-items: baseline;
    max-width: 100%;
    padding-block: 0.2rem;
    text-align: start;
    gap: 0.6rem;
  }
  .line span:first-child {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .time {
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .retry {
    text-decoration: underline;
  }
  button:hover,
  button[aria-expanded="true"],
  button:focus-visible {
    color: var(--ke-text-primary);
  }
  button:focus-visible {
    outline: 2px solid var(--ke-border-strong);
    outline-offset: 2px;
  }
  .detail {
    color: var(--ke-text-secondary);
    margin-block: 0.25rem 0.5rem;
    background: var(--ke-surface-inset);
    border-radius: var(--ke-radius-sm);
    border: 1px solid var(--ke-border);
    overflow: hidden;
  }
  .detail p {
    padding-inline: 0.75rem;
  }
</style>
