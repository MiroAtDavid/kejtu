<script lang="ts">
  import { onMount } from "svelte";
  import type { Picture } from "$lib/api/wire.generated";
  import { description, keptThumbnail, thumbnail } from "./pictures";
  export let picture: Picture;
  export let contain = false;
  export let onShown: (src: string) => void = () => {};
  let src = keptThumbnail(picture) ?? "",
    failed = false,
    frame: HTMLDivElement;
  onMount(() => {
    if (picture.status !== "ready") return;
    if (src) return onShown(src);
    let alive = true;
    const load = () =>
      void thumbnail(picture, () => alive)
        .then((v) => {
          if (!alive) return;
          src = v;
          onShown(v);
        })
        .catch(() => {
          if (alive) failed = true;
        });
    const observer =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(
            (entries) => {
              if (entries.some((entry) => entry.isIntersecting)) {
                observer?.disconnect();
                load();
              }
            },
            { rootMargin: "200px" },
          )
        : null;
    if (observer) observer.observe(frame);
    else load();
    return () => {
      alive = false;
      observer?.disconnect();
    };
  });
</script>

<div class="preview" class:contain bind:this={frame}>
  {#if src}<img alt={picture.prompt} {src} decoding="sync" />
  {:else if failed}<span>Preview unavailable</span>
  {:else if picture.status !== "ready"}<span>{description(picture)}</span>{/if}
</div>

<style>
  .preview {
    display: grid;
    place-items: center;
    overflow: hidden;
    width: 100%;
    height: 100%;
    background: var(--ke-soft-fill);
    border-radius: inherit;
    color: var(--ke-text-secondary);
    position: relative;
  }
  img {
    position: absolute;
    width: 100%;
    height: 100%;
    object-fit: cover;
    inset: 0;
  }
  .contain img {
    object-fit: contain;
  }
  span {
    display: grid;
    justify-items: center;
    gap: 8px;
    font-size: var(--ke-text-xs);
    padding: 10px;
    text-align: center;
  }
</style>
