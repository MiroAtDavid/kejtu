<script lang="ts">
  import { getContext, onMount, onDestroy, tick } from "svelte";
  import { readable } from "svelte/store";
  import { PICTURE_CHAT, type PictureChat } from "./chat-pictures";
  import { invoke } from "@tauri-apps/api/core";
  import { byDay, madeAt } from "./gallery-days";
  import { identity, request } from "$lib/api/client";
  import type { Picture, PictureSettings } from "$lib/api/wire.generated";
  import "$lib/design/collection.css";
  import { pageScroller, toPageTop } from "$lib/design/collection";
  import { detailPageFade } from "$lib/design/page-fade";
  import Icon from "$lib/design/Icon.svelte";
  import ImageViewer from "../chat/ImageViewer.svelte";
  import KejtuMark from "$lib/design/KejtuMark.svelte";
  import LargePicture from "./LargePicture.svelte";
  import { land, lift } from "./picture-motion";
  import PictureLight from "./PictureLight.svelte";
  import Preview from "./Preview.svelte";
  import Versions from "./Versions.svelte";
  import {
    description,
    message,
    modelName,
    original,
    pixels,
    price,
    providerNames,
    ready,
    relatives,
    saveOriginal,
    shape,
    updated,
  } from "./pictures";

  export let active = true;
  export let conversation = "";
  export let onDiscuss: (item: Picture) => void;
  export let onApproved: (item: Picture) => void;
  export let entry = { id: "" };
  export let dirty = false;
  export let onSettings: () => void;
  export let onConversation: (id: string) => void;
  let root: HTMLElement;
  let mounted = false,
    wasActive = false;
  let lastEntry: typeof entry | null = null;
  let settingsRead = 0;
  let checking = false;
  let settings: PictureSettings | null = null;
  let selected: Picture | null = null;
  let items: Picture[] = [];
  let before: string | null = null;
  let prompt = "",
    query = "",
    notice = "",
    error = "";
  let page: "grid" | "detail" | "create" = "grid";
  let editing = false,
    zoom = false,
    removing = false,
    busy = false,
    loading = true;
  let sequence = 0;
  let poll: ReturnType<typeof setTimeout>;
  let searchTimer: ReturnType<typeof setTimeout>;
  let editor: HTMLTextAreaElement;
  let lit = "";
  const facts = (...parts: (string | false)[]) =>
    parts.filter(Boolean).join(" · ");
  // The picture that is large in the chat is marked in the collection.
  const chat = getContext<PictureChat | undefined>(PICTURE_CHAT);
  const enlarged = chat?.viewer ?? readable(null);
  const seen = chat?.seen ?? readable<ReadonlyMap<string, Picture>>(new Map());

  // A finished picture is shown, not filed: the picture, its words, and
  // everything else behind the dots.
  $: showing =
    page === "detail" && selected?.status === "ready" && !editing
      ? selected
      : null;
  let large: LargePicture | undefined;
  let largeError = "";
  let menu = false,
    whole = false;
  let more: HTMLDivElement, dots: HTMLButtonElement;
  const read = new Map<string, Picture>();
  let family: Picture[] = [];
  $: if (showing) void relate(showing, items, $seen);
  async function relate(
    item: Picture,
    listed: Picture[],
    known: ReadonlyMap<string, Picture>,
  ) {
    const found = await relatives(
      item,
      new Map([...known, ...listed.map((p) => [p.id, p] as const)]),
      read,
    );
    if (selected?.id === item.id) family = found;
  }

  // Back on the wall it is as it was left, at the same place. It is only read
  // again when something was made or removed meanwhile.
  let stale = true,
    wallTop = 0;
  let quietly = false;
  function openTile(item: Picture, tile: Element) {
    if (item.status !== "ready") return void focusPicture(item.id);
    reset();
    wallTop = pageScroller(root)?.scrollTop ?? 0;
    quietly = lift(item.id, tile);
    present(item);
  }
  async function back() {
    const item = showing;
    if (!item || stale || !items.some((p) => p.id === item.id))
      return void grid();
    quietly = !!large?.leave();
    reset();
    selected = null;
    page = "grid";
    if (items.some((p) => p.status === "running"))
      poll = setTimeout(refreshActive, 1800);
    await tick();
    pageScroller(root)?.scrollTo?.({ top: wallTop });
    void land(
      item.id,
      root.querySelector<HTMLElement>(`[data-picture="${item.id}"]`),
    );
  }
  function follow(event: { id: string; picture: Picture | null }) {
    const known = items.findIndex((p) => p.id === event.id);
    if (!event.picture) items = items.filter((p) => p.id !== event.id);
    else if (known < 0) stale = true;
    else if (items[known].status !== event.picture.status)
      items[known] = event.picture;
  }
  $: if ($updated) follow($updated);
  function pick(run: () => void) {
    menu = false;
    run();
  }
  $: drafting = page === "create" || editing || selected?.status === "draft";
  $: sameModel =
    selected?.status !== "draft" ||
    (selected.model === settings?.model &&
      selected.provider === settings?.provider);
  $: enabled = ready(settings) && sameModel;
  $: dirty =
    !!prompt.trim() &&
    (page === "create" ||
      editing ||
      (selected?.status === "draft" && prompt !== selected.prompt));
  let discard: (() => void) | null = null;
  function leave(action: () => void) {
    if (busy || zoom) return;
    if (dirty) {
      discard = action;
      return;
    }
    action();
  }
  function reset() {
    sequence++;
    clearTimeout(poll);
    clearTimeout(searchTimer);
    error = notice = prompt = "";
    discard = null;
    removing = editing = zoom = menu = whole = false;
  }
  function present(p: Picture) {
    if (selected?.id !== p.id) lit = "";
    selected = p;
    page = "detail";
    if (p.status === "draft") prompt = p.prompt;
    if (p.status === "running")
      poll = setTimeout(() => void focusPicture(p.id, true), 1500);
  }
  async function focusPicture(id: string, refresh = false) {
    reset();
    const token = sequence;
    if (!refresh) {
      // A retained page may still show another picture's actions.
      selected = null;
      page = "detail";
      loading = true;
    }
    try {
      const p = await request("pictures.get", { identity: id });
      if (token !== sequence) return;
      present(p);
      updated.set({ id, picture: p });
    } catch (e) {
      if (token === sequence) error = message(e);
    } finally {
      if (token === sequence) loading = false;
    }
  }
  async function grid(append = false) {
    reset();
    selected = null;
    page = "grid";
    const token = sequence;
    loading = true;
    try {
      const result = await request("pictures.list", {
        ...(append && before ? { before } : {}),
        query,
      });
      if (token !== sequence) return;
      items = append ? [...items, ...result.items] : result.items;
      stale = false;
      before = result.before;
      if (items.some((p) => p.status === "running"))
        poll = setTimeout(refreshActive, 1800);
    } catch (e) {
      if (token === sequence) error = message(e);
    } finally {
      if (token === sequence) loading = false;
    }
  }
  async function refreshActive() {
    const token = sequence;
    const job = items.find((p) => p.status === "running");
    if (!job || page !== "grid") return;
    try {
      const p = await request("pictures.get", { identity: job.id });
      if (token !== sequence) return;
      items = items.map((old) => (old.id === p.id ? p : old));
      updated.set({ id: p.id, picture: p });
      if (p.status === "running") poll = setTimeout(refreshActive, 1800);
    } catch (e) {
      if (token === sequence) error = message(e);
    }
  }
  function search() {
    clearTimeout(searchTimer);
    clearTimeout(poll);
    sequence++;
    searchTimer = setTimeout(() => void grid(), 250);
  }
  async function compose(edit = false) {
    reset();
    loading = false;
    if (edit) editing = true;
    else {
      page = "create";
      selected = null;
    }
    await tick();
    if (active) editor?.focus();
  }
  async function act(run: () => Promise<void>) {
    if (busy) return;
    busy = true;
    notice = error = "";
    clearTimeout(poll);
    try {
      await run();
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }
  function generate() {
    if (!settings || checking || !enabled || !prompt.trim()) return;
    const args = { prompt, revision: settings.revision };
    const mutation = selected?.status === "draft" ? selected.id : identity();
    void act(async () => {
      let p: Picture;
      try {
        p =
          selected?.status === "draft"
            ? await request("pictures.approve", {
                ...args,
                identity: selected.id,
              })
            : await request("pictures.create", {
                ...args,
                mutation_key: mutation,
                ...(editing && selected ? { parent_id: selected.id } : {}),
              });
      } catch (err) {
        // Lost native responses do not authorize a second paid request.
        const recorded = await request("pictures.get", {
          identity: mutation,
        }).catch(() => null);
        if (!recorded || recorded.status === "draft") throw err;
        p = recorded;
      }
      reset();
      present(p);
      onApproved(p);
      updated.set({ id: p.id, picture: p });
    });
  }
  function stop(id: string) {
    void act(async () => {
      const p = await request("pictures.stop", { identity: id });
      reset();
      present(p);
      updated.set({ id, picture: p });
    });
  }
  function remove(id: string) {
    void act(async () => {
      await request("pictures.delete", { identity: id });
      updated.set({ id, picture: null });
      await grid();
    });
  }
  function exportOriginal(p: Picture, copy = false) {
    void act(async () => {
      if (copy) {
        await invoke("write_clipboard_picture", { data: await pixels(p) });
        notice = "Picture copied.";
      } else if (await saveOriginal(p)) notice = "Original saved.";
    });
  }
  async function loadSettings() {
    const read = ++settingsRead;
    checking = true;
    try {
      const current = await request("pictures.settings", {});
      if (read === settingsRead) settings = current;
    } catch (e) {
      if (read === settingsRead) {
        settings = null;
        error = message(e);
      }
    } finally {
      if (read === settingsRead) checking = false;
    }
  }

  // The plus menu opens the collection. A chat card opens one picture.
  // Switching away or checking settings must never erase unsent instructions.
  function visit(id: string) {
    if (id) {
      if (selected?.id !== id || !dirty) leave(() => void focusPicture(id));
    } else if (!dirty) void grid();
  }
  $: if (mounted && active && !busy && (!wasActive || entry !== lastEntry)) {
    wasActive = true;
    if (entry !== lastEntry) {
      lastEntry = entry;
      visit(entry.id);
    }
    void loadSettings();
  } else if (!active && wasActive) {
    wasActive = false;
    discard = null;
    removing = zoom = menu = false;
  }
  $: destination = editing ? "edit" : (selected?.id ?? page);
  let shown = "grid";
  $: if (active && shown !== destination) {
    shown = destination;
    // On the way back the wall returns to its own place.
    if (destination !== "grid" || !quietly)
      void tick().then(() => {
        if (active) toPageTop(root);
      });
  }
  // The page fades in, unless a picture is already moving into place.
  let entering: string | null = null;
  $: enter(active, destination);
  function enter(on: boolean, next: string) {
    if (!on) entering = null;
    else if (!quietly) entering = next;
    quietly = false;
  }
  onMount(() => {
    mounted = true;
  });
  onDestroy(() => {
    sequence++;
    settingsRead++;
    clearTimeout(poll);
    clearTimeout(searchTimer);
  });
</script>

<svelte:window
  on:pointerdown={(e) => {
    if (menu && !more?.contains(e.target as Node)) menu = false;
  }}
  on:keydown|capture={(e) => {
    if (menu && active && e.key === "Escape") {
      e.preventDefault();
      menu = false;
      dots?.focus({ preventScroll: true });
    }
  }}
/>
<section
  class="gallery collection-page"
  aria-label="Gallery"
  use:detailPageFade={entering}
  bind:this={root}
>
  {#if page === "grid"}
    <!-- The tab already says Gallery. The heading stays for screen readers. -->
    <h2 class="heading">Gallery</h2>
    <div class="top">
      <input
        type="search"
        aria-label="Search Gallery"
        placeholder="Search"
        bind:value={query}
        on:input={search}
        maxlength="120"
      />
      <button
        class="quiet"
        disabled={busy || !settings}
        on:click={() => compose()}>New picture</button
      >
      <button
        class="quiet square"
        disabled={busy}
        aria-label="Image settings"
        title="Image settings"
        on:click={onSettings}><Icon name="settings" size={15} /></button
      >
    </div>
  {:else}
    <button
      class="cp-back"
      disabled={busy}
      on:click={() => leave(() => void back())}
    >
      <Icon name="left" size={13} />Gallery
    </button>
  {/if}
  <div class="body">
    {#if discard}
      <div class="notice">
        Discard unsent changes?
        <button
          on:click={() => {
            const go = discard;
            discard = null;
            go?.();
          }}>Discard</button
        >
        <button on:click={() => (discard = null)}>Keep writing</button>
      </div>
    {/if}
    {#if page === "grid"}
      {#if settings && !ready(settings) && items.length}
        <p class="off">
          {settings.mode === "off"
            ? "Image generation is off."
            : "Connect " + providerNames[settings.provider] + " to make more."}
        </p>
      {/if}
      {#if !items.length && !loading && !error}
        <div class="empty">
          <h3>
            {query ? "No matching pictures" : "Your pictures will appear here"}
          </h3>
          <p>
            {query
              ? "Try another word or date."
              : ready(settings)
                ? "Make a picture here or ask in a chat. Edits keep the original."
                : "Choose an image model to make and edit pictures. Your conversation model stays the same."}
          </p>
          {#if !query && !ready(settings)}<button
              class="cp-action primary"
              on:click={onSettings}>Choose image model</button
            >{/if}
        </div>
      {:else}
        {#each byDay(items) as day (day.name)}
          <section class="day">
            <h3>{day.name}</h3>
            <div class="wall">
              {#each day.items as item (item.id)}
                <button
                  class="tile"
                  class:unfinished={item.status !== "ready"}
                  class:current={$enlarged?.id === item.id}
                  style:--shape={item.status === "ready" ? shape(item) : 1}
                  data-picture={item.id}
                  aria-label={item.status === "ready"
                    ? item.prompt
                    : description(item) + ": " + item.prompt}
                  title={item.prompt}
                  on:click={(e) => openTile(item, e.currentTarget)}
                  disabled={busy}
                >
                  {#key item.status}
                    {#if item.status === "ready"}<Preview picture={item} />
                    {:else if item.status === "running"}
                      <KejtuMark state="writing" size={44} />
                    {:else}
                      <span class="said">{item.prompt}</span>
                      <small
                        >{item.status === "draft"
                          ? "Review"
                          : description(item)}</small
                      >
                    {/if}
                  {/key}
                </button>
              {/each}
            </div>
          </section>
        {/each}
        {#if before}<button
            class="quiet"
            disabled={loading}
            on:click={() => grid(true)}>Show earlier pictures</button
          >{/if}
      {/if}
    {:else if showing}
      {@const p = showing}
      <div
        class="shown"
        class:family={family.length > 1 || !!p.parent_id}
        style:--shape={shape(p)}
      >
        <LargePicture
          picture={p}
          glow="page"
          bind:error={largeError}
          bind:this={large}
          onBack={() => !busy && void back()}
        />
        <div class="label">
          {#if family.length > 1}<Versions
              row
              {family}
              current={p.id}
              onPick={(item) => {
                if (!busy) {
                  reset();
                  present(item);
                }
              }}
            />{/if}
          <div class="about">
            <button
              type="button"
              class="title"
              class:whole
              aria-expanded={whole}
              title={whole ? undefined : "Show all of it"}
              on:click={() => (whole = !whole)}>{p.prompt}</button
            >
            <small>{madeAt(p)}</small>
          </div>
          <div class="acts" bind:this={more}>
            <button
              type="button"
              class="save"
              disabled={busy}
              aria-label="Save original"
              on:click={() => exportOriginal(p)}>Save</button
            >
            <button
              type="button"
              class="dots"
              class:on={menu}
              aria-label="More for this picture"
              aria-expanded={menu}
              bind:this={dots}
              on:click={() => (menu = !menu)}>•••</button
            >
            {#if menu}
              <div class="menu" role="group" aria-label="More for this picture">
                <button
                  disabled={busy}
                  on:click={() => pick(() => compose(true))}>Edit a copy</button
                >
                {#if !p.conversation_id || p.conversation_id === conversation}
                  <button
                    disabled={busy}
                    on:click={() => pick(() => onDiscuss(p))}
                    >Discuss in chat</button
                  >
                {/if}
                <button
                  disabled={busy}
                  on:click={() => pick(() => exportOriginal(p, true))}
                  >Copy picture</button
                >
                <button on:click={() => pick(() => (zoom = true))}
                  >View full size</button
                >
                {#if p.conversation_id}
                  <button
                    disabled={busy}
                    on:click={() =>
                      pick(() => onConversation(p.conversation_id!))}
                    >Open conversation</button
                  >
                {/if}
                <button
                  disabled={busy}
                  on:click={() => pick(() => (removing = true))}>Remove</button
                >
                <p
                  title={p.model +
                    (p.cost === null ? "" : " · Reported cost $" + p.cost)}
                >
                  {facts(
                    modelName(p.model),
                    p.cost !== null && price(p.cost),
                  )}<br />{facts(
                    !!p.width && !!p.height && p.width + " × " + p.height,
                    !!p.bytes &&
                      (p.mime === "image/jpeg" ? "JPEG" : "PNG") +
                        " · " +
                        (p.bytes / 1048576).toFixed(1) +
                        " MB",
                  )}
                </p>
              </div>
            {/if}
          </div>
          {#if removing}
            <div class="removing">
              <p>
                Remove this picture from Gallery and chat? Other versions stay.
              </p>
              <div class="actions">
                <button
                  class="danger"
                  disabled={busy}
                  on:click={() => remove(p.id)}>Remove permanently</button
                >
                <button on:click={() => (removing = false)}>Keep</button>
              </div>
            </div>
          {/if}
        </div>
      </div>
      {#if largeError}<p role="alert">{largeError}</p>{/if}
    {:else if selected || page === "create"}
      <div
        class="picture-detail"
        class:solo={!selected ||
          (selected.status === "draft" && !selected.parent_id)}
      >
        {#if selected && (selected.status !== "draft" || selected.parent_id)}
          {@const p = selected}
          <div class="stage">
            {#key p.id + p.status}
              {#if p.status === "ready"}
                <div class="art" style:--shape={shape(p)}>
                  <PictureLight src={lit} />
                  <Preview picture={p} onShown={(src) => (lit = src)} />
                </div>
              {:else if p.parent_id && p.status === "draft"}
                {#await request( "pictures.get", { identity: p.parent_id } ) then parent}
                  <div class="art" style:--shape={shape(parent)}>
                    <PictureLight src={lit} />
                    <Preview picture={parent} onShown={(src) => (lit = src)} />
                  </div>
                {:catch}<p>Original unavailable</p>{/await}
              {:else if p.status === "running"}
                <KejtuMark state="writing" size={56} />
              {:else}<p>{description(p)}</p>{/if}
            {/key}
          </div>
        {/if}
        <section class="instructions">
          {#if selected?.status !== "ready" || editing}
            <h3>
              {editing
                ? "Edit a copy"
                : selected
                  ? description(selected)
                  : "New picture"}
            </h3>
          {/if}
          {#if selected}
            {@const p = selected}
            {#if p.status !== "draft"}
              <p class="prompt">{p.prompt}</p>
              <p class="info">
                <span
                  title={p.model +
                    (p.cost === null ? "" : " · Reported cost $" + p.cost)}
                  >{facts(
                    modelName(p.model),
                    providerNames[p.provider],
                    p.cost !== null && price(p.cost),
                  )}</span
                ><br />{facts(
                  new Date(p.created_at).toLocaleString(undefined, {
                    dateStyle: "medium",
                    timeStyle: "short",
                  }),
                  !!p.width && !!p.height && p.width + " × " + p.height,
                  !!p.bytes &&
                    (p.mime === "image/jpeg" ? "JPEG" : "PNG") +
                      " · " +
                      (p.bytes / 1048576).toFixed(1) +
                      " MB",
                )}
              </p>
            {/if}
            {#if p.status === "running"}
              <p>
                Generation continues when you leave Gallery. Keep Kejtu open.
              </p>
              <button disabled={busy} on:click={() => stop(p.id)}
                >Stop locally</button
              >
            {:else if p.error}<p role="alert">{p.error}</p>{/if}
            {#if !editing}
              <div class="links">
                {#if p.parent_id}<button
                    class="plain"
                    disabled={busy}
                    on:click={() =>
                      leave(() => void focusPicture(p.parent_id!))}
                    >View previous version</button
                  >{/if}
                {#if p.conversation_id}<button
                    class="plain"
                    disabled={busy}
                    on:click={() => onConversation(p.conversation_id!)}
                    >Open conversation</button
                  >{/if}
              </div>
            {/if}
          {/if}
          {#if drafting && settings}
            {#if enabled}
              <label
                >{editing ? "What should change?" : "Picture instructions"}
                <textarea
                  rows="6"
                  bind:this={editor}
                  bind:value={prompt}
                  placeholder={editing
                    ? "Keep the composition and change…"
                    : "Describe your picture…"}
                  disabled={busy}
                ></textarea>
              </label>
              <p class="info" title={settings.model}>
                {modelName(settings.model)} · {providerNames[settings.provider]}
              </p>
              <p>
                Generate sends these instructions{editing || selected?.parent_id
                  ? " and the original picture"
                  : ""} to {providerNames[settings.provider]}. Charges may
                apply.
              </p>
              <div class="actions">
                <button
                  class="cp-action primary"
                  disabled={busy ||
                    checking ||
                    !prompt.trim() ||
                    new TextEncoder().encode(prompt).length > 8192}
                  on:click={generate}>Generate</button
                >
                {#if editing}<button
                    disabled={busy}
                    on:click={() => leave(reset)}>Cancel edit</button
                  >{/if}
              </div>
              {#if new TextEncoder().encode(prompt).length > 8192}<small
                  >Shorten the instructions to 8,192 bytes.</small
                >{/if}
            {:else}
              <p>
                {sameModel
                  ? "Choose an image provider and turn on picture requests."
                  : "This draft uses " +
                    selected?.model +
                    ". Restore that image model or create a new request."}
              </p>
              <button on:click={onSettings}>Image settings</button>
            {/if}
          {/if}
          {#if selected && selected.status !== "running" && !editing}
            {@const id = selected.id}
            {#if removing}
              <p>
                Remove this {selected.status === "draft" ? "draft" : "picture"} from
                Gallery and chat? Other versions stay.
              </p>
              <div class="actions">
                <button
                  class="danger"
                  disabled={busy}
                  on:click={() => remove(id)}>Remove permanently</button
                >
                <button on:click={() => (removing = false)}>Keep</button>
              </div>
            {:else}
              <button
                class="plain remove"
                disabled={busy}
                on:click={() => (removing = true)}
                >{selected.status === "draft"
                  ? "Discard request"
                  : "Remove"}</button
              >
            {/if}
          {/if}
        </section>
      </div>
    {/if}
    {#if loading}<p class="cp-late" role="status">Loading…</p>{/if}
    {#if notice}<p role="status">{notice}</p>{/if}
    {#if error}<p role="alert">{error}</p>{/if}
  </div>
</section>
{#if zoom && selected}
  <ImageViewer
    images={[{ id: selected.id, caption: selected.prompt }]}
    load={() => original(selected!)}
    onClose={() => (zoom = false)}
  />
{/if}

<style>
  .body {
    margin-top: 20px;
  }
  .actions,
  .notice {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  h3 {
    margin: 0 0 5px;
    font-size: var(--ke-text-xl);
    font-weight: 550;
    letter-spacing: -0.02em;
  }
  button.plain {
    background: transparent;
    border-color: transparent;
    padding: 6px 8px;
    color: var(--ke-text-secondary);
  }
  button.plain:hover {
    background: var(--ke-control-bg-hover);
    color: var(--ke-text-primary);
  }
  button.danger {
    background: var(--ke-danger);
    color: var(--ke-surface);
  }
  button.remove {
    margin: 14px 0 0 -6px;
    padding: 3px 6px;
    font-size: var(--ke-text-xs);
  }
  .links {
    display: flex;
    flex-wrap: wrap;
    margin: 12px 0 0 -6px;
    gap: 3px;
  }
  .links button {
    font-size: var(--ke-text-xs);
    padding: 3px 6px;
  }
  .heading {
    position: absolute;
    width: 1px;
    height: 1px;
    margin: -1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  .top {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .top input {
    flex: 1 1 auto;
    min-width: 0;
    height: 32px;
    margin-right: 6px;
    padding: 0 12px;
    border: 0;
    border-radius: var(--ke-radius-md);
    background: var(--ke-soft-fill);
    color: var(--ke-text-primary);
    font-size: var(--ke-text-xs);
  }
  .top input::placeholder {
    color: var(--ke-text-tertiary);
  }
  button.quiet {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    background: transparent;
    font-size: var(--ke-text-xs);
  }
  button.quiet:hover:not(:disabled) {
    background: var(--ke-soft-fill);
  }
  button.square {
    width: 32px;
    padding: 0;
  }
  .off {
    margin: 0 0 14px;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
  }
  textarea {
    width: 100%;
    margin-top: 8px;
    resize: vertical;
    min-height: 104px;
    max-height: 40vh;
    line-height: 1.5;
  }
  .day {
    margin-bottom: 22px;
  }
  .day h3 {
    margin: 0 0 9px;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    font-weight: 500;
    letter-spacing: 0;
  }
  /* Every picture keeps its shape. A tile grows by its own proportion, so
     the tiles of one row share a height; the last row stays at its size. */
  .wall {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .wall::after {
    content: "";
    flex: 1000 0 0;
  }
  .tile {
    /* The rows grow with the panel. */
    --row: clamp(116px, 23cqw, 230px);
    display: block;
    flex: var(--shape) 1 calc(var(--row) * var(--shape));
    min-width: 0;
    max-width: min(100%, var(--row) * 1.5 * var(--shape));
    padding: 0;
    aspect-ratio: var(--shape);
    overflow: hidden;
    border: 0;
    border-radius: 9px;
    background: transparent;
    text-align: left;
  }
  .tile:hover:not(:disabled) {
    background: transparent;
    filter: brightness(1.07);
  }
  .tile.current {
    box-shadow:
      0 0 0 2px var(--ke-surface),
      0 0 0 3.5px var(--ke-text-secondary);
  }
  .tile.unfinished {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: space-between;
    padding: 13px;
    background: var(--ke-soft-fill);
  }
  .tile.unfinished:has(:global(.kejtu-mark)) {
    align-items: center;
    justify-content: center;
  }
  .said {
    display: -webkit-box;
    overflow: hidden;
    overflow-wrap: anywhere;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 4;
    line-clamp: 4;
    color: var(--ke-text-primary);
    font-size: var(--ke-text-xs);
    line-height: 1.5;
  }
  small,
  .info {
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    font-weight: 400;
    line-height: 1.6;
  }
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    min-height: min(52vh, 480px);
    gap: 12px;
    margin: 28px auto;
    max-width: 360px;
    color: var(--ke-text-secondary);
  }
  .empty h3 {
    color: var(--ke-text-primary);
  }
  .empty p {
    margin: 0 0 8px;
  }
  .gallery.collection-page {
    max-width: 1200px;
  }
  /* One picture as large as the panel allows, its words in line with it. */
  .shown {
    --room-width: 100%;
    --below: 262px;
    --room-height: max(240px, 100vh - var(--below));
    --edge: calc(var(--room-height) * var(--shape));
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 18px;
  }
  .shown.family {
    --below: 330px;
  }
  .label {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: minmax(0, 640px) auto;
    justify-content: space-between;
    align-items: start;
    gap: 14px 30px;
    width: min(100%, max(340px, var(--edge)));
    animation: with-picture var(--ke-motion-slow) var(--ke-motion-ease);
  }
  @keyframes with-picture {
    from {
      opacity: 0;
    }
  }
  .label > :global(.versions),
  .removing {
    grid-column: 1 / -1;
  }
  .about {
    min-width: 0;
  }
  button.title {
    display: -webkit-box;
    width: 100%;
    min-height: 0;
    padding: 0;
    overflow: hidden;
    overflow-wrap: anywhere;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: none;
    color: var(--ke-text-primary);
    font-size: 14px;
    font-weight: 400;
    line-height: 1.55;
    text-align: left;
    white-space: normal;
    cursor: pointer;
  }
  button.title:hover {
    background: none;
  }
  button.title.whole {
    display: block;
    max-height: 32vh;
    overflow-y: auto;
    white-space: pre-wrap;
    cursor: text;
    user-select: text;
  }
  .about small {
    display: block;
    margin-top: 5px;
    font-size: 11.5px;
  }
  .acts {
    position: relative;
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .acts .save {
    height: 32px;
    padding: 0 13px;
    border: 0;
    background: var(--ke-surface-inset);
    font-weight: 500;
  }
  .acts .save:hover:not(:disabled) {
    background: var(--ke-control-bg-hover);
  }
  .acts .dots {
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    padding: 0;
    border: 0;
    background: none;
    color: var(--ke-text-secondary);
  }
  .acts .dots:hover,
  .acts .dots.on {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .menu {
    position: absolute;
    right: 0;
    bottom: calc(100% + 6px);
    z-index: 9;
    width: 210px;
    padding: 0.35rem;
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-md);
    background: var(--ke-surface-raised);
    box-shadow: var(--ke-overlay-shadow);
    transform-origin: bottom right;
    animation: ke-menu-in var(--ke-motion-base) var(--ke-motion-ease);
  }
  .menu button {
    display: block;
    width: 100%;
    padding: 0.45rem 0.6rem;
    border: 0;
    background: none;
    font-size: var(--ke-text-sm);
    text-align: left;
  }
  .menu button:hover:not(:disabled) {
    background: var(--ke-surface-inset);
  }
  .menu p {
    margin: 5px 0 0;
    padding: 8px 0.6rem 4px;
    border-top: 1px solid var(--ke-border);
    color: var(--ke-text-tertiary);
    font-size: 11.5px;
    line-height: 1.6;
  }
  .removing p {
    margin: 0 0 8px;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  .picture-detail {
    display: grid;
    grid-template-columns: minmax(0, 1.55fr) minmax(256px, 1fr);
    gap: 24px;
    align-items: start;
  }
  .picture-detail.solo {
    display: block;
    max-width: 550px;
    margin: 0 auto;
  }
  .stage {
    position: relative;
    display: grid;
    place-items: center;
    height: clamp(320px, 56vh, 580px);
    container-type: size;
    color: var(--ke-text-secondary);
  }
  .art {
    position: relative;
    width: min(100cqw, 100cqh * var(--shape));
    aspect-ratio: var(--shape);
    border-radius: var(--ke-radius-lg);
  }
  .instructions {
    min-width: 0;
    overflow-wrap: anywhere;
    padding-block: 12px;
  }
  .instructions p {
    line-height: 1.55;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  .instructions p.prompt {
    color: var(--ke-text-primary);
    white-space: pre-wrap;
    max-height: 28vh;
    overflow: auto;
  }
  .instructions label {
    display: block;
    margin: 20px 0 6px;
  }
  [role="alert"] {
    color: var(--ke-danger);
  }
  [role="status"] {
    color: var(--ke-text-secondary);
  }
  .notice {
    background: var(--ke-surface-raised);
    padding: 10px 12px;
    border-radius: var(--ke-radius-md);
    margin-bottom: 14px;
  }
  @container (max-width: 720px) {
    .picture-detail {
      grid-template-columns: 1fr;
      gap: 6px;
    }
    .stage {
      min-height: 230px;
      height: 38vh;
    }
  }
</style>
