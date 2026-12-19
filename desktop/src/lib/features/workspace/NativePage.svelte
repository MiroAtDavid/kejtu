<script lang="ts">
  import { getContext, onMount, tick } from "svelte";
  import { Channel, invoke } from "@tauri-apps/api/core";
  import { identity } from "$lib/api/client";
  import { workspaceRequest } from "./workspace";
  import { openWebLink, webUrl } from "$lib/api/web-links";
  import {
    placement,
    refusal,
    Refused,
    storedZoom,
    storeZoom,
  } from "./native-page";
  import {
    browserSite,
    PREVIEW_CHAT,
    type PreviewLink,
    type PreviewEvent,
    type PreviewFrame,
    type ShowPreview,
  } from "./html-preview";

  export let courseId: string;
  export let file: string;
  export let sha256: string;
  export let link: PreviewLink | undefined;
  export let browserUrl: string;
  export let visible: boolean;
  export let onLocation: (frame: PreviewFrame, navigation: boolean) => void;
  export let onReady: (ready: boolean) => void;
  export let onFailure: (cause: unknown) => void;
  export let onPointing: (on: boolean) => void = () => {};
  const show = getContext<ShowPreview | undefined>(PREVIEW_CHAT);
  const id = identity();
  const bound = browserUrl
    ? {}
    : {
        path: link?.path ?? file,
        ...(link
          ? { conversation_id: link.conversation }
          : { course_id: courseId }),
      };
  const request = (data: PreviewEvent) =>
    workspaceRequest<Record<string, unknown>>(
      browserUrl ? "browser.control" : "materials.preview",
      { ...bound, session: id, data },
    );
  const control = (command: PreviewEvent | ReturnType<typeof placement>) =>
    invoke<string>("page_view", { id, command });
  let slot: HTMLDivElement;
  let finding = false,
    search = "",
    field: HTMLInputElement;
  let mounted = false,
    disposed = false,
    failed = false,
    checking = false,
    sharing = false,
    pointing = false;
  let loading = true,
    placed = false,
    message = "",
    outside = "",
    here = "",
    refused = false,
    last = "",
    scheduled = 0,
    version = 0;
  let timeout: ReturnType<typeof setTimeout>;
  let attaching: Promise<void>;
  let closing: Promise<void> | undefined;
  $: ready =
    mounted && visible && placed && !failed && !sharing && !loading && !!show;
  $: onReady(ready);
  $: if (mounted) schedule(visible);

  function close() {
    // Close only our lease, including when a tab disappeared during admission.
    if (!closing)
      closing = (async () => {
        await attaching?.catch(() => {});
        await control({ action: "close" }).catch(() => {});
        await request({ action: "close" }).catch(() => {});
      })();
    return closing;
  }
  function fail(error: unknown) {
    if (disposed || failed) return;
    failed = true;
    clearTimeout(timeout);
    note(error instanceof Error ? error.message : String(error));
    onReady(false);
    onFailure(error);
    void close();
  }
  function note(text = "", url = "") {
    message = text;
    outside = url;
  }
  function waitForPage() {
    loading = true;
    version++;
    clearTimeout(timeout);
    timeout = setTimeout(
      () =>
        fail(Error("This page stopped responding. Reload it to try again.")),
      25000,
    );
  }
  function updatePlacement() {
    if (disposed || failed || !mounted) return;
    const target = placement(slot, visible);
    const key = JSON.stringify(target);
    if (key === last) return;
    last = key;
    placed = target.action === "place" && !target.resizing;
    version++;
    void control(target).catch(fail);
  }
  function schedule(_visible = visible) {
    if (scheduled || disposed || failed || !mounted) return;
    scheduled = requestAnimationFrame(() => {
      scheduled = 0;
      updatePlacement();
    });
  }
  async function check() {
    if (!mounted || disposed || checking || failed) return;
    checking = true;
    try {
      await request({ action: "check" });
    } catch (error) {
      fail(error);
    } finally {
      checking = false;
    }
  }
  function find(action: string) {
    void control(
      action === "find" ? { action, text: search } : { action },
    ).catch(fail);
  }
  function dismissFind() {
    finding = false;
    search = "";
    find("done");
    find("focus");
  }
  export async function startFind() {
    if (!mounted || failed || !visible) return;
    finding = true;
    await tick();
    field?.focus();
    field?.select();
  }
  // Quote with nothing selected: the page view outlines what is under the
  // pointer and the next click there arrives as a "picked" event.
  function point(on: boolean) {
    if (pointing === on) return;
    pointing = on;
    onPointing(on);
  }
  async function leave() {
    if (!pointing) return;
    point(false);
    await control({ action: "leave" }).catch(() => {});
  }
  function changed(initial: number) {
    return (
      disposed ||
      failed ||
      loading ||
      !visible ||
      !placed ||
      initial !== version ||
      JSON.stringify(placement(slot, visible)) !== last
    );
  }
  async function land(quote: string, picture: boolean) {
    if (!ready || disposed || !show) return;
    const initial = version;
    sharing = true;
    try {
      await show(async (allowance) => {
        const image = picture
          ? await control({ action: "take", limit: allowance("", quote) })
          : "";
        await request({ action: "check" });
        if (changed(initial)) throw Error("The page changed. Select it again.");
        return quote
          ? image
            ? { quote, image }
            : { quote }
          : { path: "", image };
      });
      note();
    } catch (error) {
      if (!disposed && !failed)
        note(error instanceof Error ? error.message : String(error));
    } finally {
      sharing = false;
    }
  }
  export function navigate(command: PreviewEvent) {
    if (disposed || !mounted || sharing || failed) return false;
    void leave();
    waitForPage();
    note();
    void control(command).catch(fail);
    return true;
  }
  export async function share(quote = false) {
    if (pointing) {
      // Quote again stops pointing; Show Kejtu stops it and shows the view.
      await leave();
      if (quote) return;
    }
    if (!ready || disposed || !show) return;
    const initial = version;
    let unselected = false;
    sharing = true;
    try {
      await show(async (allowance) => {
        const path = browserUrl ? "" : (link?.path.split("/").pop() ?? file);
        const value = await control(
          quote
            ? { action: "quote" }
            : { action: "capture", limit: allowance(path) },
        );
        unselected = quote && !value.trim();
        if (unselected) throw Error("Nothing is selected.");
        await request({ action: "check" });
        if (changed(initial)) throw Error("The page changed. Select it again.");
        return quote ? { quote: value } : { path, image: value };
      });
      note();
    } catch (error) {
      if (!disposed && !failed && !unselected)
        note(error instanceof Error ? error.message : String(error));
    } finally {
      sharing = false;
    }
    if (!unselected || disposed || failed || changed(initial)) return;
    try {
      await control({ action: "point" });
      note();
      point(true);
    } catch (error) {
      if (!disposed && !failed)
        note(error instanceof Error ? error.message : String(error));
    }
  }
  type Event =
    | { kind: "find" | "escape" | "failed" | "loading" | "unpointed" }
    | { kind: "picked"; quote: string; picture: boolean }
    | { kind: "blocked"; what: string; url: string | null }
    | { kind: "zoom"; level: number }
    | {
        kind: "location";
        url: string;
        loading: boolean;
        back: boolean;
        forward: boolean;
      };
  async function attach() {
    const ticket = await request(
      browserUrl
        ? { action: "mount", url: browserUrl }
        : {
            action: "mount",
            ...(link ? { version_id: link.version } : { sha256 }),
            width: Math.max(1, Math.min(2048, slot.clientWidth)),
            height: Math.max(1, Math.min(2048, slot.clientHeight)),
            theme: matchMedia("(prefers-color-scheme: dark)").matches
              ? "dark"
              : "light",
            motion: matchMedia("(prefers-reduced-motion: reduce)").matches
              ? "reduce"
              : "no-preference",
          },
    );
    if (disposed || failed) return;
    const events = new Channel<Event>();
    events.onmessage = (event) => {
      if (disposed || failed) return;
      if (event.kind === "failed")
        // A refusal already said why this load ended; it keeps its words.
        return fail(
          refused && message
            ? new Refused(message)
            : Error(
                "This page could not be displayed. Check the address or reload.",
              ),
        );
      if (event.kind === "loading") {
        // A new load: what was said about the last one no longer applies.
        refused = false;
        note();
        return waitForPage();
      }
      if (event.kind === "escape" && visible) {
        if (finding) return dismissFind();
        const field = slot
          .closest("section.source-pane")
          ?.querySelector<HTMLElement>("[data-preview-mode]");
        field?.focus();
        if (field instanceof HTMLInputElement) field.select();
      }
      if (event.kind === "unpointed") point(false);
      if (event.kind === "picked") {
        point(false);
        void land(event.quote, event.picture);
      }
      if (event.kind === "find") void startFind();
      if (event.kind === "zoom" && browserUrl) storeZoom(event.level);
      if (event.kind === "blocked") {
        // A form was never sent: the way on is this page in the reader's
        // own browser. A link or file names its own address.
        const url = event.what === "form" ? here : (event.url ?? "");
        refused = true;
        note(refusal(event.what), browserUrl && webUrl(url) ? url : "");
      }
      if (event.kind === "location") {
        if (event.url) here = event.url;
        loading = event.loading;
        if (!loading) clearTimeout(timeout);
        version++;
        if (event.url)
          onLocation(
            {
              ...event,
              path: "",
              width: slot.clientWidth,
              height: slot.clientHeight,
            },
            !loading,
          );
      }
    };
    const grant = browserUrl
      ? { kind: "network", url: browserUrl, ...ticket }
      : { kind: "offline", ...bound, ...ticket };
    await invoke("page_mount", { id, grant, events });
    if (!disposed && !failed) {
      mounted = true;
      schedule();
      const zoom = browserUrl ? storedZoom() : 1;
      if (zoom !== 1)
        void control({ action: "zoom", level: zoom }).catch(() => {});
    }
  }
  onMount(() => {
    const move = () => schedule();
    // ResizeObserver already runs after layout and before paint. Waiting
    // another frame here makes GTK trail the divider throughout a drag.
    const resize = new ResizeObserver(updatePlacement);
    resize.observe(slot);
    const overlay = new MutationObserver(move);
    overlay.observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["open", "hidden", "aria-modal", "inert", "class"],
    });
    window.addEventListener("resize", move);
    document.addEventListener("scroll", move, true);
    document.addEventListener("visibilitychange", move);
    document.addEventListener("transitionend", move, true);
    document.addEventListener("toggle", move, true);
    waitForPage();
    attaching = attach();
    void attaching.catch(fail);
    // Revocation/version heartbeat only: no screenshots or page contents.
    const heartbeat = setInterval(check, 1500);
    return () => {
      disposed = true;
      point(false);
      onReady(false);
      clearTimeout(timeout);
      clearInterval(heartbeat);
      cancelAnimationFrame(scheduled);
      resize.disconnect();
      overlay.disconnect();
      window.removeEventListener("resize", move);
      document.removeEventListener("scroll", move, true);
      document.removeEventListener("visibilitychange", move);
      document.removeEventListener("transitionend", move, true);
      document.removeEventListener("toggle", move, true);
      void close();
    };
  });
