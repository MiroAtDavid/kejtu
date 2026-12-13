<script lang="ts">
  import { onDestroy } from "svelte";
  import { request } from "$lib/api/client";
  import type { HostDevelopmentStatus } from "$lib/api/wire.generated";

  export let conversationId: string;
  export let busy = false;
  export let onSession: (id: string, revision: string) => void = () => {};
  let current: HostDevelopmentStatus | null = null;
  let error = "",
    changing = false,
    readId = 0;
  let alive = true;
  onDestroy(() => {
    alive = false;
  });
  // Hide any open output immediately when ending access, including while
  // the backend is still waiting for its commands to stop.
  $: onSession(
    conversationId,
    !changing && current?.enabled ? current.revision : "",
  );
  // Stop revokes the grant even if the answer already finished. Read again
  // when the active reply changes; a refresh is never a repeated mutation.
  $: refresh(conversationId, busy);
  async function refresh(id: string, _busy: boolean) {
    const ticket = ++readId;
    try {
      const state = await request("host.development", {
        action: "read",
        conversation_id: id,
      });
      if (alive && ticket === readId && id === conversationId) current = state;
    } catch {
      if (alive && ticket === readId) {
        current = null;
        error = "Host commands: status unavailable.";
      }
    }
  }
  async function change(action: "enable" | "end") {
    if (!current || changing || (action === "enable" && busy)) return;
    changing = true;
    error = "";
    ++readId;
    const id = conversationId;
    try {
      const state = await request("host.development", {
        action,
        conversation_id: id,
        expected_revision: current.revision,
      });
      if (alive && id === conversationId) {
        ++readId;
        current = state;
      }
    } catch {
      if (alive && id === conversationId) {
        current = null;
        error =
          "Change not confirmed. Checking the current session; no command was repeated.";
        await refresh(id, busy);
      }
    } finally {
      if (alive) changing = false;
    }
  }
</script>

<span class="host">
  {#if current}
    <button
      type="button"
      class="toggle"
      role="switch"
      aria-checked={current.enabled}
      aria-label="Host commands"
      title={current.enabled
        ? "Host commands are on in this chat. Press to end."
        : `Host commands: let Kejtu run commands as you in this chat, starting in ${current.folder}`}
      disabled={changing || (!current.enabled && busy)}
      on:click={() => change(current?.enabled ? "end" : "enable")}
    >
      <svg
        width="24"
        height="20"
        viewBox="0 0 24 20"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"><path d="M7 7l3 3-3 3m6 0h4" /></svg
      >
    </button>
  {/if}
  {#if error}<span class="problem" role="status">{error}</span>
    {#if !current}<button
        type="button"
        class="retry"
        on:click={() => {
          error = "";
          void refresh(conversationId, busy);
        }}>Try again</button
      >{/if}
  {/if}
</span>

<style>
  .host {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    max-width: 100%;
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
  }
  button {
    font: inherit;
    cursor: pointer;
  }
  .toggle {
    box-sizing: border-box;
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    border: 0;
    border-radius: var(--ke-radius-md);
    background: transparent;
    color: inherit;
  }
  .toggle svg {
    border-radius: 6px;
    transition:
      background-color var(--ke-motion-base) var(--ke-motion-ease),
      color var(--ke-motion-base) var(--ke-motion-ease);
  }
  .toggle:hover:not(:disabled) svg,
  .toggle[aria-checked="true"] svg {
    color: var(--ke-text-primary);
  }
  .toggle[aria-checked="true"] svg {
    background-color: color-mix(in srgb, currentColor 20%, transparent);
  }
  .toggle[aria-checked="true"]:hover:not(:disabled) svg {
    background-color: color-mix(in srgb, currentColor 24%, transparent);
  }
  .toggle:disabled {
    cursor: default;
    opacity: 0.45;
  }
  .toggle:focus-visible,
  .retry:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 2px;
  }
  .problem {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .retry {
    border: 0;
    border-radius: var(--ke-radius-sm);
    padding: 4px 8px;
    background: transparent;
    color: var(--ke-text-secondary);
  }
  .retry:hover {
    color: var(--ke-text-primary);
  }
  @media (prefers-reduced-motion: reduce) {
    .toggle svg {
      transition: none;
    }
  }
</style>
