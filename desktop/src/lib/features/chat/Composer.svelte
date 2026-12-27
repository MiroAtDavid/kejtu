<script lang="ts">
  import { getContext } from "svelte";
  import { readable } from "svelte/store";
  import { PICTURE_CHAT, type PictureChat } from "../pictures/chat-pictures";
  import PictureActions from "../pictures/PictureActions.svelte";
  import PictureChoice from "../pictures/PictureChoice.svelte";
  const pictureChat = getContext<PictureChat | undefined>(PICTURE_CHAT);
  const picturesAvailable = pictureChat?.available ?? readable(false);
  import StudyRequestCard from "./StudyRequestCard.svelte";
  import {
    draftStudyRequests,
    withStudyRequests,
    type StudyReference,
    type StudyRequest,
  } from "./study-requests";
  export let onOpenStudy:
    ((reference: StudyReference) => Promise<void>) | undefined = undefined;
  let showRequestText = false;
  $: if (!draft) showRequestText = false;
  import SkillChooser from "./SkillChooser.svelte";
  import { readingChoice } from "$lib/design/theme";
  import type { SkillSelection } from "$lib/api/wire.generated";
  import type { Snippet } from "svelte";
  export let selectedSkill: SkillSelection | null = null;
  /** Conversation-level chips beside the chosen skill (the project chip). */
  export let tools: Snippet | undefined = undefined;
  /** Controls kept at the far end of the row, after the context chips. */
  export let endTools: Snippet | undefined = undefined;
  import { afterUpdate, onDestroy, onMount, tick } from "svelte";
  import { CompositionGuard, composerAction } from "./keys";
  import {
    draftImages,
    withImages,
    readImage,
    imageFileLength,
    checkImageCapacity,
    imageAllowance,
    imageBytes,
    byteSize,
    validateDraftImage,
  } from "./images";
  import ImageGallery from "./ImageGallery.svelte";
  import {
    droppedImage,
    listenImageDrops,
    nativeClipboardFallback,
    nativeImageInput,
    readComposerClipboard,
    type ImageDrop,
  } from "$lib/api/image-input";

  /** Draft text. Owned by the coordinator so it survives view switches. */
  export let draft = "";
  export let documentMode = false;
  /** A Markdown document's marked passage, shown like a marked PDF passage. */
  export let documentCard: StudyRequest | null = null;
  export let onRemoveDocumentCard: (() => void) | undefined = undefined;
  export let conversationId = "";
  /** No usable conversation is loaded: the field cannot accept input at all. */
  export let disabled = false;
  /** The draft cannot be submitted right now (locked, empty, or work running). */
  export let readOnly = false;
  export let sending = false;
  export let autoFocus = false;
  export let onSend: () => void = () => {};
  export let onImageViewer: (open: boolean) => void = () => {};

  const guard = new CompositionGuard();
  let field: HTMLTextAreaElement | undefined;
  let form: HTMLFormElement | undefined;
  let unlistenImages: (() => void) | undefined;
  let sizeObserver: ResizeObserver | undefined;
  let focused = false;
  let focusPending = false;
  export let maximumMessageBytes: number | null = null;
  let skills: SkillChooser;
  let activeOptionId: string | undefined;
  let skillQuery: string | null = null;
  let slashStart = 0,
    slashEnd = 0,
    dismissedSlash = "";
  let imageProgress = "";
  function syncSkillQuery() {
    if (documentMode || !field || guard.composing) return;
    const before = field.value.slice(0, field.selectionStart);
    const start = before.lastIndexOf("\n") + 1;
    const line = before.slice(start);
    if (
      !line.startsWith("/") ||
      line === dismissedSlash ||
      field.selectionStart !== field.selectionEnd
    ) {
      skillQuery = null;
      return;
    }
    slashStart = start;
    slashEnd = field.selectionStart;
    skillQuery = line
      .slice(1)
      .replace(/^\s*skill(?:\s+|$)/i, "")
      .trim();
  }
  function chooseSkill() {
    if (!field) return;
    const text = field.value.slice(0, slashStart) + field.value.slice(slashEnd);
    draft = withImages(
      showRequestText ? text : withStudyRequests(text, studyDraft.requests),
      visibleDraft.images,
    );
    skillQuery = null;
    dismissedSlash = "";
    void tick().then(() => {
      field?.focus();
      field?.setSelectionRange(slashStart, slashStart);
    });
  }
  $: messageTooLarge =
    maximumMessageBytes !== null &&
    new TextEncoder().encode(draft).length > maximumMessageBytes;

  let picker: HTMLInputElement;
  let pickerConversation = "";
  let readingImage = false;
  let imageError = "";
  let destroyed = false;
  let dragDepth = 0;
  const isFileDrag = (event: DragEvent) =>
    Array.from(event.dataTransfer?.types ?? []).some((type) =>
      ["Files", "text/uri-list", "x-special/gnome-copied-files"].includes(type),
    );
  function transferredFiles(data: DataTransfer | null | undefined): File[] {
    const files = Array.from(data?.files ?? []);
    if (files.length) return files;
    return Array.from(data?.items ?? [])
      .filter((item) => item.kind === "file")
      .map((item) => item.getAsFile())
      .filter((file): file is File => file !== null);
  }
  function dragOver(event: DragEvent) {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.dataTransfer)
      event.dataTransfer.dropEffect =
        disabled || readOnly || sending || readingImage ? "none" : "copy";
  }
  function drop(event: DragEvent) {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    event.stopPropagation();
    dragDepth = 0;
    if (disabled || readOnly || sending || readingImage) {
      imageError =
        "Images cannot be attached right now. Try again when the message box is ready.";
      return;
    }
    const files = transferredFiles(event.dataTransfer);
    if (!files.length) return;
    void attach(files);
  }
  function preventFileNavigation(event: DragEvent) {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = "none";
    if (event.type === "drop") {
      dragDepth = 0;
      imageError = "Drop images on the message box to attach them.";
    }
  }
  $: visibleDraft = draftImages(draft);
  $: studyDraft = draftStudyRequests(visibleDraft.text);
  function openImagePicker() {
    pickerConversation = conversationId;
    picker.click();
  }
  function pickImages() {
    const files = Array.from(picker.files ?? []);
    // Reset so the same image can be selected again after removal or rejection.
    picker.value = "";
    if (!destroyed && pickerConversation === conversationId && files.length)
      void attach(files);
  }
  async function attach(files: File[]) {
    if (documentMode) {
      imageError = "Return to ordinary chat to attach images.";
      return;
    }
    try {
      // File metadata gives us the whole batch size before FileReader or image decoding.
      checkImageCapacity(
        visibleDraft.text,
        [
          ...visibleDraft.images.map((i) => i.length),
          ...files.map(imageFileLength),
        ],
        maximumMessageBytes,
      );
    } catch (error) {
      imageError = (error as Error).message;
      return;
    }
    return attachImages(files.length, (index) => readImage(files[index]));
  }
  async function attachImages(
    count: number,
    read: (index: number) => Promise<string | null>,
  ) {
    if (documentMode) {
      imageError = "Return to ordinary chat to attach images.";
      return;
    }
    if (disabled || readOnly || sending || readingImage || !count) return;
    const before = draft,
      identity = conversationId;
    readingImage = true;
    imageError = "";
    try {
      if (visibleDraft.images.length + count > 32)
        throw Error("Use up to 32 images per message.");
      const images = [...visibleDraft.images];
      // Sequential reads bound memory and stop as soon as a batch cannot fit.
      // Commit only the complete batch; rejection never discards the existing draft.
      for (let index = 0; index < count; index++) {
        imageProgress = `Reading image ${index + 1} of ${count}…`;
        const image = await read(index);
        if (!image) return;
        if (destroyed || identity !== conversationId) return;
        if (before !== draft || disabled || readOnly || sending)
          throw Error(
            "The draft changed while reading. Please attach the image again.",
          );
        validateDraftImage(image);
        checkImageCapacity(
          visibleDraft.text,
          [...images.map((i) => i.length), image.length],
          maximumMessageBytes,
        );
        images.push(image);
      }
      draft = withImages(visibleDraft.text, images);
    } catch (error) {
      if (!destroyed && identity === conversationId)
        imageError =
          error instanceof Error
            ? error.message
            : typeof error === "string"
              ? error
              : "This image could not be read.";
    } finally {
      readingImage = false;
      imageProgress = "";
    }
  }
  let readingClipboard = false;
  async function pasteFromDesktop(
    target: HTMLTextAreaElement,
    preferText: boolean,
  ) {
    if (readingClipboard || disabled || guard.composing) return;
    const before = draft,
      identity = conversationId,
      start = target.selectionStart,
      end = target.selectionEnd,
      owner = target.ownerDocument;
    const stillCurrent = () =>
      !destroyed &&
      !disabled &&
      identity === conversationId &&
      target === field &&
      owner.activeElement === target &&
      before === draft &&
      !guard.composing &&
      start === target.selectionStart &&
      end === target.selectionEnd;
    readingClipboard = true;
    imageError = "";
    try {
      const content = await readComposerClipboard(preferText);
      if (!content || !stillCurrent()) return;
      if (content.kind === "image") {
        await attachImages(1, async () => content.value);
        return;
      }
      const text = content.value.replace(/\r\n?/g, "\n");
      // WebKit's editing command keeps undo history and fires the normal input
      // handler. Fall back to the current selection on engines without it.
      if (!owner.execCommand?.("insertText", false, text)) {
        target.setRangeText(text, start, end, "end");
        target.dispatchEvent(new Event("input", { bubbles: true }));
      }
    } catch (error) {
      if (stillCurrent())
        imageError =
          typeof error === "string"
            ? error
            : "The clipboard could not be read.";
    } finally {
      readingClipboard = false;
    }
  }

  function paste(event: ClipboardEvent) {
    const files = transferredFiles(event.clipboardData);
    const types = Array.from(event.clipboardData?.types ?? []);
    const plainText = types.some(
      (type) => type.split(";", 1)[0] === "text/plain",
    );
    const desktopTarget =
      event.isTrusted && nativeClipboardFallback() ? field : null;
    // WebKitGTK can expose a BMP-only Wayland clipboard as a zero-byte PNG.
    // Leave plain text alone and ask GTK for the actual image on trusted paste.
    const emptyPng =
      files.length === 1 &&
      files[0].type === "image/png" &&
      files[0].size === 0;
    if (desktopTarget && emptyPng && plainText) return;
    // WSLg can offer a bitmap as a file, or as a MIME type alongside HTML.
    // Route that bitmap through GTK without diverting ordinary plain text.
    const bitmap =
      (files.length === 1 && files[0].type === "image/bmp") ||
      (!files.length && types.includes("image/bmp") && !plainText);
    // WebKitGTK can omit formats for both text and screenshots. Ask GTK for
    // plain text first in that case; don't intercept ordinary WebView text paste.
    const unknown = !types.length && !files.length;
    if (
      desktopTarget &&
      (emptyPng ||
        bitmap ||
        unknown ||
        (!files.length &&
          !types.some((type) => type.startsWith("text/")) &&
          types.some((type) => type.startsWith("image/"))))
    ) {
      event.preventDefault();
      void pasteFromDesktop(desktopTarget, unknown);
    } else if (files.length) {
      event.preventDefault();
      void attach(files);
    } else if (desktopTarget && !plainText && types.includes("text/html")) {
      // WebKit can expose only HTML when the clipboard also contains a bitmap.
      // Let the normal paste happen; the async image is ignored if the draft
      // or selection changed while the WebView handled it.
      void pasteFromDesktop(desktopTarget, false);
    }
  }

  function nativeDrop(drop: ImageDrop) {
    if (destroyed) return;
    if (drop.kind === "leave") {
      dragDepth = 0;
      return;
    }
    const target = document.elementFromPoint(drop.x, drop.y);
    const inside = target !== null && form?.contains(target);
    if (drop.kind === "over") {
      dragDepth = inside ? 1 : 0;
      return;
    }
    dragDepth = 0;
    if (!inside) {
      imageError = "Drop images on the message box to attach them.";
      return;
    }
    if (disabled || readOnly || sending || readingImage) {
      imageError =
        "Images cannot be attached right now. Try again when the message box is ready.";
      return;
    }
    if (drop.error) {
      imageError = drop.error;
      return;
    }
    if (
      !drop.token ||
      !Number.isInteger(drop.count) ||
      drop.count < 1 ||
      drop.count > 32
    ) {
      imageError = "Drop between 1 and 32 PNG or JPEG images.";
      return;
    }
    void attachImages(drop.count, (index) => droppedImage(drop.token!, index));
  }

  onMount(() => {
    void listenImageDrops(nativeDrop)
      .then((off) => {
        if (destroyed) off();
        else unlistenImages = off;
      })
      .catch(() => {
        if (!destroyed && nativeImageInput())
          imageError =
            "Image drops are unavailable. Try pasting an image instead.";
      });
  });
  $: if (autoFocus) focusPending = true;

  export function focus() {
    if (field && !disabled) field.focus({ preventScroll: true });
  }

  /**
   * What the last measurement was taken against: the text *and* the field width.
   *
   * Both matter. Text alone misses reflow — the same draft wraps onto more lines
   * in a narrower window, so the field must grow without another keystroke. Width
   * alone misses an external clear. Keying on the pair, and skipping a write when
   * the key is unchanged, is also what stops the observer from reacting to its own
   * height writes: writing the height does not change `clientWidth`.
   */
  let measured = "\u0000";

  /**
   * Grow the field with its content, capped at the old 10rem ceiling, then let it
   * scroll. Height is reset to `auto` first because re-measuring from the current
   * height can only grow a field, so a shortened or cleared draft would never
   * shrink it.
   *
   * `scrollHeight` is trusted as the measurement. An environment with no layout
   * reports 0, which leaves the field's natural single-line height instead of
   * writing an inline `0px` that would hide it.
   */
  // A new text size changes the draft's height without resizing the field, so
  // measure again when it changes. A plain subscription, not a reactive
  // statement: that would also run again after every measure. Under reduced
  // motion every style change is a 0.01ms transition (chat.css) and the size
  // reaches the field through inherited values, one frame each, so the new
  // font is only readable a few frames later: measure at once and on the next
  // frames.
  const stopReading = readingChoice.subscribe(() => {
    void tick().then(() => settleSize(5));
  });
  function settleSize(frames: number) {
    measure(true);
    if (frames > 0 && typeof requestAnimationFrame === "function")
      requestAnimationFrame(() => settleSize(frames - 1));
  }
  function measure(force = false) {
    if (!field) return;
    const key = `${field.clientWidth}|${field.value}`;
    if (!force && measured === key) return;
    measured = key;
    // Measuring collapses the field to one line for a moment. The bar lies in
    // the transcript's scroll flow, so that moment would shorten the page: a
    // reader at the newest reply is pulled up and then glides back down, on
    // every keystroke of a multi-line draft. Hold the row's height meanwhile.
    const row = field.parentElement;
    if (row) row.style.minHeight = `${field.offsetHeight}px`;
    field.style.height = "auto";
    const natural = field.scrollHeight;
    if (natural > 0) field.style.height = `${Math.min(natural, 160)}px`;
    if (row) row.style.minHeight = "";
  }

  /** Covers the reader's own typing. */
  function oninput(event: Event) {
    draft = withImages(
      showRequestText
        ? (event.target as HTMLTextAreaElement).value
        : withStudyRequests(
            (event.target as HTMLTextAreaElement).value,
            studyDraft.requests,
          ),
      visibleDraft.images,
    );
    measure();
    dismissedSlash = "";
    syncSkillQuery();
  }

  /**
   * Covers text changed from outside this component — above all the
   * coordinator's acknowledged-send clear, which writes the `draft` prop rather
   * than typing. `afterUpdate` runs after Svelte has flushed the new value into
   * the DOM, so it sees the cleared text; a reactive statement would still be
   * looking at the previous value.
   */
  afterUpdate(() => {
    measure();
    if (focusPending && autoFocus && !disabled && !readOnly && !sending) {
      focusPending = false;
      focus();
    }
  });

  $: if (field) {
    // Establish the measurement once the element is bound.
    void draft;
    measure();
  }

  $: if (field) {
    // Reflow: a width change with unchanged text still changes how many lines the
    // draft occupies. The field's width follows the reading column, so observing
    // the field is enough. `measure()` skips its own height writes (the key
    // includes only width and text), so this cannot feed back into itself.
    sizeObserver?.disconnect();
    sizeObserver =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(() => measure())
        : undefined;
    sizeObserver?.observe(field);
  }

  function keydown(event: KeyboardEvent) {
    if (!guard.composing && skills?.keydown(event)) return;
    const action = composerAction(event, guard.composing);
    if (action !== "submit") return;
    // Bare Enter submits; Shift+Enter keeps the textarea's native newline.
    event.preventDefault();
    submit();
  }

  function submit() {
    if (
      disabled ||
      readOnly ||
      sending ||
      readingClipboard ||
      readingImage ||
      messageTooLarge ||
      skillQuery !== null
    )
      return;
    if (!draft.trim()) return;
    onSend();
  }

  onDestroy(() => {
    destroyed = true;
    stopReading();
    unlistenImages?.();
    sizeObserver?.disconnect();
    guard.destroy();
  });