</script>

<svelte:window
  on:keydown={(event) => {
    if (!pointing || event.key !== "Escape") return;
    event.stopPropagation();
    void leave();
  }}
/>

<div class="native-page">
  {#if finding}
    <div class="document-toolbar page-toolbar">
      <input
        bind:this={field}
        aria-label="Find on page"
        placeholder="Find on page"
        bind:value={search}
        maxlength="240"
        on:input={() => void tick().then(() => find("find"))}
        on:keydown={(e) => {
          e.stopPropagation();
          if (e.key === "Escape") dismissFind();
          if (e.key === "Enter" && search)
            find(e.shiftKey ? "previous" : "next");
        }}
      />
      <button
        type="button"
        disabled={!search}
        aria-label="Previous match"
        on:click={() => find("previous")}>↑</button
      >
      <button
        type="button"
        disabled={!search}
        aria-label="Next match"
        on:click={() => find("next")}>↓</button
      >
      <button type="button" on:click={dismissFind}>Done</button>
    </div>
  {/if}
  {#if message}
    <div class="notice" role="alert">
      <span>{message}</span>
      {#if !failed}
        <span class="choices">
          {#if outside}<button
              type="button"
              title={outside}
              on:click={() => {
                const url = outside;
                note();
                void openWebLink(url).catch(() => {});
              }}>Open {browserSite(outside)} in your browser</button
            >{/if}
          <button type="button" on:click={() => note()}>Dismiss</button>
        </span>
      {/if}
    </div>
  {/if}
  <div class="slot" bind:this={slot}>
    {#if loading && !failed}<span role="status">Opening page…</span>{/if}
  </div>
</div>

<style>
  .native-page {
    height: 100%;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .slot {
    flex: 1;
    min-height: 0;
    display: grid;
    place-items: center;
  }
  .notice,
  .slot {
    color: var(--ke-text-secondary);
    font: 12px/1.5 var(--ke-font-ui);
  }
  .notice {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 10px;
    padding: 4px 10px;
  }
  .choices {
    display: flex;
    margin-left: auto;
    white-space: nowrap;
  }
  input {
    min-width: 0;
    flex: 1;
    color: var(--ke-text-primary);
    background: var(--ke-surface-raised);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    padding: 5px 8px;
    font: 12px var(--ke-font-ui);
  }
</style>
