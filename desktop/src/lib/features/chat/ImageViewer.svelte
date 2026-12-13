<script lang="ts">
  import { onMount, onDestroy, tick, type Snippet } from "svelte";
  import { materialPortal } from "../workspace/material-portal";
  import Icon from "$lib/design/Icon.svelte";
  import type { GalleryImage } from "./images";
  export let images: GalleryImage[];
  export let index = 0;
  export let load: (image: GalleryImage) => Promise<string>;
  export let onClose: () => void;
  export let docked = false;
  export let toolbar: HTMLElement | null = null;
  export let thumbnails: Snippet<[(index: number) => void]> | undefined =
    undefined;
  let expanded = false;
  let toggle: HTMLButtonElement;
  let strip: HTMLDivElement;
  $: if (images.length < 2) expanded = false;
  let dialog: HTMLDialogElement;
  let enlarged = false;
  let stage: HTMLDivElement;
  let src = "",
    error = "",
    loading = false;
  let width = 0,
    height = 0,
    scale = 1,
    fit = 1;
  let fitted = true,
    sequence = 0,
    destroyed = false;
  let dragging: { x: number; y: number; left: number; top: number } | null =
    null;
  let observer: ResizeObserver | undefined;
  function fitImage() {
    if (!stage || !width || !height) return;
    fit = Math.min(
      1,
      Math.max(1, stage.clientWidth - 32) / width,
      Math.max(1, stage.clientHeight - 32) / height,
    );
    if (fitted) scale = fit;
  }
  async function show(image: GalleryImage) {
    const token = ++sequence;
    src = "";
    error = "";
    loading = true;
    fitted = true;
    width = height = 0;
    try {
      const value = await load(image);
      if (!destroyed && token === sequence) src = value;
    } catch (caught) {
      if (!destroyed && token === sequence)
        error =
          caught instanceof Error
            ? caught.message
            : "The image could not be loaded.";
    } finally {
      if (!destroyed && token === sequence) loading = false;
    }
  }
  let shownId = "",
    shownSrc: string | undefined;
  $: if (
    images[index] &&
    (images[index].id !== shownId || images[index].src !== shownSrc)
  ) {
    shownId = images[index].id;
    shownSrc = images[index].src;
    stage?.scrollTo?.(0, 0);
    void show(images[index]);
  }
  function zoom(value: number) {
    fitted = false;
    scale = Math.min(8, Math.max(Math.min(fit, 0.1), value));
  }
  function select(next: number) {
    if (next < 0 || next >= images.length) return;
    expanded = false;
    index = next;
    if (docked) stage.focus({ preventScroll: true });
    stage?.scrollTo?.(0, 0);
  }
  function navigate(delta: number) {
    select(index + delta);
  }
  async function toggleStrip() {
    expanded = !expanded;
    await tick();
    strip
      ?.querySelector<HTMLButtonElement>('[aria-current="true"]')
      ?.focus({ preventScroll: true });
  }
  function dismiss(event: Event) {
    const target = event.target as Node;
    if (expanded && !strip?.contains(target) && !toggle?.contains(target))
      expanded = false;
  }
  function keyboard(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.stopPropagation();
      if (expanded) {
        event.preventDefault();
        expanded = false;
        toggle.focus({ preventScroll: true });
      } else if (enlarged) {
        event.preventDefault();
        void enlarge(false);
      } else if (docked) onClose();
      return;
    }
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      event.stopPropagation();
      navigate(-1);
    }
    if (event.key === "ArrowRight") {
      event.preventDefault();
      event.stopPropagation();
      navigate(1);
    }
  }
  async function enlarge(open: boolean) {
    expanded = false;
    enlarged = open;
    if (!open) dialog.close();
    await tick();
    if (destroyed || open !== enlarged) return;
    if (open) dialog.showModal();
    fitImage();
    stage.focus({ preventScroll: true });
  }
  function startPan(event: PointerEvent) {
    if (event.button !== 0 || scale <= fit || !stage) return;
    event.preventDefault();
    stage.setPointerCapture(event.pointerId);
    dragging = {
      x: event.clientX,
      y: event.clientY,
      left: stage.scrollLeft,
      top: stage.scrollTop,
    };
  }
  function pan(event: PointerEvent) {
    if (!dragging) return;
    stage.scrollLeft = dragging.left - event.clientX + dragging.x;
    stage.scrollTop = dragging.top - event.clientY + dragging.y;
  }
  function wheel(event: WheelEvent) {
    if (event.ctrlKey || event.metaKey) {
      event.preventDefault();
      zoom(scale * (event.deltaY < 0 ? 1.15 : 1 / 1.15));
    }
  }
  onMount(async () => {
    await tick();
    if (destroyed) return;
    if (docked) stage.focus({ preventScroll: true });
    else dialog.showModal();
    observer =
      typeof ResizeObserver === "undefined"
        ? undefined
        : new ResizeObserver(fitImage);
    observer?.observe(stage);
  });
  onDestroy(() => {
    destroyed = true;
    sequence++;
    observer?.disconnect();
    if (dialog?.open) dialog.close();
  });
