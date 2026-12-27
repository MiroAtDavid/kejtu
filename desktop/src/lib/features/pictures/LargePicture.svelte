<script lang="ts">
  import { onMount } from "svelte";
  import type { Picture } from "$lib/api/wire.generated";
  import { revealContent } from "$lib/design/page-fade";
  import PictureLight from "./PictureLight.svelte";
  import { expected, land, lift } from "./picture-motion";
  import { keptThumbnail, message, original, shape } from "./pictures";
  export let picture: Picture;
  export let error = "";
  export let glow: "edge" | "page" = "edge";
  /** A second click puts the picture back. */
  export let onBack: () => void;
  let art: HTMLElement;
  let src = "",
    shown: Picture | null = null;
  const coming = expected(picture.id);
  let settled = !coming;
  let arrive: () => void;
  const arrived = new Promise<void>((resolve) => (arrive = resolve));

  onMount(() => {
    if (!coming) {
      revealContent(art);
      arrive();
      return;
    }
    const id = picture.id;
    // The page may still have to scroll to its own place.
    const frame = requestAnimationFrame(() => {
      void land(id, art, coming).finally(() => {
        settled = true;
        arrive();
      });
    });
    return () => {
      cancelAnimationFrame(frame);
      arrive();
    };
  });

  /** Called before the picture goes, so it can shrink back to its place. */
  export function leave() {
    return lift(picture.id, art);
  }

  $: void open(picture);
  async function open(item: Picture) {
    if (shown?.id === item.id) return;
    error = "";
    // The copy the chat or the wall already shows is there at once. Reading
    // and checking the original waits until nothing moves any more.
    const quick = keptThumbnail(item);
    if (quick) {
      src = quick;
      shown = item;
    }
    try {
      await arrived;
      if (picture.id !== item.id) return;
      const value = await original(item);
      if (picture.id !== item.id) return;
      src = value;
      shown = item;
    } catch (e) {
      if (picture.id === item.id) error = message(e);
    }
  }
</script>

<div
  class="art"
  class:settled
  bind:this={art}
  style:--shape={shape(shown ?? picture)}
  style:--widest={`${(shown ?? picture).width || 1024}px`}
>
  <PictureLight {src} wide={glow === "page"} />
  {#if src && shown}
    <!-- The keyboard has Escape or the button above the picture for this. -->
    <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_noninteractive_element_interactions -->
    <img {src} alt={shown.prompt} decoding="sync" on:click={onBack} />
  {:else if !error}<p class="unseen" role="status">Opening picture…</p>{/if}
  <slot />
</div>

<style>
  .art {
    position: relative;
    flex: none;
    /* The page around it says how much room there is. */
    width: min(
      var(--room-width),
      var(--room-height) * var(--shape),
      var(--widest)
    );
    aspect-ratio: var(--shape);
  }
  .art:not(.settled) {
    visibility: hidden;
  }
  /* What belongs to the picture comes after it has arrived. */
  .art > :global(:not(img)) {
    transition: opacity var(--ke-motion-slow) var(--ke-motion-ease);
  }
  .art:not(.settled) > :global(:not(img)) {
    opacity: 0;
  }
  img {
    position: relative;
    z-index: 1;
    display: block;
    width: 100%;
    height: 100%;
    border-radius: 10px;
    cursor: zoom-out;
  }
  .unseen {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    margin: 0;
    border-radius: 10px;
    background: var(--ke-soft-fill);
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
</style>
