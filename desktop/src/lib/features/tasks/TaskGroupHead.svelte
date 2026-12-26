<script lang="ts">
  import type { TaskGroup } from "./task-views";
  export let group: TaskGroup;
  /** Finished tasks per group; null while they are not known. */
  export let finished: Map<string, number> | null = null;
  /** The group holds finished work itself. */
  export let done = false;
  /** Stays at the left edge while the timeline moves sideways. */
  export let pinned = false;
  $: count = finished?.get(group.id);
  $: progress = done
    ? finished
      ? `${group.tasks.length} done`
      : ""
    : count === undefined
      ? ""
      : `${count} of ${count + group.tasks.length} done`;
</script>

{#if group.title}<h3 class:pinned>
    {group.title}{#if progress}<span>{progress}</span>{/if}
  </h3>{/if}

<style>
  h3 {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 9px;
    margin: 0;
    padding: 18px 0 5px;
    color: var(--ke-text-primary);
    font: 600 var(--ke-text-xs) / 18px var(--ke-font-ui);
    overflow-wrap: anywhere;
  }
  h3.pinned {
    position: sticky;
    left: 0;
    width: max-content;
    max-width: min(100%, 90vw);
  }
  span {
    color: var(--ke-text-tertiary);
    font-weight: 400;
  }
</style>
