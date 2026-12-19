<script lang="ts">
  import { getContext, onMount } from "svelte";
  import NativePage from "./NativePage.svelte";
  import { nativePages } from "./native-page";
  import { imageBytes } from "$lib/features/chat/images";
  import {
    PREVIEW_CHAT,
    browserSession,
    previewSession,
    type PreviewEvent,
    mergePreviewInput,
    type PreviewFrame,
    type PreviewImage,
    type PreviewLink,
    type ShowPreview,
  } from "./html-preview";

  export let live = nativePages();
  let page: NativePage;
  export let courseId = "";
  export let file = "";
  export let sha256 = "";
  export let link: PreviewLink | undefined = undefined;
  export let onReady: (ready: boolean) => void = () => {};
  export let browserUrl = "";
  export let visible = true;
  export let onLocation: (
    frame: PreviewFrame,
    navigation: boolean,
  ) => void = () => {};
  export let onFailure: (cause: unknown) => void = () => {};
  export let onPointing: (on: boolean) => void = () => {};

  const showInChat = getContext<ShowPreview | undefined>(PREVIEW_CHAT);
  let surface: HTMLCanvasElement;
  let container: HTMLElement;
  let request: ReturnType<typeof previewSession>;
  let shown: PreviewImage | undefined;
  let stopped = false,
    failed = false,
    queued = 0;
  let chain = Promise.resolve();
  let lastQueued: PreviewEvent | undefined;
  let error = "",
    sharing = false;
  let sizeKey = "",
    dragging = false;
  let settle: ReturnType<typeof setTimeout> | undefined;
  let viewport = { width: 0, height: 0 };
  let target = { width: 0, height: 0 };

  function ready() {
    return (
      !!shown &&
      !!showInChat &&
      !sharing &&
      !failed &&
      viewport.width === target.width &&
      viewport.height === target.height
    );
  }

  async function paint(frame: PreviewFrame, navigation = false) {
    if (!frame.image) {
      if (shown) shown = { ...shown, path: frame.path };
      if (frame.url) onLocation(frame, navigation);
      onReady(ready());
      return;
    }
    const image = new Image();
    image.src = frame.image;
    await image.decode();
    if (stopped) return;
    if (
      image.naturalWidth !== frame.width ||
      image.naturalHeight !== frame.height
    )
      throw Error("The preview frame changed size unexpectedly.");
    const ctx = surface.getContext("2d");
    if (!ctx) throw Error("The preview display is unavailable.");
    if (surface.width !== frame.width) surface.width = frame.width;
    if (surface.height !== frame.height) surface.height = frame.height;
    ctx.drawImage(image, 0, 0);
    viewport = { width: frame.width, height: frame.height };
    shown = { path: frame.path, image: frame.image };
    if (frame.url) onLocation(frame, navigation);
    onReady(ready());
  }
  export function navigate(event: PreviewEvent) {
    if (live) return page?.navigate(event) ?? false;
    if (!browserUrl || stopped || failed || sharing) return false;
    onReady(false);
    error = "";
    send(event);
    return true;
  }
  function send(event: PreviewEvent) {
    if (stopped || failed) return;
    clearTimeout(settle);
    if (lastQueued && mergePreviewInput(lastQueued, event)) return;
    lastQueued = event;
    queued++;
    chain = chain
      .then(async () => {
        if (lastQueued === event) lastQueued = undefined;
        if (stopped || failed) return;
        const frame = await request(event);
        if (!stopped)
          await paint(
            frame,
            ["open", "navigate", "back", "forward", "reload"].includes(
              event.action,
            ),
          );
      })
      .catch((cause) => {
        if (stopped) return;
        failed = true;
        onFailure(cause);
        shown = undefined;
        surface
          .getContext("2d")
          ?.clearRect(0, 0, surface.width, surface.height);
        onReady(false);
        error = cause instanceof Error ? cause.message : String(cause);
      })
      .finally(() => {
        queued--;
        // A wheel event can finish before the new pixels have been composited.
        // Pick up the settled view promptly, without polling faster while idle.
        if (
          !queued &&
          !stopped &&
          !failed &&
          event.action !== "frame" &&
          event.action !== "text"
        ) {
          settle = setTimeout(() => {
            if (visible && shown && !sharing && !document.hidden)
              send({ action: "frame" });
          }, 55);
        }
      });
  }
  function size() {
    const { width, height } = container.getBoundingClientRect();
    if (width < 1 || height < 1) return;
    const scale = Math.min(
      1,
      4096 / width,
      4096 / height,
      Math.sqrt(8_500_000 / (width * height)),
    );
    const dimensions = {
      width: Math.max(1, Math.floor(width * scale)),
      height: Math.max(1, Math.floor(height * scale)),
      theme: matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light",
      motion: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "reduce"
        : "no-preference",
    };
    const key = JSON.stringify(dimensions);
    if (key === sizeKey) return;
    target = dimensions;
    onReady(false);
    send(
      sizeKey
        ? { action: "resize", ...dimensions }
        : {
            action: "open",
            ...(browserUrl
              ? { url: browserUrl }
              : link
                ? { version_id: link.version }
                : { sha256 }),
            ...dimensions,
          },
    );
    sizeKey = key;
  }
  function point(clientX: number, clientY: number) {
    const rect = surface.getBoundingClientRect();
    const clamp = (value: number, maximum: number) =>
      Math.max(0, Math.min(maximum - 1, Math.floor(value)));
    return {
      x: clamp(
        ((clientX - rect.left) * target.width) / rect.width,
        target.width,
      ),
      y: clamp(
        ((clientY - rect.top) * target.height) / rect.height,
        target.height,
      ),
    };
  }
  function pointer(event: PointerEvent, phase: "down" | "up" | "move") {
    if (
      !shown ||
      sharing ||
      !event.isPrimary ||
      (phase !== "move" && event.button !== 0)
    )
      return;
    if (phase === "down") {
      dragging = true;
      surface.focus({ preventScroll: true });
      surface.setPointerCapture(event.pointerId);
    }
    if (phase === "up") {
      if (!dragging) return;
      dragging = false;
    }
    send({ action: "pointer", phase, ...point(event.clientX, event.clientY) });
  }
  function wheel(event: WheelEvent) {
    if (!shown || sharing) return;
    event.preventDefault();
    const unit =
      event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? target.height : 1;
    const delta = (n: number) =>
      Math.max(-16384, Math.min(16384, Math.round(n)));
    const dx = delta(event.deltaX * unit),
      dy = delta(event.deltaY * unit);
    if (dx || dy)
      send({
        action: "scroll",
        ...point(event.clientX, event.clientY),
        dx,
        dy,
      });
  }
  function keyboard(event: KeyboardEvent) {
    if (!shown || sharing || event.isComposing) return;
    // Escape returns keyboard focus to the app. Tab otherwise moves through the page itself.
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      container
        .closest("section.source-pane")
        ?.querySelector<HTMLElement>("[data-preview-mode]")
        ?.focus();
      return;
    }
    if (
      [...event.key].length === 1 &&
      !event.ctrlKey &&
      !event.altKey &&
      !event.metaKey
    ) {
      event.preventDefault();
      event.stopPropagation();
      send(
        event.key === " "
          ? { action: "key", key: "Space" }
          : { action: "text", text: event.key },
      );
      return;
    }
    if (
      !/^(Enter|Tab|Backspace|Delete|Home|End|Arrow(Up|Down|Left|Right)|Page(Up|Down)|Insert|[a-z0-9])$/i.test(
        event.key,
      )
    )
      return;
    const modifiers = [
      event.shiftKey && "Shift",
      event.ctrlKey && "Control",
      event.altKey && "Alt",
      event.metaKey && "Meta",
    ].filter(Boolean);
    event.preventDefault();
    event.stopPropagation();
    send({ action: "key", key: [...modifiers, event.key].join("+") });
  }
  export function find() {
    if (live) void page?.startFind();
  }
  export async function share(quote = false) {
    if (live) return page?.share(quote);
    if (!ready() || !showInChat || stopped || !visible) return;
    const displayed = shown;
    sharing = true;
    onReady(false);
    error = "";
    try {
      await showInChat(async (allowance) => {
        await chain;
        const frame = shown;
        if (stopped || failed || !frame || !visible)
          throw Error("Reopen the preview before sharing.");
        if (browserUrl && frame.image !== displayed?.image)
          throw Error("The page changed. Choose Show Kejtu again.");
        // Encode the already displayed pixels. The page may have changed since this frame.
        const limit = allowance(frame.path);
        let image = frame.image;
        if (limit > 0 && imageBytes(image) > limit) {
          for (const quality of [0.85, 0.65, 0.45, 0.25]) {
            const jpeg = surface.toDataURL("image/jpeg", quality);
            if (imageBytes(jpeg) <= limit) {
              image = jpeg;
              break;
            }
          }
        }
        await request({ action: "check" });
        if (stopped || failed)
          throw Error("The preview closed before sharing.");
        if (
          !visible ||
          shown !== frame ||
          viewport.width !== target.width ||
          viewport.height !== target.height
        )
          throw Error("The page changed. Choose Show Kejtu again.");
        if (image !== frame.image)
          await paint({ ...viewport, path: frame.path, image });
        if (stopped || failed)
          throw Error("The preview closed before sharing.");
        return { path: frame.path, image };
      });
    } catch (cause) {
      if (!stopped)
        error = cause instanceof Error ? cause.message : String(cause);
    } finally {
      sharing = false;
      if (!stopped) onReady(ready());
    }
  }

  onMount(() => {
    if (live) return;
    request = browserUrl
      ? browserSession()
      : previewSession(courseId, file, link);
    const observer = new ResizeObserver(size);
    observer.observe(container);
    const color = matchMedia("(prefers-color-scheme: dark)");
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    color.addEventListener("change", size);
    motion.addEventListener("change", size);
    size();
    const timer = setInterval(() => {
      if (visible && shown && !queued && !sharing && !document.hidden)
        send({ action: "frame" });
    }, 1000);
    return () => {
      stopped = true;
      clearInterval(timer);
      clearTimeout(settle);
      observer.disconnect();
      color.removeEventListener("change", size);
      motion.removeEventListener("change", size);
      onReady(false);
      void chain.then(() => request({ action: "close" })).catch(() => {});
    };
  });
