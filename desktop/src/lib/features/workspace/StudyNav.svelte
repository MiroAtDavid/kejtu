<script lang="ts">
  import Icon from "$lib/design/Icon.svelte";
  import type { Snapshot, View } from "./workspace";
  export let snapshot: Snapshot | null = null;
  export let view: View = "overview";
  export let disabled = false;
  export let researchNew = 0;
  export let tasksDue = false;
  export let onOpen: (view: View, id?: string) => void = () => {};
  let notices: Partial<Record<View, string>>;
  $: notices = {
    research:
      researchNew > 0
        ? `${researchNew} ${researchNew === 1 ? "finding" : "findings"} to review`
        : undefined,
    tasks: tasksDue ? "Due today or overdue" : undefined,
  };
  const destinations = [
    { id: "overview", label: "Calendar", icon: "calendar" },
    { id: "semesters", label: "Projects", icon: "book" },
    { id: "research", label: "Research", icon: "search" },
    { id: "shelf", label: "Shelf", icon: "shelf" },
    { id: "tasks", label: "Tasks", icon: "tasks" },
  ] as const;
</script>

<nav class="study-nav" aria-label="Workspace destinations">
  {#each destinations as item}
    {@const notice = notices[item.id]}
    <button
      class="sidebar-menu-row"
      aria-label={notice ? `${item.label} · ${notice}` : undefined}
      class:current={view === item.id}
      aria-current={view === item.id ? "page" : undefined}
      disabled={disabled ||
        (!snapshot && (item.id === "overview" || item.id === "semesters"))}
      on:click={() => onOpen(item.id)}
      ><Icon name={item.icon} size={15} />{item.label}
      {#if notice}<span class="nav-dot" title={notice} aria-hidden="true"
        ></span>{/if}</button
    >{/each}
</nav>

<style>
  .nav-dot {
    flex: none;
    margin-left: auto;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ke-accent);
    animation: ke-fade-in var(--ke-motion-slow) var(--ke-motion-ease);
  }

  .study-nav {
    padding-top: 0;
    color: var(--ke-text-secondary);
  }
</style>