</script>

<svelte:document on:pointerdown={dismiss} on:focusin={dismiss} />

{#if docked}{@render viewer()}{/if}
<dialog
  bind:this={dialog}
  aria-label="Image viewer"
  on:cancel|preventDefault={() => (docked ? enlarge(false) : onClose())}
  on:keydown={docked ? undefined : keyboard}
>
  {#if !docked}{@render viewer()}{/if}
</dialog>

{#snippet viewer()}
  <!-- The focusable viewport and its buttons share keyboard shortcuts. -->
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <div
    class="viewer"
    class:docked={docked && !enlarged}
    use:materialPortal={enlarged ? dialog : null}
    role="group"
    aria-label="Image controls"
    on:keydown={docked ? keyboard : undefined}
  >
    <!-- The dock places this toolbar next to the document tabs. -->
    <header
      role="toolbar"
      tabindex="-1"
      aria-label="Image tools"
      class:in-bar={docked && !enlarged}
      use:materialPortal={enlarged ? null : toolbar}
      on:keydown={docked ? keyboard : undefined}
    >
      {#if !docked}
        <div class="navigation">
          <button
            type="button"
            aria-label="Previous image"
            disabled={index === 0}
            on:click={() => navigate(-1)}>←</button
          >
          <span aria-live="polite">Image {index + 1} of {images.length}</span>
          <button
            type="button"
            aria-label="Next image"
            disabled={index === images.length - 1}
            on:click={() => navigate(1)}>→</button
          >
        </div>
      {:else if images.length > 1 && thumbnails}
        <button
          type="button"
          class="navigation"
          bind:this={toggle}
          aria-expanded={expanded}
          aria-label="Thumbnails"
          title={expanded ? "Hide thumbnails" : "Show thumbnails"}
          on:click={toggleStrip}
        >
          <svg
            width="12"
            height="12"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            stroke-width="1.5"
            aria-hidden="true"
          >
            <path d="M1 1h5v5H1zM10 1h5v5h-5zM1 10h5v5H1zM10 10h5v5h-5z" />
          </svg>
          <span aria-live="polite">{index + 1} / {images.length}</span>
        </button>
      {/if}
      <div class="zoom">
        <button
          type="button"
          disabled={!width}
          on:click={() => {
            fitted = true;
            fitImage();
          }}>Fit</button
        >
        <button
          type="button"
          aria-label="Actual image size"
          title="Actual image size (100%)"
          disabled={!width}
          on:click={() => zoom(1)}
          ><span class="actual">100%</span><span class="current"
            >{Math.round(scale * 100)}%</span
          ></button
        >
        <button
          type="button"
          aria-label="Zoom out"
          disabled={!width}
          on:click={() => zoom(scale / 1.25)}>−</button
        >
        <output aria-label="Image zoom">{Math.round(scale * 100)}%</output>
        <button
          type="button"
          aria-label="Zoom in"
          disabled={!width}
          on:click={() => zoom(scale * 1.25)}>+</button
        >
      </div>
      {#if enlarged}
        <button
          type="button"
          class="close"
          aria-label="Return to image pane"
          on:click={() => enlarge(false)}>×</button
        >
      {:else if !docked}<button
          type="button"
          class="close"
          aria-label="Close image viewer"
          on:click={onClose}>×</button
        >{/if}
    </header>
    <div class="viewport">
      {#if docked && !enlarged}
        <button
          class="enlarge"
          type="button"
          title="Enlarge image"
          aria-label="Enlarge image"
          on:click={() => enlarge(true)}
        >
          <Icon name="expand" size={16} />
        </button>
      {/if}
      {#if expanded && thumbnails}
        <div class="thumbnails" bind:this={strip}>
          {@render thumbnails(select)}
        </div>
      {/if}
      {#if docked && images.length > 1}
        <button
          class="arrow previous"
          type="button"
          aria-label="Previous image"
          disabled={index === 0}
          on:click={() => navigate(-1)}>‹</button
        >
        <button
          class="arrow next"
          type="button"
          aria-label="Next image"
          disabled={index === images.length - 1}
          on:click={() => navigate(1)}>›</button
        >
      {/if}
      <!-- A scrollable viewport needs keyboard focus for native scrolling. -->
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <div
        bind:this={stage}
        role="region"
        aria-label="Image viewport"
        tabindex="0"
        class="stage"
        class:pannable={scale > fit}
        class:dragging={!!dragging}
        on:pointerdown={startPan}
        on:pointermove={pan}
        on:pointerup={() => (dragging = null)}
        on:pointercancel={() => (dragging = null)}
        on:lostpointercapture={() => (dragging = null)}
        on:wheel|nonpassive={wheel}
      >
        {#if loading}<p role="status">Loading image…</p>{:else if error}<div
            class="failure"
          >
            <p role="alert">{error}</p>
            <button type="button" on:click={() => show(images[index])}
              >Retry image</button
            >
          </div>
        {:else if src}<div
            class="canvas"
            style:min-width={`${width * scale + 32}px`}
            style:min-height={`${height * scale + 32}px`}
          >
            <img
              {src}
              alt={`Image ${index + 1} of ${images.length}`}
              draggable="false"
              style:visibility={width ? "visible" : "hidden"}
              style:width={width ? `${width * scale}px` : "auto"}
              style:height={height ? `${height * scale}px` : "auto"}
              on:load={(event) => {
                width = (event.currentTarget as HTMLImageElement).naturalWidth;
                height = (event.currentTarget as HTMLImageElement)
                  .naturalHeight;
                fitImage();
              }}
              on:error={() => (error = "The image could not be displayed.")}
            />
          </div>{/if}
      </div>
    </div>
    <footer>
      {#if width}{width} × {height}{" · "}{/if}Scroll or drag to pan when zoomed
      · Esc to close
    </footer>
  </div>
{/snippet}

<style>
  dialog {
    position: fixed;
    inset: 0;
    width: min(96vw, 1600px);
    height: 92vh;
    max-width: 96vw;
    max-height: 92vh;
    margin: auto;
    padding: 0;
    color: var(--ke-text-primary);
    background: var(--ke-surface);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-overlay-radius);
    animation: ke-dialog-in var(--ke-motion-slow) var(--ke-motion-ease);
  }
  dialog::backdrop {
    background: rgb(0 0 0 / 75%);
    /* Older engines do not let ::backdrop inherit custom properties. */
    animation: ke-fade-in var(--ke-motion-slow, 260ms)
      var(--ke-motion-ease, ease-out);
  }
  .viewer {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .docked {
    flex: 1;
    height: auto;
  }
  .viewport {
    position: relative;
    display: flex;
    flex: 1;
    min-height: 0;
  }
  .arrow {
    position: absolute;
    z-index: 1;
    top: 50%;
    transform: translateY(-50%);
    width: 32px;
    height: 44px;
    padding: 0;
    border-radius: 20px;
    font: 26px/1 var(--ke-font-ui);
    box-shadow: 0 1px 5px #0002;
  }
  .enlarge {
    position: absolute;
    z-index: 1;
    top: 8px;
    right: 8px;
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    padding: 0;
  }
  @media (hover: hover) {
    .viewport:not(:hover) .enlarge:not(:focus-visible) {
      opacity: 0;
    }
  }
  .previous {
    left: 8px;
  }
  .thumbnails {
    position: absolute;
    top: 10px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 2;
    width: max-content;
    max-width: calc(100% - 24px);
    background: var(--ke-surface);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    box-shadow: 0 3px 14px #0002;
  }
  .next {
    right: 8px;
  }
  .arrow:disabled {
    opacity: 0.35;
  }
  header {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
    padding: 0.6rem;
    border-bottom: 1px solid var(--ke-border);
  }
  .navigation,
  .zoom {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    font-size: var(--ke-text-xs);
  }
  .zoom {
    margin-left: auto;
  }
  button {
    color: inherit;
    background: var(--ke-surface-raised);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    padding: 0.25rem 0.5rem;
    cursor: pointer;
  }
  button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .close {
    font-size: 1.2rem;
  }
  output {
    min-width: 3rem;
    text-align: center;
  }
  .current {
    display: none;
  }
  header.in-bar {
    padding: 0;
    border: none;
    gap: 6px;
    flex-wrap: nowrap;
    color: var(--ke-text-secondary);
    white-space: nowrap;
  }
  .in-bar button {
    padding: 0 6px;
    height: 26px;
    min-width: 24px;
    border: 0;
    background: transparent;
    font: var(--ke-text-2xs) var(--ke-font-ui);
  }
  .in-bar button:hover:not(:disabled),
  .in-bar button[aria-expanded="true"] {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .in-bar .zoom {
    gap: 2px;
    width: auto;
  }
  .in-bar output {
    min-width: 36px;
    font-size: var(--ke-text-2xs);
  }
  @container gallery-bar (max-width: 350px) {
    .in-bar .actual,
    .in-bar output {
      display: none;
    }
    .in-bar .current {
      display: inline;
    }
    header.in-bar {
      gap: 2px;
    }
    .in-bar button {
      padding: 0 4px;
    }
  }
  .stage {
    flex: 1;
    min-height: 0;
    overflow: auto;
    overscroll-behavior: contain;
    background: var(--ke-surface-raised);
  }
  .stage.pannable {
    cursor: grab;
    touch-action: none;
  }
  .stage.dragging {
    cursor: grabbing;
  }
  .canvas {
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    padding: 16px;
    box-sizing: border-box;
  }
  img {
    display: block;
    max-width: none;
    user-select: none;
  }
  .stage > p,
  .failure {
    padding: 1rem;
    font-size: var(--ke-text-sm);
  }
  footer {
    padding: 0.4rem 0.7rem;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
  }
  @media (max-width: 650px) {
    .zoom {
      order: 3;
      width: 100%;
      justify-content: center;
    }
    .close {
      margin-left: auto;
    }
  }
</style>
