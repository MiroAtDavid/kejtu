<script lang="ts">
  import { getContext, onMount } from "svelte";
  import { request } from "$lib/api/client";
  import type { Picture } from "$lib/api/wire.generated";
  import KejtuMark from "$lib/design/KejtuMark.svelte";
  import { lift } from "./picture-motion";
  import Preview from "./Preview.svelte";
  import {
    description,
    message,
    modelName,
    original,
    runningFor,
    shape,
    updated,
  } from "./pictures";
  export let id: string;
  import { PICTURE_CHAT, type PictureChat } from "./chat-pictures";
  const chat = getContext<PictureChat>(PICTURE_CHAT);
  function open(event: MouseEvent) {
    if (picture?.status !== "ready") return chat.open(id);
    lift(picture.id, event.currentTarget as Element);
    chat.viewer.set(picture);
  }
  // Resting on a picture reads its original, so a click finds it ready.
  let rest: ReturnType<typeof setTimeout>;
  function approach() {
    const item = picture;
    clearTimeout(rest);
    if (item) rest = setTimeout(() => original(item).catch(() => {}), 120);
  }
  let picture: Picture | null = null;
  let error = "",
    timer: ReturnType<typeof setTimeout>;
  let generation = 0;
  let elapsed = "",
    clock: ReturnType<typeof setInterval>;
  function set(value: Picture | null) {
    clearTimeout(timer);
    picture = value;
    if (value) {
      chat.finished(value);
      chat.show(value.id, value);
    }
    error = "";
    clearInterval(clock);
    if (value?.status === "running") {
      timer = setTimeout(read, 1600);
      elapsed = runningFor(id);
      clock = setInterval(() => (elapsed = runningFor(id)), 1000);
    }
  }
  async function read() {
    const token = ++generation;
    try {
      const item = await request("pictures.get", { identity: id });
      if (token === generation) set(item);
    } catch (e) {
      if (token === generation) error = message(e);
    }
  }
  onMount(() => {
    const unsubscribe = updated.subscribe((event) => {
      if (event?.id === id) {
        generation++;
        set(event.picture);
      }
    });
    void read();
    return () => {
      unsubscribe();
      generation++;
      clearTimeout(timer);
      clearTimeout(rest);
      clearInterval(clock);
    };
  });
</script>

{#if picture}
  {#if picture.status === "ready"}
    <button
      class="picture-card ready"
      data-picture={picture.id}
      type="button"
      aria-label="Enlarge picture"
      title={picture.prompt}
      style:--shape={shape(picture)}
      on:pointerenter={approach}
      on:pointerleave={() => clearTimeout(rest)}
      on:click={open}
    >
      {#key picture.id}<Preview {picture} />{/key}
    </button>
  {:else if picture.status === "running"}
    <button
      class="picture-card running"
      type="button"
      title="Open in Gallery"
      aria-label={modelName(picture.model) + " is drawing. Open in Gallery"}
      on:click={open}
    >
      <KejtuMark state="writing" size={52} />
      <span title={picture.model}
        >{modelName(picture.model)}<br />is drawing
        <span class="time">{elapsed}</span></span
      >
    </button>
  {:else}
    <button class="picture-card waiting" type="button" on:click={open}>
      <span class="said">{picture.error || picture.prompt}</span>
      <span class="foot">
        <strong
          >{picture.status === "draft"
            ? "Review and generate"
            : description(picture)}</strong
        >
        <span title={picture.model}>{modelName(picture.model)}</span>
      </span>
    </button>
  {/if}
{/if}
{#if error}<button type="button" class="retry" on:click={read}
    >{error} · Reload</button
  >{/if}

<style>
  button {
    display: block;
    margin: var(--ke-space-3) 0;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-lg);
    background: none;
    color: var(--ke-text-secondary);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  button:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 3px;
  }
  /* A picture keeps its own shape. No frame, no bars beside it. */
  .ready {
    width: min(100%, 440px, 300px * var(--shape));
    aspect-ratio: var(--shape);
    overflow: hidden;
    cursor: zoom-in;
  }
  .running {
    display: grid;
    place-content: center;
    justify-items: center;
    gap: var(--ke-space-5);
    width: min(100%, 240px);
    aspect-ratio: 1;
    background: var(--ke-soft-fill);
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
    line-height: 1.55;
    text-align: center;
  }
  .time {
    color: var(--ke-text-tertiary);
    font-variant-numeric: tabular-nums;
  }
  .waiting {
    width: min(100%, 440px);
    padding: 14px var(--ke-space-4);
    background: var(--ke-soft-fill);
  }
  .waiting:hover {
    background: var(--ke-surface-inset);
  }
  .said {
    display: -webkit-box;
    overflow: hidden;
    overflow-wrap: anywhere;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    color: var(--ke-text-primary);
    font-size: var(--ke-text-sm);
    line-height: 1.55;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 2px var(--ke-space-4);
    margin-top: var(--ke-space-2);
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  strong {
    color: var(--ke-text-secondary);
    font-weight: 500;
  }
  .waiting:hover strong {
    color: var(--ke-text-primary);
  }
  .retry {
    padding: 4px 0;
    font-size: var(--ke-text-xs);
  }
</style>
