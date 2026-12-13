<script lang="ts">
  import { getContext, type Snippet } from "svelte";
  import {
    CHAT_FILE,
    localFilePath,
    type OpenChatFile,
    imagePath,
    localDesignUrl,
    OPEN_DESIGN,
    type OpenDesign,
  } from "./file-links";
  import { webUrl, openWebLink } from "$lib/api/web-links";
  let {
    href,
    attributes,
    children,
  }: {
    href?: string;
    attributes?: Record<string, string>;
    children?: Snippet;
  } = $props();
  const destination = $derived(webUrl(href ?? attributes?.href));
  const openFile = getContext<OpenChatFile | undefined>(CHAT_FILE);
  const openDesign = getContext<OpenDesign | undefined>(OPEN_DESIGN);
  const file = $derived(openFile && localFilePath(href ?? attributes?.href));
  let error = $state("");
  let opening = $state(false);
  async function visitFile(event: MouseEvent) {
    if (!file || !openFile || opening) return;
    opening = true;
    error = "";
    try {
      // Only rendered links in this answer, in reading order. Never scan
      // raw Markdown, code examples or the rest of the conversation.
      const answer = (event.currentTarget as HTMLElement).closest(
        ".rich-visuals",
      );
      if (answer && imagePath(file)) {
        const links = answer.querySelectorAll<HTMLButtonElement>(
          "button[data-image-path]",
        );
        await openFile(file, [
          ...new Set(Array.from(links, (link) => link.dataset.imagePath!)),
        ]);
      } else await openFile(file);
    } catch (cause) {
      error =
        cause instanceof Error ? cause.message : "Could not open this file.";
    } finally {
      opening = false;
    }
  }
  function follow(event: MouseEvent) {
    if (event.type === "auxclick" ? event.button !== 1 : event.button !== 0)
      return;
    event.preventDefault();
    event.stopPropagation();
    if (
      destination &&
      openFile &&
      event.button === 0 &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.shiftKey &&
      !event.altKey &&
      localDesignUrl(destination) &&
      (event.currentTarget as HTMLElement).closest(".rich-visuals") &&
      openDesign?.(new URL(destination).href)
    )
      return;
    if (destination)
      void openWebLink(destination)
        .then(() => (error = ""))
        .catch(() => (error = "Could not open this source."));
  }
</script>

{#if destination}
  <a
    href={destination}
    title={destination}
    target="_blank"
    rel="noopener noreferrer"
    onclick={follow}
    onauxclick={follow}>{@render children?.()}</a
  >
{:else if file && openFile}
  <button
    type="button"
    class="file-link"
    data-image-path={imagePath(file) ? file : undefined}
    title={file}
    aria-busy={opening}
    onclick={visitFile}>{@render children?.()}</button
  >
{:else}{@render children?.()}{/if}
{#if error}<span role="status">{error}</span>{/if}

<style>
  .file-link {
    display: inline;
    font: inherit;
    color: var(--ke-text-primary);
    text-decoration: underline;
    text-decoration-color: color-mix(in srgb, currentColor 50%, transparent);
    text-underline-offset: 0.14em;
    overflow-wrap: anywhere;
    cursor: pointer;
    padding: 0;
    border: 0;
    background: transparent;
  }
  .file-link:hover,
  .file-link:focus-visible {
    text-decoration-color: currentColor;
  }
  .file-link[aria-busy="true"] {
    cursor: progress;
  }
</style>
