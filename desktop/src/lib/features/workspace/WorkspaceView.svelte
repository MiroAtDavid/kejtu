<script lang="ts">
  import { tick } from "svelte";
  import type {
    Workspace,
    View,
    Event,
    Source,
    ProjectTaskOrigin,
  } from "./workspace";
  import Week from "./Week.svelte";
  import Semesters from "./Semesters.svelte";
  import Course from "./Course.svelte";
  import Material from "./Material.svelte";
  import type { ShellLink } from "./document-tabs";
  import type { PreviewLink } from "./html-preview";
  export let workspace: Workspace;
  export let view: View = "journal";
  export let courseId = "";
  /** Counted visits: a plain Projects open, and one with a project/module. */
  export let projectListVisit = 0;
  export let projectScopeVisit = 0;
  export let conversationModule = "";
  export let conversationId = "";
  export let shellRevision = "";
  export let standaloneOpen = false;
  export let onClosePreviews: () => void = () => {};
  export let documentModule = "";
  export let dockBounds: import("./document-dock").DocumentDockBounds | null =
    null;
  export let onOpenDock: (id: string) => boolean = () => false;
  export let onDocumentsChange: (id: string, count: number) => void = () => {};
  export let compactNavigation = false;
  export let fileSidebar: HTMLElement | null = null;
  export let busy = false;
  export let active = true;
  export let navigationLocked = false;
  export let onOpen: (
    view: View,
    id?: string,
    origin?: ProjectTaskOrigin,
  ) => void = () => {};
  export let onConversation: (id: string) => void = () => {};
  export let onNewConversation: (
    projectId: string,
    moduleId?: string,
  ) => void = () => {};
  export let onDiscuss: (text: string, source?: Source) => void = () => {};
  /** The module whose documents the sidebar shows on the project page. */
  export let onPageFiles: (id: string) => void = () => {};
  let visited = new Set<View>();
  let courses = new Set<string>();
  let week: Week | undefined;
  let courseViews: Record<string, Course> = {};
  let previews: Material | undefined;
  export function openChatPane(pane: import("./document-tabs").ChatPane) {
    const owner = conversationModule
      ? courseViews[conversationModule]
      : previews;
    return owner?.openChatPane(pane) ?? false;
  }
  export function openShell(link: ShellLink) {
    return (
      (conversationModule
        ? courseViews[conversationModule]
        : previews
      )?.openShell(link) ?? false
    );
  }
  export function openPreview(link: PreviewLink) {
    const owner = conversationModule
      ? courseViews[conversationModule]
      : previews;
    return owner?.openPreview(link) ?? false;
  }
  export function openMaterial(id: string, source: Source) {
    courseViews[id]?.openMaterial(source);
  }
  export function openFile(id: string, path: string, code: boolean) {
    return courseViews[id]?.openFile(path, code) ?? false;
  }
  $: if (view !== "journal") visited = new Set([...visited, view]);
  $: if (view === "journal" && conversationModule)
    courses = new Set([...courses, conversationModule]);
  let projectFilesModule = "";
  $: pageFiles =
    view === "semesters" && $workspace.snapshot ? projectFilesModule : "";
  $: if (pageFiles) courses = new Set([...courses, pageFiles]);
  $: onPageFiles(pageFiles);
  export function openCalendarSettings() {
    week?.openCalendarSettings();
  }
  export async function reserve(value: Partial<Event>) {
    onOpen("overview");
    await tick();
    week?.reserve(value);
  }
</script>

<div class="uni">
  {#if compactNavigation}<nav
      class="workspace-nav"
      aria-label="Workspace views"
    >
      {#if $workspace.snapshot}
        <button
          disabled={navigationLocked}
          aria-pressed={view === "overview"}
          on:click={() => onOpen("overview")}>Overview</button
        >
        <button
          disabled={navigationLocked}
          aria-pressed={view === "semesters"}
          on:click={() => onOpen("semesters")}>Projects</button
        >
      {/if}
    </nav>{/if}
  {#if visited.has("overview")}<div
      hidden={view !== "overview" || !$workspace.snapshot}
    >
      <Week
        bind:this={week}
        {workspace}
        {busy}
        active={active && view === "overview"}
        onTasks={() => onOpen("tasks")}
        onTask={(ref) => onOpen("tasks", "task-ref:" + ref)}
      />
    </div>{/if}
  {#if visited.has("semesters")}<div
      hidden={view !== "semesters" || !$workspace.snapshot}
    >
      <Semesters
        active={active && view === "semesters"}
        {onConversation}
        {onNewConversation}
        {workspace}
        {busy}
        projectId={view === "semesters" ? courseId : ""}
        listVisit={projectListVisit}
        scopeVisit={projectScopeVisit}
        onTasks={(id) => onOpen("tasks", "project:" + id)}
        onTask={(ref, origin) => onOpen("tasks", "task-ref:" + ref, origin)}
        onReserve={(value) => reserve(value)}
        onFilesModule={(id) => (projectFilesModule = id)}
      />
    </div>{/if}
  {#if !conversationModule}
    <div hidden={!standaloneOpen || !dockBounds}>
      <Material
        bind:this={previews}
        courseId=""
        {conversationId}
        {shellRevision}
        {dockBounds}
        {busy}
        active={active && standaloneOpen}
        onDocumentsChange={(count) => {
          if (!count && standaloneOpen) onClosePreviews();
        }}
      />
    </div>
  {/if}
  {#each [...courses] as id (id)}{@const course =
      $workspace.snapshot?.courses.find((row) => row.id === id)}{#if course}<div
        hidden={!(view === "journal" && documentModule === id) ||
          !$workspace.snapshot}
      >
        <Course
          bind:this={courseViews[id]}
          {workspace}
          {course}
          {fileSidebar}
          {busy}
          active={active && view === "journal" && documentModule === id}
          conversation={view === "journal" && conversationModule === id}
          {conversationId}
          {shellRevision}
          files={pageFiles === id}
          docked={view === "journal" && documentModule === id}
          {dockBounds}
          onOpenDock={() => onOpenDock(id)}
          onDocumentsChange={(count) => onDocumentsChange(id, count)}
          {onDiscuss}
        />
      </div>{/if}{/each}
</div>

<style>
  .workspace-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 20px;
    margin-bottom: 24px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--ke-border);
  }
  .workspace-nav button {
    padding: 7px 0;
    margin: 0;
    border: 0;
    border-bottom: 2px solid transparent;
    border-radius: 0;
    background: none;
    color: var(--ke-text-secondary);
    font: inherit;
    font-size: var(--ke-text-xs);
    cursor: pointer;
  }
  .workspace-nav button[aria-pressed="true"] {
    border-bottom-color: var(--ke-text-secondary);
    color: var(--ke-text-primary);
    background: transparent;
  }
  .workspace-nav button:hover:not(:disabled) {
    color: var(--ke-text-primary);
    background: transparent;
  }
  .workspace-nav button:disabled {
    cursor: default;
    opacity: 0.5;
  }
  .workspace-nav button:focus-visible {
    outline: 2px solid var(--ke-text-secondary);
    outline-offset: 3px;
  }
</style>
