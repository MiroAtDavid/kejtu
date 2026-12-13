<script lang="ts">
  import ImageGallery from "./ImageGallery.svelte";
  import ImageViewer from "./ImageViewer.svelte";
  import type { GalleryLink } from "./images";

  export let gallery: GalleryLink;
  export let toolbar: HTMLElement | null;
  export let onClose: () => void;

  // The pane is keyed by the click. A draft can change while it stays open.
  const { images, load } = gallery;
  let index = gallery.index;
  let last = $images;
  $: if (!$images.length) onClose();
  $: if ($images !== last) {
    const src = last[index]?.src;
    if (!src || $images[index]?.src !== src) {
      const match = src ? $images.findIndex((image) => image.src === src) : -1;
      index = match >= 0 ? match : Math.min(index, $images.length - 1);
    }
    last = $images;
  }
</script>

{#if $images.length}
  <section aria-label="Image viewer">
    {#snippet thumbnails(select: (i: number) => void)}
      <ImageGallery
        compact
        images={$images}
        current={index}
        onSelect={select}
      />
    {/snippet}
    <ImageViewer
      docked
      {toolbar}
      {thumbnails}
      images={$images}
      bind:index
      {load}
      {onClose}
    />
  </section>
{/if}

<style>
  section {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
</style>
