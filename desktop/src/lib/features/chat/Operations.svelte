<script lang="ts">
  import { tick } from "svelte";
  import { getVersion } from "@tauri-apps/api/app";
  import Help from "../help/Help.svelte";
  import SourceLink from "./SourceLink.svelte";
  import type { HelpDestination } from "../help/guide";
  import type { Workspace } from "../workspace/workspace";
  import { choiceSelect } from "$lib/design/choice-select";
  import { pageFade } from "$lib/design/page-fade";
  import { navIndicator } from "$lib/design/nav-indicator";
  import Files from "../settings/Files.svelte";
  import "$lib/features/settings/settings.css";
  import ContextAccounting from "$lib/features/development/ContextAccounting.svelte";
  import Background from "$lib/features/background/Background.svelte";
  import PrivacyAccess from "$lib/features/settings/PrivacyAccess.svelte";
  import WebSettings from "$lib/features/web/WebSettings.svelte";
  import Models from "$lib/features/settings/Models.svelte";
  import Appearance from "$lib/features/settings/Appearance.svelte";
  import Execution from "$lib/features/settings/Execution.svelte";
  import type { Inspection, Profile } from "$lib/api/wire.generated";

  // Retain opened controllers so switching pages preserves drafts and pending recovery.
  export let stateId = "";
  export let active = true;
  export let personalTaskLock = false;
  export let workspace: Workspace | undefined = undefined;
  export let onOpenCalendar: () => void = () => {};
  export let showAppearance = 0;
  export let workspaceLocked = false;
  export let researchLock = false;
  export let backgroundLock = false;
  export let showAccess = 0;
  export let showHelp = 0;
  export let showModels = 0;
  export let offerPictures = false;
  export let showPictures = 0;
  export let showFiles = 0;
  export let canAskHelp = false;
  export let onAskHelp: (text: string) => void = () => {};
  export let selected = "";
  export let launchProfile: Profile | null = null;
  export let identityLine = "";
  export let capabilities = "";
  export let ownerBusy = false;
  export let reminderLock = false;
  export let peopleLock = false;
  export let accessLock = false;
  export let accessBusy = false;
  export let recoverAccess = false;
  export let webLock = false;
  export let webBusy = false;
  export let recoverWeb = false;
  export let modelsBusy = false;
  export let onModelsChanged: () => Promise<void> = async () => {};
  export let notebookLock = false;
  export let onNoteRemoved: () => void = () => {};
  export let showNotes = false;
  export let inspectTurnId = "";
  export let showInspection = 0;
  export let inspection: {
    items: Inspection[];
    next_cursor: string | null;
  } | null = null;
  export let onMoreInspect: () => void = () => {};
  /** Maintenance actions the journal keeps out of its topbar. */
  export let canRefresh = false;
  export let canEarlier = false;
  export let canInspect = false;
  export let onInspectLatest: () => void = () => {};
  export let earlierLoading = false;
  export let onRefresh: () => void = () => {};
  export let onEarlier: () => void = () => {};

  const sections = [
    { id: "appearance", label: "Appearance" },
    { id: "models", label: "Models" },
    { id: "web", label: "Web" },
    { id: "background", label: "Background work" },
    { id: "conversation", label: "This conversation" },
    { id: "access", label: "Privacy & access" },
    { id: "files", label: "Files" },
    { id: "help", label: "Help" },
    { id: "about", label: "About" },
  ] as const;
  type Panel = (typeof sections)[number]["id"];
  type Section = "notes" | "inspection" | "diagnostics";
  let panel: Panel = recoverWeb
    ? "web"
    : recoverAccess
      ? "access"
      : "appearance";
  let visited = new Set<Panel>([panel]);
  let scrollArea: HTMLDivElement;
  let viewedConversation = "";
  let target: Section | undefined;
  let notesSection: HTMLDivElement;
  // Both panels stay mounted after first visit. Drop the other panel's cached
  // note bodies on removal, then reload the notebook only when visible.
  let notebookStale = false;
  let preferenceVersion = 0;
  $: if (panel === "conversation") notebookStale = false;
  let inspectSection: HTMLElement;
  let diagnosticSection: HTMLElement;
  let pictureBusy = false,
    profileBusy = false,
    limitsBusy = false,
    filesBusy = false;
  // Profile and limit reads start together. Each editor releases only its own lock.
  $: modelsBusy = pictureBusy || profileBusy || limitsBusy || filesBusy;
  $: otherLocks =
    reminderLock ||
    notebookLock ||
    accessLock ||
    peopleLock ||
    modelsBusy ||
    researchLock ||
    backgroundLock ||
    personalTaskLock ||
    workspaceLocked;
  $: locked = otherLocks || webLock;
  $: pages = sections.filter((item) => item.id !== "conversation" || selected);

  // About reads the running program's own version the first time it is opened.
  const repository = "https://github.com/MiroAtDavid/kejtu";
  let version = "";
  let versionRead = false;
  function readVersion() {
    if (versionRead) return;
    versionRead = true;
    getVersion()
      .then((value) => (version = value))
      .catch(() => {});
  }

  function select(next: Panel, section?: Section) {
    if ((locked && next !== panel) || (next === "conversation" && !selected))
      return;
    visit(next, section);
  }

  function visit(next: Panel, section?: Section) {
    if (panel !== next && scrollArea) scrollArea.scrollTop = 0;
    visited.add(next);
    visited = visited;
    panel = next;
    target = section;
    if (next === "about") readVersion();
  }

  function helpDestination(destination: HelpDestination) {
    if (locked) return;
    if (destination === "calendar") onOpenCalendar();
    else if (destination === "diagnostics") select("help", "diagnostics");
    else select(destination);
  }

  $: if (showAppearance) select("appearance");
  $: if (showFiles) select("files");
  $: if (showHelp) select("help");
  $: if (showModels) select("models");
  $: if (showNotes) select("conversation", "notes");
  $: if (showAccess) select("access");
  $: if (inspectTurnId) select("conversation", "inspection");
  $: if (showInspection) select("conversation", "inspection");
  $: if (active && panel === "conversation" && selected)
    viewedConversation = selected;
  // Startup learns the archive after this shell mounts and takes the web lock
  // before its recovery editor is on screen. Allow entry to that lock's owner.
  let webRecoveryStarted = false;
  $: if (recoverWeb && !otherLocks && !visited.has("web")) visit("web");
  $: if (recoverWeb && webLock) webRecoveryStarted = true;
  $: if (
    recoverAccess &&
    (!recoverWeb || webRecoveryStarted) &&
    !locked &&
    !visited.has("access")
  )
    select("access");
  $: if (!selected && panel === "conversation" && !locked) select("appearance");
  $: anchor =
    target === "notes"
      ? notesSection
      : target === "inspection"
        ? inspectSection
        : target === "diagnostics"
          ? diagnosticSection
          : undefined;
  $: if (active && target && anchor) void revealSection(target, anchor);

  async function revealSection(section: Section, node: HTMLElement) {
    await tick();
    if (active && target === section && node.isConnected) {
      node.scrollIntoView?.({ block: "start" });
      target = undefined;
    }
  }
