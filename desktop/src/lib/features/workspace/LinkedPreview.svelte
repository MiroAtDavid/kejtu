<script lang="ts">
  import { onDestroy } from "svelte";
  import { NativeFailure } from "$lib/api/client";
  import {
    linkedPreviewFormat,
    previewFile,
    type FilePreview,
  } from "$lib/features/chat/file-links";
  import ChatFileViewer from "$lib/features/chat/ChatFileViewer.svelte";
  import HtmlPreview from "./HtmlPreview.svelte";
  import ShowKejtu from "./ShowKejtu.svelte";
  import PageMode from "./PageMode.svelte";
  import { nativePages } from "./native-page";
  import LinkedMarkdown from "./LinkedMarkdown.svelte";
  import LinkedText from "./LinkedText.svelte";
  import type { PreviewLink } from "./html-preview";
  import "./document-chrome.css";

  export let link: PreviewLink;
  export let busy = false;
  export let onReload: (link: PreviewLink) => void;
  $: format = linkedPreviewFormat(link.path);
  let browser: HtmlPreview;
  let text: LinkedText;
  let live = nativePages();
  let pointing = false;
  let ready = false,
    reading = false,
    disposed = false;
  let source: FilePreview | null = null;
  let error = "";
  onDestroy(() => (disposed = true));

  async function read(showSource: boolean, changedOnly = false) {
    if (reading) return;
    reading = true;
    error = "";
    try {
      const page = await previewFile(
        link.conversation,
        link.path,
        showSource ? { version_id: link.version } : {},
      );
      if (disposed) return;
      if (
        page.path !== link.path ||
        page.kind !== "text" ||
        (showSource && page.version !== link.version)
      )
        throw new Error("This file changed. Reopen its link.");
      if (showSource) source = page;
      else if (!changedOnly || page.version !== link.version)
        onReload({ ...link, version: page.version });
    } catch (cause) {
      if (!disposed)
        error = cause instanceof Error ? cause.message : String(cause);
    } finally {
      reading = false;
    }
  }
</script>

<section
  class="source-pane"
  aria-label={format === "markdown"
    ? "Linked Markdown file"
    : format === "html"
      ? "Linked HTML file"
      : "Linked text file"}
>
  <div class="document-toolbar" class:page-toolbar={format === "html"}>
    <button
      type="button"
      data-preview-mode
      disabled={reading}
      on:click={() => read(false)}>Reload</button
    >
    {#if format === "text"}
      <button
        type="button"
        disabled={!ready}
        title="Find in text (Ctrl/⌘+F)"
        on:click={() => text.find()}>Find</button
      >
      <button type="button" disabled={reading} on:click={() => read(true)}
        >Pop out</button
      >
    {:else}
      <button type="button" disabled={reading} on:click={() => read(true)}
        >Source</button
      >
    {/if}
    {#if format === "html"}
      <PageMode
        {live}
        loading={reading}
        {ready}
        change={() => (live = !live)}
        find={() => browser.find()}
      />
      <ShowKejtu
        quote={live ? () => browser.share(true) : undefined}
        {pointing}
        disabled={!ready || reading || busy}
        share={() => browser.share()}
      />
    {/if}
  </div>
  {#if error}<p role="alert">{error}</p>{/if}
  <div class="viewport">
    {#if format === "markdown"}
      <LinkedMarkdown {link} />
    {:else if format === "text"}
      <LinkedText {link} bind:this={text} bind:ready />
    {:else if format === "html"}
      {#key live}
        <HtmlPreview
          {live}
          bind:this={browser}
          {link}
          onPointing={(on) => (pointing = on)}
          onFailure={(cause) => {
            // A saved edit invalidates the pinned preview on its next access
            // check. Reopen only a confirmed new version of that same file.
            if (
              !source &&
              cause instanceof NativeFailure &&
              cause.code === "material_changed"
            )
              void read(false, true);
          }}
          onReady={(value) => (ready = value)}
        />
      {/key}
    {/if}
  </div>
</section>
{#if source}
  <ChatFileViewer
    initial={source}
    conversation={link.conversation}
    onDismiss={() => (source = null)}
  />
{/if}

<style>
  .source-pane {
    display: flex;
    flex-direction: column;
    height: 100%;
  }
  .viewport {
    min-height: 0;
    flex: 1;
  }
  p {
    margin: 0 0 8px;
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
  }
</style>
