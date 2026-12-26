<script lang="ts">
  import { onMount, setContext } from "svelte";
  import { CHAT_FILE } from "$lib/features/chat/file-links";
  import { readLinkedText } from "./linked-text";
  import RichText from "$lib/features/chat/RichText.svelte";
  import type { PreviewLink } from "./html-preview";

  export let link: PreviewLink;
  // Use the reply renderer without its local file actions. A document must not
  // load images, run inline HTML or acquire links to other host files.
  setContext(CHAT_FILE, undefined);
  let content: string | null = null;
  let error = "";
  onMount(() => {
    let active = true;
    async function read() {
      const section = await readLinkedText(
        link,
        { offset: 0, line: 1 },
        () => active,
        "markdown",
      );
      if (active && section) content = section.text;
    }
    void read().catch((cause) => {
      if (active)
        error = cause instanceof Error ? cause.message : String(cause);
    });
    return () => (active = false);
  });
</script>

<article>
  {#if error}<p role="alert">{error}</p>
  {:else if content === null}<p role="status">Opening Markdown…</p>
  {:else if !content.trim()}<p>This file is empty.</p>
  {:else}
    <svelte:boundary>
      <RichText source={content} />
      {#snippet failed()}
        <p role="alert">
          Could not format this file. Choose Source to read it.
        </p>
      {/snippet}
    </svelte:boundary>
  {/if}
</article>

<style>
  article {
    box-sizing: border-box;
    height: 100%;
    overflow: auto;
    overscroll-behavior: contain;
    padding: 8px 18px 24px;
    color: var(--ke-text-primary);
    font-size: var(--ke-text-base);
    line-height: 1.65;
    overflow-wrap: anywhere;
    user-select: text;
  }
  article :global(:is(h1, h2, h3, h4)) {
    margin: 1.25em 0 0.5em;
    line-height: 1.3;
    font-family: var(--ke-font-heading);
    font-weight: 500;
  }
  article :global(.rich-visuals > :first-child) {
    margin-top: 0;
  }
  article :global(:is(ul, ol)) {
    padding-left: 1.4em;
  }
  article :global(li + li) {
    margin-top: 0.45em;
  }
  article :global(code) {
    font-family: var(--ke-font-mono);
    font-size: 0.88em;
  }
  article :global(table) {
    display: block;
    overflow-x: auto;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  article :global(:is(th, td)) {
    padding: 6px 8px;
    border-bottom: 1px solid var(--ke-border);
    /* Whole words set the column widths; a table that is too wide scrolls. */
    overflow-wrap: normal;
  }
</style>
