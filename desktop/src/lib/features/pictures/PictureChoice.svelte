<script lang="ts">
  import type { PictureChat } from "./chat-pictures";
  import Icon from "$lib/design/Icon.svelte";
  import Preview from "./Preview.svelte";
  export let chat: PictureChat;
  export let disabled = false;
  const { choice } = chat;
</script>

{#if $choice}
  <div class="selected" role="group" aria-label="Picture for this message">
    {#if $choice.action === "create"}
      <span>Create image</span>
    {:else}
      {@const item = $choice.item}
      <button
        type="button"
        class="thumb"
        aria-label="Enlarge selected picture"
        on:click={() => chat.viewer.set(item)}
      >
        {#key item.id}<Preview picture={item} />{/key}
      </button>
      <span
        >{$choice.action === "edit"
          ? "Edit image · Shared with the chat model"
          : "Shared with the chat model on each message"}</span
      >
    {/if}
    <button
      type="button"
      class="clear"
      {disabled}
      aria-label="Clear picture selection"
      title="Clear picture selection"
      on:click={() => chat.choose(null, true)}
      ><Icon name="close" size={12} /></button
    >
  </div>
{/if}

<style>
  .selected {
    display: flex;
    align-items: center;
    gap: var(--ke-space-2);
    min-height: 28px;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  .selected span {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  button {
    display: grid;
    flex: none;
    place-items: center;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: none;
    color: inherit;
    cursor: pointer;
  }
  .thumb {
    width: 40px;
    height: 48px;
    overflow: hidden;
    border-radius: var(--ke-radius-md);
    cursor: zoom-in;
  }
  .clear {
    width: 22px;
    height: 22px;
  }
  .clear:hover:not(:disabled) {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  button:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: -2px;
  }
  .clear:disabled {
    opacity: 0.5;
    cursor: default;
  }
</style>
