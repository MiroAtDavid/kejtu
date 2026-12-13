<script lang="ts">
  import { onMount } from "svelte";
  import Icon from "$lib/design/Icon.svelte";
  import HtmlPreview from "./HtmlPreview.svelte";
  import ShowKejtu from "./ShowKejtu.svelte";
  import { browserAddress, type PreviewFrame } from "./html-preview";
  import "./document-chrome.css";

  export let busy = false;
  export let visible = true;
  export let visitLink: { url: string } | undefined = undefined;
  export let onVisit: () => void = () => {};
  export let onManual: () => void = () => {};
  let browser: HtmlPreview;
  let field: HTMLInputElement;
  let address = "",
    current = "",
    initial = "",
    warning = "";
  let back = false,
    forward = false,
    ready = false,
    failed = false,
    loading = false;
  let visit = 0;
  onMount(() => {
    if (!visitLink) field.focus({ preventScroll: true });
  });
  let accepted: typeof visitLink;
  // Each explicit click is a new visit, even for the same project URL.
  $: if (visible && visitLink && accepted !== visitLink && !loading) {
    accepted = visitLink;
    address = visitLink.url;
    onVisit();
    go("navigate");
  }

  function location(frame: PreviewFrame, navigation: boolean) {
    if (!frame.url) return;
    if (frame.url !== current || navigation) address = frame.url;
    current = frame.url;
    back = !!frame.back;
    forward = !!frame.forward;
    if (navigation) loading = false;
  }

  function go(action: "navigate" | "back" | "forward" | "reload") {
    if (loading) return;
    const url = browserAddress(address);
    if (action === "navigate" && !url) {
      warning = "Enter an HTTP or HTTPS address without spaces or credentials.";
      field.focus();
      return;
    }
    warning = "";
    loading = true;
    ready = false;
    if (!initial || failed) {
      failed = false;
      current = "";
      initial = url;
      visit++;
    } else {
      if (
        !browser.navigate(action === "navigate" ? { action, url } : { action })
      )
        loading = false;
    }
  }
</script>

<section class="source-pane" aria-label="Browser">
  <form
    class="document-toolbar page-toolbar"
    aria-label="Browser controls"
    on:submit|preventDefault={() => go("navigate")}
  >
    <button
      class="tool"
      type="button"
      aria-label="Back"
      title="Back"
      disabled={!back || loading || failed}
      on:click={() => go("back")}>←</button
    >
    <button
      class="tool"
      type="button"
      aria-label="Forward"
      title="Forward"
      disabled={!forward || loading || failed}
      on:click={() => go("forward")}>→</button
    >
    <button
      class="tool"
      type="button"
      aria-label="Reload"
      title="Reload"
      disabled={!current || loading || failed}
      on:click={() => go("reload")}>↻</button
    >
    <div class="address">
      <input
        data-preview-mode
        type="text"
        aria-label="Web address"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        placeholder="Enter a web address"
        bind:this={field}
        bind:value={address}
        readonly={loading}
        on:focus={() => field.select()}
        on:keydown={(e) => {
          if (e.key === "Escape") {
            e.stopPropagation();
            address = current;
            warning = "";
            field.select();
          }
        }}
        on:input={() => {
          warning = "";
          onManual();
        }}
      />
      <button
        class="tool"
        type="submit"
        disabled={loading || !address.trim()}
        aria-label="Go to address"
        title="Go to address">→</button
      >
    </div>
    <ShowKejtu
      disabled={busy || loading || !ready || !visible}
      share={() => browser.share()}
    />
  </form>
  {#if warning}<p role="alert">{warning}</p>{/if}
  <div class="viewport" aria-busy={loading}>
    {#if initial}
      {#key visit}
        <HtmlPreview
          bind:this={browser}
          browserUrl={initial}
          {visible}
          onReady={(value) => (ready = value)}
          onLocation={location}
          onFailure={() => {
            failed = true;
            loading = false;
          }}
        />
      {/key}
    {:else}
      <div class="intro">
        <Icon name="globe" size={28} />
        <h3>Browse beside chat</h3>
        <p>
          Enter a website or a local address like <code>localhost:5173</code>.
        </p>
      </div>
    {/if}
  </div>
</section>

<style>
  .source-pane {
    display: flex;
    flex-direction: column;
    min-width: 0;
    height: 100%;
    container-type: inline-size;
  }
  .source-pane .document-toolbar .tool {
    font: 17px/1 var(--ke-font-ui);
  }
  .address {
    display: flex;
    flex: 1;
    min-width: 90px;
    align-items: center;
    background: var(--ke-surface-raised);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
  }
  .address:focus-within {
    border-color: var(--ke-focus-ring);
  }
  .address input {
    flex: 1;
    min-width: 0;
    padding: 5px 8px;
    border: 0;
    background: transparent;
    color: var(--ke-text-primary);
    font: 12px var(--ke-font-ui);
    outline: none;
  }
  .viewport {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-rows: minmax(0, 1fr);
    grid-template-columns: minmax(0, 1fr);
    overflow: auto;
  }
  .intro {
    align-self: center;
    justify-self: center;
    max-width: 29ch;
    padding: 18px;
    text-align: center;
    color: var(--ke-text-secondary);
    font: 13px/1.55 var(--ke-font-ui);
  }
  h3 {
    font-size: 15px;
    color: var(--ke-text-primary);
    margin: 8px 0;
  }
  p {
    margin: 8px 0;
  }
  p[role="alert"] {
    padding: 0 10px;
    font-size: 12px;
  }
  @container (max-width:340px) {
    .address {
      order: -1;
      flex-basis: 100%;
    }
  }
</style>