</script>

{#if live}
  <NativePage
    bind:this={page}
    {courseId}
    {file}
    {sha256}
    {link}
    {browserUrl}
    {visible}
    {onLocation}
    {onReady}
    {onFailure}
    {onPointing}
  />
{:else}
  <div class="preview" bind:this={container}>
    <canvas
      bind:this={surface}
      tabindex="0"
      aria-label={browserUrl
        ? "Web page. Press Escape to return to the address bar."
        : "Interactive HTML preview. Press Escape to return to the toolbar."}
      on:pointerdown={(event) => pointer(event, "down")}
      on:pointerup={(event) => pointer(event, "up")}
      on:pointermove={(event) => pointer(event, "move")}
      on:lostpointercapture={(event) => {
        if (dragging) {
          dragging = false;
          send({
            action: "pointer",
            phase: "up",
            ...point(event.clientX, event.clientY),
          });
        }
      }}
      on:wheel|nonpassive={wheel}
      on:keydown={keyboard}
    ></canvas>
    {#if error}<p role="alert" class="notice">{error}</p>
    {:else if !shown}<p role="status" class="notice">
        {browserUrl ? "Opening page…" : "Opening preview…"}
      </p>{/if}
  </div>
{/if}

<style>
  .preview {
    position: relative;
    height: 100%;
    width: 100%;
    min-width: 0;
  }
  canvas {
    display: block;
    width: 100%;
    height: 100%;
    touch-action: none;
  }
  canvas:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: -2px;
  }
  .notice {
    position: absolute;
    top: 0;
    left: 0;
    margin: 8px;
    padding: 4px 6px;
    border-radius: var(--ke-radius-sm);
    background: var(--ke-surface);
    color: var(--ke-text-secondary);
    font: 12px/1.5 var(--ke-font-ui);
  }
</style>
