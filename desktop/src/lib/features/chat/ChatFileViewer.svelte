<script lang="ts">
  import { onMount } from "svelte";
  import Icon from "$lib/design/Icon.svelte";
  import WordReader from "$lib/features/workspace/WordReader.svelte";
  import { readLinkedDocument } from "$lib/features/workspace/document-bytes";
  import { previewFile, type FilePreview } from "./file-links";

  export let initial: FilePreview;
  export let conversation: string;
  export let onDismiss: () => void;
  let dialog: HTMLDialogElement;
  let page = initial;
  let previous: number[] = [];
  let loading = false,
    error = "",
    image = "";
  let active = true;
  function readDocument(_course: string, file: string, current: () => boolean) {
    return readLinkedDocument(
      conversation,
      file,
      initial.version,
      () => active && current(),
    );
  }
  onMount(() => {
    dialog.showModal();
    if (initial.kind === "image") {
      const mime = initial.mime;
      void readDocument("", initial.path, () => active)
        .then(({ bytes }) => {
          if (active)
            image = URL.createObjectURL(new Blob([bytes], { type: mime }));
        })
        .catch((cause) => {
          if (active) error = String(cause);
        });
    }
    return () => {
      active = false;
      if (image) URL.revokeObjectURL(image);
    };
  });
  async function navigate(forward: boolean) {
    if (loading) return;
    const from = page;
    const options =
      from.kind === "pdf"
        ? { page: from.page + (forward ? 1 : -1) }
        : {
            offset:
              forward && "next_offset" in from
                ? (from.next_offset ?? 0)
                : (previous.at(-1) ?? 0),
          };
    loading = true;
    error = "";
    try {
      const next = await previewFile(conversation, initial.path, {
        ...options,
        version_id: initial.version,
      });
      if (!active) return;
      if (
        next.kind === "module" ||
        next.path !== initial.path ||
        next.version !== initial.version
      )
        throw new Error("The file changed. Close and reopen its link.");
      if ("offset" in from)
        previous = forward ? [...previous, from.offset] : previous.slice(0, -1);
      page = next;
    } catch (cause) {
      if (active) error = String(cause);
    } finally {
      if (active) loading = false;
    }
  }
  $: previousPage = page.kind === "pdf" ? page.page > 1 : previous.length > 0;
  $: nextPage =
    page.kind === "pdf"
      ? page.page < page.pages
      : "next_offset" in page && page.next_offset !== null;
</script>

<dialog bind:this={dialog} on:close={onDismiss} aria-label="File preview">
  <header>
    <div>
      <h2>{initial.path.split(/[\\/]/).pop()}</h2>
      <small>{initial.path}</small>
    </div>
    <button
      type="button"
      aria-label="Close file"
      on:click={() => dialog.close()}><Icon name="close" size={18} /></button
    >
  </header>
  {#if error}<p role="alert">{error}</p>{/if}
  <div class="page">
    {#if page.kind === "pdf"}<img
        alt={"PDF page " + page.page}
        src={"data:" + page.image.mime_type + ";base64," + page.image.data}
      />
    {:else if page.kind === "image"}
      {#if image}<img
          alt={initial.path.split(/[\\/]/).pop() || "File preview"}
          src={image}
          on:error={() => (error = "This image could not be decoded.")}
        />
      {:else if !error}<p role="status">Opening image…</p>{/if}
    {:else if page.kind === "word"}<WordReader
        courseId=""
        file={initial.path}
        {readDocument}
      />
    {:else if page.kind === "binary"}<p>
        Binary file · {initial.size.toLocaleString()} bytes
      </p>
      <pre class="bytes">{page.content}</pre>
    {:else if page.kind === "text"}<pre>{page.content}</pre>{/if}
  </div>
  {#if previousPage || nextPage}
    <footer>
      <button
        type="button"
        disabled={loading || !previousPage}
        on:click={() => void navigate(false)}>Previous</button
      >
      <span
        >{page.kind === "pdf"
          ? "Page " + page.page + " of " + page.pages
          : "offset" in page
            ? "Bytes " +
              (page.offset + 1).toLocaleString() +
              "–" +
              (page.next_offset ?? page.size).toLocaleString() +
              " of " +
              page.size.toLocaleString()
            : ""}</span
      >
      <button
        type="button"
        disabled={loading || !nextPage}
        on:click={() => void navigate(true)}>Next</button
      >
    </footer>
  {/if}
</dialog>

<style>
  dialog {
    width: min(52rem, 90vw);
    max-height: 86vh;
    padding: 0;
    color: var(--ke-text-primary);
    background: var(--ke-surface-panel, var(--ke-surface));
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-md);
  }
  dialog[open] {
    display: flex;
    flex-direction: column;
  }
  dialog::backdrop {
    background: #0008;
  }
  header,
  footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.75rem 1rem;
  }
  header {
    border-bottom: 1px solid var(--ke-border);
  }
  h2 {
    font-size: 1.1rem;
    margin: 0;
    overflow-wrap: anywhere;
  }
  small,
  footer span {
    color: var(--ke-text-secondary);
    overflow-wrap: anywhere;
  }
  button {
    cursor: pointer;
    padding: 0.35rem 0.55rem;
    background: var(--ke-surface-inset);
    color: inherit;
    border: 0;
    border-radius: var(--ke-radius-sm);
  }
  button:disabled {
    opacity: 0.45;
    cursor: default;
  }
  .page {
    padding: 1rem;
    overflow: auto;
    min-height: 2rem;
  }
  .page img {
    display: block;
    max-width: 100%;
    margin: auto;
  }
  pre {
    margin: 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font-family: var(--ke-font-mono, monospace);
  }
  footer {
    border-top: 1px solid var(--ke-border);
  }
  [role="alert"] {
    color: var(--ke-danger);
    margin: 0.6rem 1rem;
  }
</style>
