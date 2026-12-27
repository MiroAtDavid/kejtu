<script lang="ts">
  import type { Picture } from "$lib/api/wire.generated";
  import Preview from "./Preview.svelte";
  export let family: Picture[] = [];
  export let current: string;
  export let row = false;
  export let onPick: (item: Picture) => void;
</script>

<div class="versions" class:row role="group" aria-label="Versions">
  {#each family as item, index (item.id)}
    <button
      type="button"
      class:current={item.id === current}
      aria-current={item.id === current ? "true" : undefined}
      aria-label={`Version ${index + 1} of ${family.length}`}
      title={item.prompt}
      on:click={() => onPick(item)}><Preview picture={item} /></button
    >
  {/each}
</div>

<style>
  .versions {
    position: relative;
    z-index: 1;
    display: flex;
    flex: none;
    flex-direction: column;
    gap: 9px;
    align-self: center;
    width: 46px;
  }
  .versions.row {
    flex-direction: row;
    align-self: auto;
    width: auto;
  }
  button {
    width: 46px;
    height: 56px;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-md);
    background: none;
    opacity: 0.55;
    cursor: pointer;
    transition: opacity var(--ke-motion-fast);
  }
  .row button {
    width: 48px;
    height: 48px;
  }
  button:hover {
    opacity: 0.85;
  }
  button:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 3px;
  }
  .current {
    opacity: 1;
    box-shadow:
      0 0 0 2px var(--ke-surface),
      0 0 0 3.5px var(--ke-text-secondary);
  }
</style>
