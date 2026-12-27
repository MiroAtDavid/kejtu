<script lang="ts">
  import { onDestroy } from "svelte";
  import { request } from "$lib/api/client";
  import type { McpStatus } from "$lib/api/wire.generated";
  import { inspectConnection } from "./connections";
  import RemoteSignIn from "./RemoteSignIn.svelte";

  export let installation: string;
  export let connections: McpStatus;
  export let disabled = false;
  export let busy = false;
  export let onChanged: () => Promise<void>;
  export let onOpen: (server: string) => void;

  let editing = "";
  let error = "";
  let mounted = true;
  onDestroy(() => {
    mounted = false;
  });
  $: services = connections.servers.filter(
    (row) => row.installation_id === installation && row.workspace,
  );
  $: registered = services.some((row) => row.workspace?.registered);

  async function toggle(id: string, revision: number, enable: boolean) {
    if (!mounted || busy || (disabled && enable)) return;
    busy = true;
    error = "";
    try {
      const row = connections.servers.find((row) => row.id === id);
      if (
        !row?.workspace?.connected ||
        row.installation_id !== installation ||
        revision !== connections.revision
      ) {
        throw new Error("The connection changed. Refresh before continuing.");
      }
      if (!enable) {
        await request("mcp.update", {
          action: "disable",
          server: id,
          expected_revision: revision,
        });
      } else {
        const tools = await inspectConnection(id, revision);
        if (!mounted || disabled) return;
        // The backend exposes only reviewed reads. Preserve a narrower user
        // selection, including across disable and re-enable.
        const names = tools.map((tool) => tool.name);
        const grants = row.allowed_tools.length ? row.allowed_tools : names;
        if (!grants.length || grants.some((name) => !names.includes(name)))
          throw new Error(
            "Google did not offer the expected read tools. Check the connection before enabling it.",
          );
        await request("mcp.update", {
          action: "permissions",
          server: id,
          expected_revision: revision,
          enabled: true,
          allowed_tools: grants,
          repeatable_tools: row.repeatable_tools.filter((name) =>
            grants.includes(name),
          ),
        });
        editing = "";
      }
    } catch (caught) {
      error =
        caught instanceof Error
          ? caught.message
          : "The change could not be confirmed. Refresh to check the saved state.";
    } finally {
      busy = false;
      if (mounted) await onChanged();
    }
  }
</script>

<section class="workspace" aria-label="Google Workspace services">
  <h4>Choose services</h4>
  <p class="cp-hint">
    {registered
      ? "Your Google desktop client is saved on this computer."
      : "Choose a service to set up your Google desktop client once."}
    Approve each service separately. All access is read-only and follows Web access.
    Google can limit results that need extra approval.
  </p>
  {#if error}<p role="alert">{error}</p>{/if}
  {#each services as row (row.id)}
    {@const info = row.workspace!}
    <div class="service">
      <div class="line">
        <strong>{info.title}</strong>
        <div class="actions">
          {#if info.connected}
            <button
              disabled={busy}
              on:click={() => onOpen(row.id)}
              aria-label={"Choose " + info.title + " tools"}>Tools</button
            >
          {/if}
          <button
            disabled={busy || disabled}
            aria-label={(info.connected ? "Manage " : "Set up ") + info.title}
            aria-expanded={editing === row.id}
            on:click={() => {
              editing = editing === row.id ? "" : row.id;
              error = "";
            }}
          >
            {editing === row.id
              ? "Close"
              : info.connected
                ? "Manage"
                : "Set up"}
          </button>
          {#if info.connected}
            <button
              role="switch"
              aria-label={info.title}
              aria-checked={row.enabled}
              disabled={busy || (disabled && !row.enabled)}
              on:click={() =>
                toggle(row.id, connections.revision, !row.enabled)}
            >
              {row.enabled ? "On" : "Off"}
            </button>
          {/if}
        </div>
      </div>
      {#if editing === row.id}
        <RemoteSignIn
          server={row.id}
          workspace={info}
          revision={connections.revision}
          {disabled}
          bind:busy
          setup
          {onChanged}
          onConnected={(revision) => toggle(row.id, revision, true)}
        />
      {/if}
    </div>
  {/each}
  <p class="cp-hint">
    Turning a service off keeps its login and selected tools. Disconnect all
    Google services to change the desktop client.
  </p>
</section>

<style>
  .workspace {
    margin-block: 18px;
  }
  .service {
    border-top: 1px solid var(--ke-border);
  }
  .line,
  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .line {
    justify-content: space-between;
    padding: 8px 0;
  }
  button {
    font: inherit;
    font-size: var(--ke-text-sm);
    color: inherit;
    border-radius: var(--ke-radius-sm);
    border: 1px solid var(--ke-border);
    background: var(--ke-surface);
    cursor: pointer;
    padding: 5px 10px;
  }
  button[aria-checked="true"] {
    color: var(--ke-on-accent, white);
    background: var(--ke-accent);
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  [role="alert"] {
    color: var(--ke-danger);
  }
</style>
