<script lang="ts">
  import { onMount } from "svelte";
  import { loadCodeEditor, type CodeView } from "./code-file";
  import type { PreviewLink } from "./html-preview";
  import { readLinkedText, type TextPosition } from "./linked-text";
  import "./code-surface.css";

  export let link: PreviewLink;
  export let ready = false;
  let host: HTMLElement;
  let view: CodeView | undefined;
  let active = false;
  let error = "";
  let positions: TextPosition[] = [{ offset: 0, line: 1 }];
  let next: TextPosition | null = null;
  let empty = false;
  export function find() {
    view?.find();
  }

  async function show(stack: TextPosition[]) {
    const start = stack[stack.length - 1];
    ready = false;
    view?.destroy();
    view = undefined;
    try {
      const [section, create] = await Promise.all([
        readLinkedText(link, start, () => active, "text"),
        loadCodeEditor(),
      ]);
      if (!active || !section) return;
      positions = stack;
      next = section.next;
      empty = start.offset === 0 && !next && !section.text;
      if (empty) return;
      // The shared editor supplies line numbers, local syntax grammars and
      // Find. Linked previews have no save, draft or chat actions.
      const noop = () => {};
      view = create(
        host,
        section.text,
        link.path,
        false,
        noop,
        noop,
        noop,
        noop,
        { firstLine: start.line, label: "File contents" },
      );
      ready = true;
    } catch (cause) {
      if (active)
        error = cause instanceof Error ? cause.message : String(cause);
    }
  }

  onMount(() => {
    active = true;
    void show(positions);
    return () => {
      active = false;
      view?.destroy();
    };
  });
</script>

<div class="linked-text">
  {#if error}<p role="alert">{error}</p>
  {:else if empty}<p>This file is empty.</p>
  {:else if !ready}<p role="status">Opening file…</p>{/if}
  <div class="code-surface" bind:this={host}></div>
  {#if !error && (next || positions.length > 1)}
    <div class="document-toolbar pager">
      <button
        type="button"
        disabled={!ready || positions.length === 1}
        on:click={() => show(positions.slice(0, -1))}>Previous</button
      >
      <span class="state" role="status">Section {positions.length}</span>
      <button
        type="button"
        disabled={!ready || !next}
        on:click={() => next && show([...positions, next])}>Next</button
      >
    </div>
  {/if}
</div>

<style>
  .linked-text {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .code-surface {
    flex: 1;
    min-height: 0;
  }
  /* Keep the field and the close button separate even in a narrow dock. */
  .code-surface :global(.cm-panel.cm-search) {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 3px 4px;
    padding: 8px 6px;
    font: 12px var(--ke-font-ui);
  }
  .code-surface :global(.cm-panel.cm-search :is(input, button, label)) {
    margin: 0;
    font: inherit;
  }
  .code-surface :global(.cm-panel.cm-search .cm-textfield) {
    flex: 1 1 80px;
    width: 0;
    min-width: 64px;
    padding: 4px 6px;
  }
  .code-surface :global(.cm-panel.cm-search button) {
    height: 28px;
    min-height: 0;
    padding: 2px 6px;
    cursor: pointer;
  }
  .code-surface :global(.cm-panel.cm-search button[name="close"]) {
    position: static;
    order: 1;
    width: 24px;
    font-size: 16px;
  }
  .code-surface :global(.cm-panel.cm-search)::after {
    content: "";
    order: 1;
    flex-basis: 100%;
  }
  .code-surface :global(.cm-panel.cm-search label) {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    margin-right: 6px;
    order: 2;
    color: var(--ke-text-secondary);
  }
  p {
    margin: 8px 12px;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
  }
  .document-toolbar.pager {
    margin: 0;
    justify-content: center;
    border-top: 1px solid var(--ke-border);
  }
</style>
