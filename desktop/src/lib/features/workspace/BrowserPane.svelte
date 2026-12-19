<script lang="ts">
  import { getContext, onMount } from "svelte";
  import Icon from "$lib/design/Icon.svelte";
  import HtmlPreview from "./HtmlPreview.svelte";
  import BrowserTrouble from "./BrowserTrouble.svelte";
  import ShowKejtu from "./ShowKejtu.svelte";
  import {
    browserDestination,
    browserSite,
    PREVIEW_CHAT,
    type ShowPreview,
    type PreviewFrame,
  } from "./html-preview";
  import { browserScope, nativePages, Refused } from "./native-page";
  import "./document-chrome.css";

  import PageMode from "./PageMode.svelte";

  let live = nativePages();
  function switchRenderer() {
    live = !live;
    back = forward = failed = ready = false;
    const url = failedAddress || current || initial;
    if (!url) return;
    address = url;
    initial = current = "";
    go("navigate");
  }
  let failedAddress = "";
  // What the failed visit left: why, and whether trying again can help.
  let trouble = "",
    refused = false;
  function retry() {
    address = failedAddress || current;
    go("navigate");
  }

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
  const share = getContext<ShowPreview | undefined>(PREVIEW_CHAT);
  let addingLink = false;
  let pointing = false;
  $: canShare = visible && ready && !failed && !busy && !loading && !addingLink;
  $: canAddLink = canShare && !!current && address === current;
  // At rest the field names the site, the way a person would say where they
  // are. The whole address returns the moment the field is entered.
  $: site =
    current && address === current
      ? browserSite(current)
      : loading
        ? browserSite(browserDestination(address))
        : "";
  async function addLink() {
    if (!share || !canAddLink) return;
    // Share exactly the address shown for the loaded page, never pending input.
    const url = current;
    addingLink = true;
    warning = "";
    try {
      await share(async () => ({ url }));
    } catch (error) {
      warning =
        error instanceof Error ? error.message : "Could not add this link.";
    } finally {
      addingLink = false;
    }
  }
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
    if (navigation) {
      loading = false;
      failedAddress = "";
    }
  }

  function go(action: "navigate" | "back" | "forward" | "reload") {
    if (loading) return;
    const url = browserDestination(address);
    if (action === "navigate" && !url) {
      warning = "This address can't be opened here. Use an HTTP or HTTPS one.";
      field.focus();
      return;
    }
    warning = "";
    loading = true;
    ready = false;
    if (action === "navigate") failedAddress = url;
    if (
      !initial ||
      failed ||
      (live &&
        action === "navigate" &&
        browserScope(initial) !== browserScope(url))
    ) {
      back = forward = false;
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
    class="document-toolbar page-toolbar browser-bar"
    aria-label="Browser controls"
    on:submit|preventDefault={() => go("navigate")}
  >
    <button
      class="tool"
      type="button"
      aria-label="Back"
      title="Back"
      disabled={!back || loading || failed}
      on:click={() => go("back")}><Icon name="left" size={16} /></button
    >
    <button
      class="tool"
      type="button"
      aria-label="Forward"
      title="Forward"
      disabled={!forward || loading || failed}
      on:click={() => go("forward")}><Icon name="right" size={16} /></button
    >
    <button
      class="tool"
      type="button"
      aria-label="Reload"
      title="Reload"
      disabled={loading || (!current && !failedAddress)}
      on:click={() => (failed ? retry() : go("reload"))}
      ><Icon name="refresh" size={14} /></button
    >
    <div class="address" class:resting={!!site} class:loading>
      <input
        data-preview-mode
        type="text"
        aria-label="Web address"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        placeholder="Search or enter an address"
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
      {#if site}<span class="site" aria-hidden="true">{site}</span>{/if}
      {#if share}
        <button
          type="button"
          class="tool add-link"
          aria-label="Add link"
          title="Add the full page address to your draft without sending it"
          disabled={!canAddLink}
          on:click={addLink}><Icon name="link" size={14} /></button
        >
      {/if}
    </div>
    <PageMode
      {live}
      {loading}
      {ready}
      change={switchRenderer}
      find={() => browser.find()}
    />
    <ShowKejtu
      quote={live ? () => browser.share(true) : undefined}
      {pointing}
      disabled={!canShare}
      push={!share}
      share={() => browser.share()}
    />
  </form>
  {#if warning}<p role="alert">{warning}</p>{/if}
  <div class="viewport" aria-busy={loading}>
    {#if failed}
      <BrowserTrouble
        reason={trouble}
        url={failedAddress || current}
        retry={refused ? undefined : retry}
      />
    {:else if initial}
      {#key visit}
        <HtmlPreview
          bind:this={browser}
          browserUrl={initial}
          {live}
          {visible}
          onReady={(value) => (ready = value)}
          onPointing={(on) => (pointing = on)}
          onLocation={location}
          onFailure={(cause) => {
            trouble =
              cause instanceof Error && cause.message
                ? cause.message
                : "This page could not be displayed.";
            refused = cause instanceof Refused;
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
          Search, or enter a website or a local address like
          <code>localhost:5173</code>.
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
  /* One row at every width. Named actions fold to their glyphs instead of
     wrapping, so the page's top edge never moves while the dock is dragged. */
  .source-pane .browser-bar {
    flex-wrap: nowrap;
    gap: 2px;
    border-bottom: 0;
  }
  .address {
    position: relative;
    display: flex;
    flex: 1 1 0;
    min-width: 0;
    height: 28px;
    margin-inline: 4px;
    align-items: center;
    background: var(--ke-soft-fill);
    border: 1px solid transparent;
    border-radius: var(--ke-radius-pill);
  }
  .address:focus-within {
    background: var(--ke-surface-raised);
    border-color: var(--ke-border-strong);
  }
  /* Named from the pane: the workspace's general field rule would otherwise
     box this input and ring it a second time on focus. */
  .source-pane .address input {
    flex: 1;
    min-width: 0;
    height: 100%;
    width: auto;
    padding: 0 0 0 12px;
    border: 0;
    border-radius: 0;
    background: transparent;
    color: var(--ke-text-primary);
    font: 12px var(--ke-font-ui);
    outline: none;
    text-overflow: ellipsis;
  }
  .source-pane .address.resting:not(:focus-within) input {
    color: transparent;
  }
  /* The address stays selected when the pointer moves into the page; its
     highlight must not show through the site's name. */
  .source-pane .address.resting:not(:focus-within) input::selection {
    background: transparent;
  }
  .site {
    display: none;
    position: absolute;
    inset: 0 30px;
    overflow: hidden;
    color: var(--ke-text-primary);
    font: 12px/26px var(--ke-font-ui);
    text-align: center;
    text-overflow: ellipsis;
    white-space: nowrap;
    pointer-events: none;
  }
  .address.loading .site {
    color: var(--ke-text-secondary);
  }
  .address.resting:not(:focus-within) .site {
    display: block;
  }
  .source-pane .address .add-link {
    width: 26px;
    min-height: 26px;
    height: 26px;
    border-radius: 50%;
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
  @container (max-width: 520px) {
    .source-pane :global(.browser-bar button.labelled) {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 30px;
      padding: 0;
      font-size: 0;
    }
    .source-pane :global(.browser-bar button.labelled svg) {
      display: block;
    }
  }
  @container (max-width: 340px) {
    .source-pane :global(.browser-bar button[aria-label="Find on page"]) {
      display: none;
    }
  }
</style>