</script>

<svelte:window
  on:dragover={preventFileNavigation}
  on:drop={preventFileNavigation}
  on:blur={() => (dragDepth = 0)}
/>

<form
  bind:this={form}
  class:dragging={dragDepth > 0}
  on:dragenter={(event) => {
    if (isFileDrag(event)) {
      event.preventDefault();
      dragDepth++;
    }
  }}
  on:dragleave={(event) => {
    if (isFileDrag(event)) dragDepth = Math.max(0, dragDepth - 1);
  }}
  on:dragover={dragOver}
  on:drop={drop}
  on:focusin={() => (focused = true)}
  on:focusout={(event) => {
    // Keep the hint in place while clicking a composer control. Collapsing it
    // between pointer-down and click would move that control out from under the pointer.
    focused =
      event.relatedTarget instanceof Node &&
      !!form?.contains(event.relatedTarget);
  }}
  on:submit|preventDefault={submit}
  aria-label="Message composer"
>
  <div
    class="composer-box"
    class:with-add={!documentMode && $picturesAvailable}
  >
    {#if !documentMode && $picturesAvailable && pictureChat}
      <PictureActions
        chat={pictureChat}
        attach={openImagePicker}
        disabled={disabled ||
          readOnly ||
          sending ||
          readingImage ||
          readingClipboard}
      />
    {/if}
    <div class="composer-body">
      {#if !documentMode && $picturesAvailable && pictureChat}
        <PictureChoice chat={pictureChat} disabled={sending} />
      {/if}
      {#if !showRequestText}
        {#each studyDraft.requests as study, index}
          <StudyRequestCard
            request={study}
            onOpen={onOpenStudy}
            disabled={disabled || readOnly || sending}
            onEdit={() => {
              showRequestText = true;
              focus();
            }}
            onRemove={() =>
              (draft = withImages(
                withStudyRequests(
                  studyDraft.text,
                  studyDraft.requests.filter((_, at) => at !== index),
                ),
                visibleDraft.images,
              ))}
          />
        {/each}
      {:else if studyDraft.requests.length}
        <button
          type="button"
          class="request-view"
          on:click={() => (showRequestText = false)}>Show source card</button
        >
      {/if}
      {#if documentCard}<StudyRequestCard
          request={documentCard}
          place=""
          details={false}
          disabled={disabled || readOnly || sending}
          onRemove={onRemoveDocumentCard}
        />{/if}
      <div class="search-field" class:blank={!draft} class:focused>
        {#if focused && !draft && !disabled && !readOnly && !sending}
          <span class="terminal-caret" aria-hidden="true"></span>
        {/if}
        <textarea
          aria-label="Message"
          placeholder={documentMode
            ? "Ask about this document…"
            : "Write a message…"}
          aria-describedby="composer-image-limits"
          aria-autocomplete="list"
          aria-activedescendant={activeOptionId}
          aria-controls={skillQuery !== null ? "composer-skills" : undefined}
          rows="1"
          {disabled}
          aria-disabled={disabled ? "true" : "false"}
          bind:this={field}
          value={showRequestText ? visibleDraft.text : studyDraft.text}
          on:input={oninput}
          on:paste={paste}
          on:keydown={keydown}
          on:keyup={(event) => {
            if (
              !["Escape", "Enter", "Tab", "ArrowUp", "ArrowDown"].includes(
                event.key,
              )
            )
              syncSkillQuery();
          }}
          on:click={syncSkillQuery}
          on:compositionstart={() => guard.start()}
          on:compositionend={() => guard.end()}
        ></textarea>
      </div>
      <ImageGallery
        onViewerChange={onImageViewer}
        compact
        images={visibleDraft.images.map((src, index) => ({
          id: `draft-${index}`,
          src,
        }))}
        disabled={disabled || readOnly || sending || readingImage}
        onRemove={(index) =>
          (draft = withImages(
            visibleDraft.text,
            visibleDraft.images.filter((_, i) => i !== index),
          ))}
      />
      <p
        id="composer-image-limits"
        class="image-limits"
        hidden={!visibleDraft.images.length && !dragDepth}
      >
        {#if maximumMessageBytes !== null}
          {visibleDraft.images.length
            ? `${visibleDraft.images.length} image${visibleDraft.images.length === 1 ? "" : "s"} · ${byteSize(visibleDraft.images.reduce((total, image) => total + imageBytes(image), 0))} total. `
            : "PNG/JPEG · "}
          About {byteSize(
            imageAllowance(
              visibleDraft.text,
              Math.max(1, visibleDraft.images.length),
              maximumMessageBytes,
            ),
          )} total with this text · 1.4 MB each · 4096 × 4096 px.
        {:else}Image limits are loading…{/if}
      </p>
      {#if readingImage}<p class="image-limits" role="status">
          {imageProgress}
        </p>{/if}
      {#if imageError}<p class="image-error" role="alert">{imageError}</p>{/if}
      {#if messageTooLarge}<p class="image-error" role="alert">
          This message is too large. Remove an image or shorten the text before
          sending.
        </p>{/if}
    </div>
    <button
      class="send"
      type="submit"
      aria-label="Send message"
      title="Send message · Enter"
      disabled={disabled ||
        readOnly ||
        sending ||
        readingClipboard ||
        readingImage ||
        messageTooLarge ||
        skillQuery !== null ||
        !draft.trim()}
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        aria-hidden="true"><path d="m5 12 7-7 7 7M12 5v14" /></svg
      >
    </button>
  </div>
  <div class="composer-notes" class:reserved={!!tools || !!endTools}>
    <div class="composer-context">
      {#if !documentMode}
        <input
          bind:this={picker}
          type="file"
          accept="image/png,image/jpeg"
          multiple
          hidden
          on:change={pickImages}
        />
        {#if !$picturesAvailable}<button
            type="button"
            class="attach-images"
            on:click={openImagePicker}
            disabled={disabled ||
              readOnly ||
              sending ||
              readingImage ||
              readingClipboard}>Attach images</button
          >{/if}
      {/if}
      {#if tools}{@render tools()}{/if}
      {#if !documentMode}<SkillChooser
          bind:this={skills}
          bind:activeOptionId
          bind:selectedSkill
          anchor={field}
          query={skillQuery}
          disabled={disabled || readOnly || sending}
          onChoose={chooseSkill}
          onDismiss={() => {
            dismissedSlash = field?.value.slice(slashStart, slashEnd) ?? "";
            skillQuery = null;
          }}
        />{/if}
    </div>
    {#if endTools}<div class="composer-end-tools">
        {@render endTools()}
      </div>{/if}
  </div>
</form>

<style>
  .request-view {
    border: 0;
    background: none;
    color: var(--ke-text-secondary);
    font: 11px/1.6 var(--ke-font-ui);
    text-align: left;
    cursor: pointer;
  }

  .image-limits {
    margin: 0;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-2xs);
    line-height: 1.5;
  }
  .image-limits[hidden] {
    display: none;
  }
  form.dragging .composer-box {
    outline: 1px dashed var(--ke-text-secondary);
    outline-offset: 3px;
  }
  .image-error {
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
    margin: 0;
  }
  .send {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: transparent;
    color: var(--ke-text-tertiary);
    cursor: pointer;
  }
  .send:hover {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .send:disabled {
    opacity: 0.3;
    cursor: default;
  }
  .send:focus-visible {
    outline: 2px solid var(--ke-text-secondary);
    outline-offset: 2px;
  }
  form {
    position: relative;
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: var(--ke-space-2);
  }
  /* The field is a soft tint without an outline. It holds only the draft and
     Send, so it is one line tall when empty; Send stays on the last line. */
  .composer-box.with-add {
    padding-left: var(--ke-space-2);
    gap: var(--ke-space-1);
  }
  .composer-box {
    display: flex;
    align-items: flex-end;
    gap: var(--ke-space-2);
    padding: var(--ke-space-2) var(--ke-space-2) var(--ke-space-2)
      var(--ke-space-4);
    border-radius: 14px;
    background: var(--ke-soft-fill);
  }
  /* The project and the chosen skill are a quiet line under the field, where
     their menus can still open over the transcript. Align the first icon
     with the draft text and the trailing control with Send. */
  .composer-notes {
    display: flex;
    align-items: flex-start;
    gap: 0 var(--ke-space-1);
    min-width: 0;
    padding-inline: 6px var(--ke-space-2);
  }
  .composer-context {
    display: flex;
    flex: 1 1 0;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 var(--ke-space-1);
    min-width: 0;
  }
  .attach-images {
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: transparent;
    color: var(--ke-text-secondary);
    padding: 4px 6px;
    min-height: 28px;
    font: inherit;
    font-size: var(--ke-text-xs);
    cursor: pointer;
  }
  .attach-images:hover:not(:disabled) {
    background: var(--ke-soft-fill);
    color: var(--ke-text-primary);
  }
  .attach-images:focus-visible {
    outline: 2px solid var(--ke-text-secondary);
    outline-offset: 2px;
  }
  .attach-images:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .composer-end-tools {
    display: flex;
    min-width: 0;
    max-width: 50%;
  }
  /* Hold the line's height while the project is still loading. */
  .composer-notes.reserved {
    min-height: 28px;
  }
  /* Long attachments scroll inside the field. */
  .composer-body {
    display: flex;
    flex: 1 1 auto;
    min-width: 0;
    flex-direction: column;
    gap: var(--ke-space-2);
    max-height: 40dvh;
    overflow-y: auto;
    overscroll-behavior: contain;
  }
  .composer-body > :global(*) {
    flex: none;
  }
  .search-field {
    position: relative;
    display: flex;
    /* Not stretched: while its row's height is held for measuring, the field
       must still report its own content height. */
    align-items: flex-start;
    font: var(--ke-chat-user-font);
  }
  .search-field textarea {
    width: 100%;
  }
  .search-field.blank.focused:has(.terminal-caret) textarea {
    caret-color: transparent;
  }
  /* Original QuestionField caret, including its reduced-motion behaviour. */
  .terminal-caret {
    position: absolute;
    left: 0;
    top: 0.4rem;
    width: 1.5px;
    height: 1.15em;
    background: var(--ke-text-primary);
    pointer-events: none;
    animation: caret-blink 2.2s step-end infinite;
  }
  @keyframes caret-blink {
    0%,
    55%,
    100% {
      opacity: 1;
    }
    56%,
    99% {
      opacity: 0;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .terminal-caret {
      animation: none;
    }
  }
  textarea {
    min-width: 0;
    max-height: 10rem;
    padding: var(--ke-space-1) 0;
    border: none;
    border-radius: 0;
    resize: none;
    overflow-y: auto;
    background: transparent;
    color: var(--ke-text-primary);
    font: inherit;
    caret-color: var(--ke-text-primary);
  }
  textarea:focus {
    outline: none;
  }
  textarea::placeholder {
    color: var(--ke-text-tertiary);
  }
  textarea:disabled {
    opacity: 0.6;
  }
</style>
