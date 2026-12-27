<script lang="ts">
  import type { Picture } from "$lib/api/wire.generated";
  import Icon from "$lib/design/Icon.svelte";
  import LargePicture from "./LargePicture.svelte";
  import Versions from "./Versions.svelte";
  import { message, relatives, saveOriginal } from "./pictures";
  import type { PictureChat } from "./chat-pictures";
  export let picture: Picture;
  export let chat: PictureChat;
  export let visible = true;
  const { viewer, seen } = chat;
  let error = "",
    unsaved = "";
  let saving = false;
  let large: LargePicture;

  const read = new Map<string, Picture>();
  let family: Picture[] = [];
  $: void relate(picture, $seen);
  async function relate(item: Picture, known: ReadonlyMap<string, Picture>) {
    const found = await relatives(item, known, read);
    if (picture.id === item.id) family = found;
  }
  function close() {
    large?.leave();
    viewer.set(null);
  }
  async function save() {
    saving = true;
    unsaved = "";
    try {
      await saveOriginal(picture);
    } catch (e) {
      unsaved = message(e);
    } finally {
      saving = false;
    }
  }
</script>

<svelte:window
  on:keydown={(e) => {
    if (
      visible &&
      e.key === "Escape" &&
      !e.defaultPrevented &&
      !document.querySelector("dialog[open]")
    ) {
      e.preventDefault();
      close();
    }
  }}
/>
<section aria-label="Enlarged picture" class="picture-view">
  <div class="room">
    <div class="stage" class:alone={family.length < 2 && !picture.parent_id}>
      <LargePicture {picture} bind:error bind:this={large} onBack={close}>
        <div class="tools" role="group" aria-label="Picture">
          <button
            disabled={saving}
            title="Save picture"
            aria-label="Save picture"
            on:click={save}><Icon name="download" size={16} /></button
          >
          <button
            title="Open Gallery beside chat"
            aria-label="Gallery"
            on:click={() => chat.open()}
            ><Icon name="gallery" size={16} /></button
          >
          <button
            title="Close picture · Escape"
            aria-label="Close picture"
            on:click={close}><Icon name="close" size={16} /></button
          >
        </div>
      </LargePicture>
      {#if family.length > 1}
        <Versions
          {family}
          current={picture.id}
          onPick={(item) => viewer.set(item)}
        />
      {/if}
    </div>
  </div>
  {#if error || unsaved}<p role="alert">{error || unsaved}</p>{/if}
</section>

<style>
  .picture-view {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: var(--ke-space-2);
    min-height: 0;
    container-type: inline-size;
  }
  /* The picture takes the height the chat has and never makes it scroll. */
  .room {
    position: relative;
    flex: 1 1 0;
    min-height: 260px;
    container-type: size;
  }
  .stage {
    --beside: 62px;
    --room-width: calc(100cqw - var(--beside));
    --room-height: 100cqh;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 16px;
    height: 100cqh;
  }
  .stage.alone {
    --beside: 0px;
  }
  /* On the picture itself: the same quiet dark in every palette, because
     what lies behind it is the picture and not the page. */
  .tools {
    position: absolute;
    right: 12px;
    bottom: 12px;
    z-index: 2;
    display: flex;
    gap: 2px;
    padding: 3px;
    border-radius: var(--ke-radius-lg);
    background: rgb(18 18 20 / 0.58);
  }
  .tools button {
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-md);
    background: none;
    cursor: pointer;
    color: rgb(255 255 255 / 0.86);
  }
  .tools button:hover:not(:disabled) {
    background: rgb(255 255 255 / 0.14);
    color: #fff;
  }
  .tools button:focus-visible {
    outline: 2px solid #fff;
    outline-offset: -2px;
  }
  .tools button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  p[role="alert"] {
    margin: 0;
    padding-inline: var(--ke-space-4);
    color: var(--ke-danger);
    font-size: var(--ke-text-xs);
  }
</style>