</script>

<div class="operations">
  <aside class="operations-nav" use:navIndicator={"nav button.selected"}>
    <nav aria-label="Operations sections">
      {#each pages as item (item.id)}
        <button
          type="button"
          class:selected={panel === item.id}
          aria-current={panel === item.id ? "page" : undefined}
          disabled={locked && item.id !== panel}
          on:click={() => select(item.id)}>{item.label}</button
        >
      {/each}
    </nav>
    <label class="mobile-sections"
      >Settings section<select
        use:choiceSelect={panel}
        aria-label="Settings section"
        value={panel}
        disabled={locked}
        on:change={(event) => {
          select(event.currentTarget.value as Panel);
          event.currentTarget.value = panel;
        }}
      >
        {#each pages as item (item.id)}<option value={item.id}
            >{item.label}</option
          >{/each}
      </select></label
    >
  </aside>

  <div class="operations-content" bind:this={scrollArea}>
    <div class="operations-inner" use:pageFade={active ? panel : null}>
      {#if visited.has("help")}
        <div class="settings-page" hidden={panel !== "help"}>
          <Help
            canAsk={canAskHelp && !locked}
            onAsk={onAskHelp}
            onSettings={helpDestination}
            disabled={locked}
          />
          <section
            class="subsection"
            bind:this={diagnosticSection}
            aria-label="Diagnostics"
          >
            <h3>Diagnostics</h3>
            <p class="mono">{identityLine}</p>
            <p class="mono">{capabilities}</p>
          </section>
        </div>
      {/if}
      {#if visited.has("about")}
        <div class="settings-page" hidden={panel !== "about"}>
          <h2 class="settings-title">About</h2>
          <p>
            A personal AI workspace that remembers what matters and can show you
            why.
          </p>
          <dl class="about">
            {#if version}<div>
                <dt>Version</dt>
                <dd>{version}</dd>
              </div>{/if}
            <div>
              <dt>Licence</dt>
              <dd>MIT, free and open source</dd>
            </div>
            <div>
              <dt>Homepage</dt>
              <dd>
                <SourceLink href="https://kejtu.com">kejtu.com</SourceLink>
              </dd>
            </div>
            <div>
              <dt>Source code</dt>
              <dd>
                <SourceLink href={repository}
                  >github.com/MiroAtDavid/kejtu</SourceLink
                >
              </dd>
            </div>
            <div>
              <dt>Problems</dt>
              <dd>
                <SourceLink href={`${repository}/issues`}
                  >Report one on GitHub</SourceLink
                >
              </dd>
            </div>
            <div>
              <dt>Credits</dt>
              <dd>
                <SourceLink href={`${repository}/blob/main/CREDITS.md`}
                  >Open-source work Kejtu builds on</SourceLink
                >
              </dd>
            </div>
          </dl>
          <p class="hint">© 2026 MiroAtDavid and Kejtu contributors</p>
        </div>
      {/if}
      {#if visited.has("appearance")}
        <div class="settings-page" hidden={panel !== "appearance"}>
          <Appearance />
        </div>
      {/if}
      {#if visited.has("files")}
        <div class="settings-page" hidden={panel !== "files"}>
          <Files {ownerBusy} bind:busy={filesBusy} />
        </div>
      {/if}
      {#if reminderLock}
        <p class="lock-note" role="status">
          A reminder access change has no confirmed outcome. Resolve it in
          Reminders before leaving this panel; sending stays paused until it is
          resolved.
        </p>
      {/if}

      {#if selected && selected === viewedConversation}
        <div class="settings-page" hidden={panel !== "conversation"}>
          <h2 class="settings-title">This conversation</h2>
          <div class="actions">
            <button
              type="button"
              disabled={!canRefresh || locked}
              on:click={onRefresh}>Refresh conversation</button
            >
            <button
              type="button"
              disabled={!canEarlier || earlierLoading || locked}
              on:click={onEarlier}>Earlier turns</button
            >
            <button
              type="button"
              disabled={!canInspect || locked}
              on:click={onInspectLatest}>Inspect latest turn</button
            >
          </div>
          {#if inspection}
            <section
              class="subsection"
              bind:this={inspectSection}
              aria-label="Recorded turn"
            >
              <h3>Turn inspection</h3>
              <p class="hint">
                Recorded details for turn {inspectTurnId.slice(0, 8)}.
              </p>
              <ContextAccounting
                items={inspection.items}
                complete={!inspection.next_cursor}
              />
              <pre aria-label="Turn inspection">{JSON.stringify(
                  inspection.items,
                  null,
                  2,
                )}</pre>
              {#if inspection.next_cursor}
                <button type="button" class="plain" on:click={onMoreInspect}
                  >More inspection</button
                >
              {/if}
            </section>
          {/if}
          <div class="subsection" bind:this={notesSection}>
            {#if !notebookStale}
              <slot
                name="notes"
                openAccess={() => select("access")}
                onRemoved={() => {
                  preferenceVersion++;
                  onNoteRemoved();
                }}
              />
            {/if}
          </div>
        </div>
      {/if}
      {#if visited.has("models")}
        <div class="settings-page" hidden={panel !== "models"}>
          <Models
            {offerPictures}
            {showPictures}
            bind:pictureBusy
            ownerBusy={ownerBusy || limitsBusy}
            bind:busy={profileBusy}
            onChanged={onModelsChanged}
          >
            <!-- The limits per message live under the page's Advanced part. -->
            <svelte:fragment slot="limits">
              <Execution
                ownerBusy={ownerBusy || profileBusy}
                bind:busy={limitsBusy}
              />
            </svelte:fragment>
          </Models>
        </div>
      {/if}

      {#if visited.has("web")}
        <div class="settings-page" hidden={panel !== "web"}>
          <h2 class="settings-title">Web</h2>
          {#key stateId}<WebSettings
              {stateId}
              busy={webBusy}
              bind:locked={webLock}
            />{/key}
        </div>
      {/if}
      {#if webLock}<p role="status">
          Resolve the web setting change before leaving Settings or sending.
        </p>{/if}
      {#if visited.has("access")}
        <div class="settings-page" hidden={panel !== "access"}>
          {#key stateId}<PrivacyAccess
              {stateId}
              busy={accessBusy}
              bind:locked={accessLock}
              hasConversation={!!selected}
              conversation={selected}
              {workspace}
              onOpenNotes={() => select("conversation", "notes")}
              {preferenceVersion}
              onPreferenceRemoved={() => {
                notebookStale = true;
                onNoteRemoved();
              }}
            />{/key}
        </div>
      {/if}

      {#if visited.has("background")}
        <div hidden={panel !== "background"}>
          {#if launchProfile}<Background
              {stateId}
              conversationId={selected}
              profile={launchProfile}
              busy={ownerBusy}
              bind:navigationLocked={backgroundLock}
            />{:else}
            <div class="settings-page">
              <h2 class="settings-title">Background work</h2>
              <p>Select a model in Models to use background work.</p>
            </div>
          {/if}
        </div>
      {/if}
    </div>
  </div>
</div>

<style>
  /* The shell owns the dialog; these mounted panels retain their own scroll. */
  .operations {
    display: grid;
    grid-template-columns: 244px minmax(0, 1fr);
    min-height: 0;
    flex: 1;
    background: var(--ke-surface);
    color: var(--ke-text-primary);
  }
  .operations-nav {
    min-width: 0;
    overflow-y: auto;
    padding: 1.5rem 1.1rem;
    border-right: 1px solid var(--ke-border);
    background: var(--ke-surface);
  }
  .operations-nav nav {
    display: grid;
    gap: 5px;
  }
  .operations-nav nav button {
    padding: 0.55rem 0.85rem;
    border: 0;
    border-radius: var(--ke-radius-sm);
    background: transparent;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
    text-align: left;
    cursor: pointer;
  }
  .operations-nav nav button:hover:not(:disabled) {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .operations-nav nav button.selected {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
    font-weight: 600;
  }
  .operations-nav:global(.has-nav-indicator) nav button {
    position: relative;
    z-index: 1;
  }
  .operations-nav:global(.has-nav-indicator) nav button.selected {
    background: transparent;
  }
  .operations-nav nav button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .operations-content {
    min-width: 0;
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 1.5rem clamp(1.5rem, 4vw, 4.5rem) 4rem;
  }
  .operations-inner {
    max-width: 46rem;
    margin: 0;
  }
  .operations-inner .settings-page > .subsection {
    border-top: 1px solid var(--ke-border);
    margin-top: 2rem;
    padding-top: 1.25rem;
  }
  .subsection > h3:first-child {
    margin-top: 0;
  }
  .lock-note {
    margin: 0 0 var(--ke-space-4);
    padding: var(--ke-space-3);
    border-radius: var(--ke-radius-sm);
    border-left: 3px solid var(--ke-border-strong);
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
    font-size: var(--ke-text-sm);
  }
  .about {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--ke-space-2) var(--ke-space-5);
    margin: 0 0 var(--ke-space-4);
  }
  .about > div {
    display: contents;
  }
  .about dt {
    color: var(--ke-text-secondary);
  }
  .about dd {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .mono {
    margin: 0 0 var(--ke-space-1);
    font-family: var(--ke-font-mono);
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
    overflow-wrap: anywhere;
  }
  .hint {
    margin: var(--ke-space-2) 0;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  pre {
    max-height: 18rem;
    overflow: auto;
    padding: var(--ke-space-3);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    background: var(--ke-surface-inset);
    font-family: var(--ke-font-mono);
    font-size: var(--ke-text-xs);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  .plain {
    margin-top: var(--ke-space-2);
  }
  .mobile-sections {
    display: none;
  }
  @media (max-width: 760px) {
    .operations {
      grid-template-columns: minmax(0, 1fr);
      grid-template-rows: auto minmax(0, 1fr);
    }
    .operations-nav {
      padding: 1rem 1.25rem;
      border-right: 0;
      border-bottom: 1px solid var(--ke-border);
      overflow: visible;
    }
    .operations-nav nav {
      display: none;
    }
    .mobile-sections {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      align-items: center;
      gap: 1rem;
      color: var(--ke-text-secondary);
      font-size: var(--ke-text-xs);
    }
    .mobile-sections select {
      width: 100%;
      min-width: 0;
      border: 1px solid var(--ke-border-strong);
      border-radius: var(--ke-radius-sm);
      background: var(--ke-surface-raised);
      color: var(--ke-text-primary);
      font: inherit;
      font-size: var(--ke-text-sm);
      padding: 0.55rem;
    }
    .operations-content {
      padding: 1.5rem 1.25rem 3rem;
    }
  }
</style>
