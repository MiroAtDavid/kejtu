<script lang="ts">
  import { onMount } from "svelte";
  import KejtuMark from "$lib/design/KejtuMark.svelte";
  import type { KejtuGesture } from "$lib/design/kejtu-state";
  import { chatAppearance } from "$lib/design/theme";
  import { openWebLink, webUrl } from "$lib/api/web-links";
  import { browserSite } from "./html-preview";

  /** Why there is no page, in plain words. */
  export let reason: string;
  /** The address the reader wanted: their own browser can still have it. */
  export let url = "";
  /** Absent when trying again cannot help, as with a file. */
  export let retry: (() => void) | undefined = undefined;

  let mark: { play: (gesture: KejtuGesture) => Promise<void> } | undefined;
  onMount(() => {
    // Kejtu shakes its head once, after the page has settled.
    const shake = setTimeout(() => void mark?.play("no"), 180);
    return () => clearTimeout(shake);
  });
</script>

<!-- The page Kejtu shows when it has none: a short no, the reason, the way
     on. It stands where the page would, so nothing else in the dock moves. -->
<div class="trouble" role="alert">
  <span class="face"
    ><KejtuMark
      bind:this={mark}
      size={44}
      moves={$chatAppearance.rotateKejtu}
    /></span
  >
  <h3>Nah, not this one.</h3>
  <p>{reason}</p>
  {#if retry || webUrl(url)}
    <div class="ways">
      {#if retry}<button type="button" on:click={retry}>Try again</button>{/if}
      {#if webUrl(url)}<button
          type="button"
          title={url}
          on:click={() => void openWebLink(url).catch(() => {})}
          >Open {browserSite(url)} in your browser</button
        >{/if}
    </div>
  {/if}
</div>

<style>
  .trouble {
    align-self: center;
    justify-self: center;
    min-width: 0;
    max-width: 100%;
    padding: 18px;
    text-align: center;
    color: var(--ke-text-secondary);
    font: 13px/1.55 var(--ke-font-ui);
  }
  .face {
    display: inline-flex;
    color: var(--ke-accent);
  }
  h3 {
    margin: 10px 0 6px;
    color: var(--ke-text-primary);
    font-size: 15px;
  }
  p {
    max-width: 34ch;
    margin: 0 auto;
  }
  .ways {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 4px 6px;
    margin-top: 14px;
  }
  /* The first way on is the plain answer; a second one stays quieter. */
  button {
    max-width: 100%;
    min-height: 30px;
    padding: 0 12px;
    overflow: hidden;
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: var(--ke-soft-fill);
    color: var(--ke-text-primary);
    font: inherit;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: default;
  }
  button + button {
    background: transparent;
    color: var(--ke-text-secondary);
  }
  button:hover {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  button:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 1px;
  }
</style>
