<script lang="ts">
  import { getContext, type Snippet } from "svelte";
  import Icon from "$lib/design/Icon.svelte";
  import {
    CHAT_BROWSER,
    type ChatBrowser,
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
    plain = false,
    attributes,
    children,
  }: {
    href?: string;
    plain?: boolean;
    attributes?: Record<string, string>;
    children?: Snippet;
  } = $props();
  const destination = $derived(webUrl(href ?? attributes?.href));
  const openFile = getContext<OpenChatFile | undefined>(CHAT_FILE);
  const openDesign = getContext<OpenDesign | undefined>(OPEN_DESIGN);
  const browser = getContext<ChatBrowser | undefined>(CHAT_BROWSER);
  const file = $derived(
    !plain && openFile && localFilePath(href ?? attributes?.href),
  );
  // Only offer the shortcut for standard web ports. Local development
  // links keep their separate explicit-click rule below. The browser
  // broker still checks Web access and resolves public destinations.
  const beside = $derived.by(() => {
    if (!destination || !(browser?.open || (openFile && openDesign)))
      return null;
    const url = new URL(destination);
    if (url.port || url.href.length > 2048) return null;
    return url.href;
  });
  const page = $derived.by(() => {
    if (!destination || !browser?.open) return null;
    if (localDesignUrl(destination)) return new URL(destination).href;
    if (!beside) return null;
    const host = new URL(beside).hostname.replace(/\.+$/, "");
    if (
      ["localhost", "127.0.0.1", "[::1]"].includes(host) ||
      /\.(localhost|local|internal|onion)$/.test(host)
    )
      return null;
    return beside;
  });
  let error = $state("");
  let opening = $state(false);
  function visit(url: string) {
    // An explicit Kejtu action must never fall back to another profile.
    error = (browser ? browser.open : openDesign)?.(url)
      ? ""
      : "Browser is unavailable in this chat.";
  }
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
      beside &&
      event.button === 0 &&
      event.shiftKey &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.altKey &&
      (browser?.open ||
        (event.currentTarget as HTMLElement).closest(".rich-visuals"))
    ) {
      visit(beside);
      return;
    }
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
  {#if plain}{@render children?.()}{:else}<a
      href={destination}
      title={beside && (!browser || page)
        ? `${destination}\nShift-click to open beside chat`
        : destination}
      target="_blank"
      rel="noopener noreferrer"
      onclick={follow}
      onauxclick={follow}>{@render children?.()}</a
    >{/if}{#if page}
    <button
      type="button"
      class="browse-link"
      title={`Open beside chat in Kejtu\n${page}`}
      aria-label={`Open ${page} beside chat in Kejtu`}
      onclick={(event) => {
        event.stopPropagation();
        if (page) visit(page);
      }}><Icon name="globe" size={14} /></button
    >
  {/if}
{:else if file && openFile}
  <button
    type="button"
    class="file-link"
    data-image-path={imagePath(file) ? file : undefined}
    title={file}
    aria-busy={opening}
    onclick={visitFile}>{@render children?.()}</button
  >
{:else}{@render children?.()}{/if}{#if error}<span role="status">{error}</span
  >{/if}

<style>
  .browse-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    vertical-align: middle;
    width: 1.55em;
    height: 1.4em;
    padding: 0;
    margin-inline-start: 0.1em;
    background: transparent;
    color: var(--ke-text-secondary);
    border: 0;
    border-radius: var(--ke-radius-sm);
    font: inherit;
    cursor: pointer;
  }
  .browse-link:hover,
  .browse-link:focus-visible {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .browse-link:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
  }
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
