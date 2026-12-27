<script lang="ts">
  import { tick } from "svelte";
  import { request } from "$lib/api/client";
  import Icon from "$lib/design/Icon.svelte";
  import type { PictureChat } from "./chat-pictures";
  import type { PictureSettings } from "$lib/api/wire.generated";
  import { ready, message } from "./pictures";
  export let chat: PictureChat;
  export let disabled = false;
  export let attach: (() => void) | undefined = undefined;
  const { choice, viewer } = chat;
  // The picture on screen comes first, then the one already in the message.
  $: item =
    $viewer ??
    ($choice && $choice.action !== "create" ? $choice.item : undefined);
  $: action =
    $choice && $choice.action !== "create" && $choice.item.id === item?.id
      ? $choice.action
      : "";
  let open = false,
    trigger: HTMLButtonElement,
    root: HTMLDivElement;
  let settings: PictureSettings | null = null,
    checking = false,
    error = "";
  let revision = 0;
  async function toggle() {
    open = !open;
    const pass = ++revision;
    if (!open) return;
    checking = true;
    error = "";
    settings = null;
    try {
      const data = await request("pictures.settings", {});
      if (revision === pass) settings = data;
    } catch (e) {
      if (revision === pass) error = message(e);
    } finally {
      if (revision === pass) checking = false;
    }
  }
  function close() {
    open = false;
    void tick().then(() => trigger?.focus({ preventScroll: true }));
  }
  function outside(event: Event) {
    if (open && !root.contains(event.target as Node)) open = false;
  }
</script>

<svelte:window
  on:pointerdown={outside}
  on:focusin={outside}
  on:keydown={(e) => {
    if (open && e.key === "Escape") {
      e.preventDefault();
      close();
    }
  }}
/>
<div class="picture-actions" bind:this={root}>
  <button
    type="button"
    class="plus"
    aria-label="Add to message"
    title="Add to message"
    aria-expanded={open}
    bind:this={trigger}
    on:click={toggle}
  >
    <Icon name="plus" size={16} />
  </button>
  {#if open}
    <div class="items" role="group" aria-label="Message actions">
      {#if attach}<button
          type="button"
          {disabled}
          on:click={() => {
            open = false;
            attach?.();
          }}>Attach images</button
        >{/if}
      {#if checking || ready(settings)}
        <button
          type="button"
          disabled={disabled || checking}
          on:click={() => {
            open = false;
            chat.choose({ action: "create" });
          }}>Create image</button
        >
        {#if item && action !== "edit"}
          <button
            type="button"
            disabled={disabled || checking}
            on:click={() => {
              open = false;
              if (item) chat.choose({ action: "edit", item }, true);
            }}>Edit this image</button
          >
        {/if}
      {:else}
        <button
          type="button"
          on:click={() => {
            open = false;
            chat.settings();
          }}>Set up image generation</button
        >
      {/if}
      {#if item && !action}
        <button
          type="button"
          {disabled}
          title="Share a preview with the chat model on each message until cleared"
          on:click={() => {
            open = false;
            if (item) chat.choose({ action: "discuss", item }, true);
          }}>Discuss this image</button
        >
      {/if}
      <button
        type="button"
        on:click={() => {
          open = false;
          chat.open();
        }}>Gallery</button
      >
      {#if error}<small role="alert">{error}</small>{/if}
    </div>
  {/if}
</div>

<style>
  .picture-actions {
    position: relative;
    flex: none;
  }
  button {
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: transparent;
    color: var(--ke-text-secondary);
    font: inherit;
    cursor: pointer;
  }
  /* The counterpart of Send at the other end of the field. */
  .plus {
    display: grid;
    place-items: center;
    width: 28px;
    height: 28px;
    padding: 0;
    color: var(--ke-text-tertiary);
  }
  button:hover:not(:disabled),
  .plus[aria-expanded="true"] {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  button:focus-visible {
    outline: 2px solid var(--ke-text-secondary);
    outline-offset: 2px;
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  /* The same small menu a message has. */
  .items {
    position: absolute;
    bottom: calc(100% + var(--ke-space-3));
    left: 0;
    z-index: 6;
    width: max-content;
    min-width: 9rem;
    max-width: 70vw;
    padding: 0.35rem;
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-md);
    background: var(--ke-surface-raised);
    box-shadow: var(--ke-overlay-shadow);
    font-size: var(--ke-text-sm);
    transform-origin: bottom left;
    animation: ke-menu-in var(--ke-motion-base) var(--ke-motion-ease);
  }
  .items button {
    display: block;
    width: 100%;
    padding: 0.5rem 0.6rem;
    text-align: left;
  }
  .items small {
    display: block;
    max-width: 14rem;
    padding: 0.5rem 0.6rem;
    color: var(--ke-danger);
  }
</style>
