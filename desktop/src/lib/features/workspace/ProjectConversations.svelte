<script lang="ts">
  import { workspaceRequest, type Workspace } from "./workspace";
  export let workspace: Workspace;
  export let projectId: string;
  export let active = true;
  export let disabled = false;
  export let onOpen: (id: string) => void = () => {};
  export let onCreate: (projectId: string) => void = () => {};
  type Row = {
    conversation_id: string;
    title: string | null;
    created_at: string;
  };
  const dateFormat = new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
  function startedOn(stamp: string) {
    if (!stamp) return "";
    // Some imports keep only a calendar date. Preserve that day in every timezone.
    const date = new Date(
      /^\d{4}-\d{2}-\d{2}$/.test(stamp) ? stamp + "T12:00:00" : stamp,
    );
    return Number.isNaN(date.getTime()) ? "" : dateFormat.format(date);
  }
  let items: Row[] = [];
  let next: number | null = null;
  let loading = false;
  let error = "";
  let token = 0;
  let observed: unknown;
  let previous = "";
  let wasActive = false;
  $: if (
    projectId !== previous ||
    $workspace.snapshot !== observed ||
    active !== wasActive
  ) {
    previous = projectId;
    observed = $workspace.snapshot;
    wasActive = active;
    ++token;
    loading = false;
    if (active) void load();
  }
  async function load(offset = 0) {
    const current = ++token;
    loading = true;
    error = "";
    if (!offset) {
      items = [];
      next = null;
    }
    try {
      const result = await workspaceRequest<{
        items: Row[];
        next_offset: number | null;
      }>("conversation.page", { project_id: projectId, offset, limit: 25 });
      if (current !== token) return;
      items = offset ? [...items, ...result.items] : result.items;
      next = result.next_offset;
    } catch (e) {
      if (current === token) error = String(e);
    } finally {
      if (current === token) loading = false;
    }
  }
</script>

<section class="cp-section" aria-label="Project conversations">
  <div class="cp-section-head">
    <h2>Conversations</h2>
    <button {disabled} on:click={() => onCreate(projectId)}
      >New conversation</button
    >
  </div>
  {#if items.length}
    <ul class="cp-lines">
      {#each items as item (item.conversation_id)}
        {@const title = item.title || "Untitled conversation"}
        {@const date = startedOn(item.created_at)}
        {@const dateId = `conversation-start-${item.conversation_id}`}
        <li>
          <button
            class="cp-line conversation-row"
            aria-label={title}
            aria-describedby={date ? dateId : undefined}
            {disabled}
            on:click={() => onOpen(item.conversation_id)}
          >
            <span class="conversation-title" dir="auto">{title}</span>
            {#if date}
              <time
                id={dateId}
                datetime={item.created_at}
                title={`Started ${date}`}
                ><span class="cp-sr">Started </span>{date}</time
              >
            {/if}
          </button>
        </li>
      {/each}
    </ul>
  {:else if !loading && !error}
    <p class="cp-hint">No conversations in this project yet.</p>
  {/if}
  {#if loading}<p class="cp-hint cp-late" role="status">
      Loading conversations…
    </p>{/if}
  {#if error}<p role="alert">{error}</p>
    <button disabled={loading} on:click={() => load()}>Try again</button>{/if}
  {#if next !== null}<button
      class="more"
      disabled={loading || disabled}
      on:click={() => load(next!)}>More conversations</button
    >{/if}
</section>

<style>
  .conversation-row {
    width: 100%;
    justify-content: space-between;
    text-align: start;
  }
  .conversation-title {
    min-width: 0;
    padding-block: 7px;
    overflow-wrap: anywhere;
    color: var(--ke-text-primary);
    font-size: var(--ke-text-sm);
    font-weight: 500;
  }
  time {
    flex: none;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-label-size);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .more {
    margin-top: 10px;
  }
</style>
