<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { request } from "$lib/api/client";
  import { openWebLink } from "$lib/api/web-links";
  import type {
    McpSignInStatus,
    McpServer,
    Arguments,
  } from "$lib/api/wire.generated";

  export let server: string;
  export let revision: number;
  export let disabled = false;
  export let busy = false;
  export let onChanged: () => Promise<void> = async () => {};
  /** The package flow resumes only after this sign-in finishes successfully. */
  export let onConnected: (revision: number) => Promise<void> = async () => {};
  export let workspace: McpServer["workspace"] = undefined;
  let clientId = "";
  let clientSecret = "";
  let startedHere = false;
  $: needsClient = workspace && !workspace.registered;
  const setupUrl =
    "https://console.cloud.google.com/auth/overview/personal?apis=ws%2Cwsmcp%2Ctasksmcp&clientType=desktop&isAgent=true";

  async function googleSetup() {
    try {
      await openWebLink(setupUrl);
    } catch {
      error = "Could not open Google Cloud in your browser.";
    }
  }

  async function readClient(input: HTMLInputElement) {
    const file = input.files?.[0];
    if (!file || busy || disabled) return;
    busy = true;
    input.value = "";
    clientId = clientSecret = error = "";
    try {
      if (file.size > 16384) throw new Error();
      const entry = JSON.parse(await file.text())?.installed;
      if (
        !entry ||
        typeof entry.client_id !== "string" ||
        typeof entry.client_secret !== "string" ||
        !entry.client_id ||
        !entry.client_secret ||
        entry.client_id.length > 256 ||
        entry.client_secret.length > 256
      )
        throw new Error();
      // Only extract the two fields. Callback and OAuth addresses are fixed by Kejtu.
      if (mounted) {
        clientId = entry.client_id;
        clientSecret = entry.client_secret;
      }
    } catch {
      error =
        "Choose the downloaded Google Desktop app JSON or enter the two fields below.";
    } finally {
      busy = false;
    }
  }
  export let setup = false;
  let state: McpSignInStatus | null = null;
  let error = "";
  let mounted = true;
  let polling = false;
  $: pending =
    !!state && ["waiting", "exchanging", "ready"].includes(state.stage);

  async function act(
    action: Exclude<Arguments["mcp.sign_in"]["action"], "start_google">,
  ) {
    if (busy || (disabled && action !== "cancel")) return;
    busy = true;
    error = "";
    let changed = false;
    let connected: number | null = null;
    try {
      const args: Arguments["mcp.sign_in"] =
        action === "start" && needsClient
          ? {
              server,
              action: "start_google",
              expected_revision: revision,
              client_id: clientId.trim(),
              client_secret: clientSecret.trim(),
            }
          : action === "start" || action === "disconnect"
            ? {
                server,
                action,
                expected_revision: workspace
                  ? revision
                  : (state?.revision ?? revision),
              }
            : { server, action };
      const result = await request("mcp.sign_in", args);
      changed = action !== "cancel" && !(workspace && action === "start");
      if (!mounted) return;
      state = result;
      if (action === "start") startedHere = true;
      if (action === "cancel") startedHere = false;
      if (
        action === "finish" &&
        result.connected &&
        (!workspace || startedHere)
      ) {
        connected = result.revision;
        startedHere = false;
      }
      if (action === "start" && result.authorization_url)
        await openWebLink(result.authorization_url);
    } catch (caught) {
      if (mounted)
        error =
          caught instanceof Error
            ? caught.message
            : "Account sign-in could not complete.";
    } finally {
      clientId = clientSecret = "";
      busy = false;
      // Refresh the existing connection owner after registration as well as finish:
      // either may change its revision, enabled state, or tool choices.
      if (changed && mounted) await onChanged();
      if (connected !== null && mounted) await onConnected(connected);
    }
  }
  async function poll() {
    if (!mounted || busy || polling) return;
    polling = true;
    try {
      const value = await request("mcp.sign_in.read", { server });
      if (!mounted || busy) return;
      state = value;
      if (value.stage === "ready" && !disabled && !error) await act("finish");
    } catch (caught) {
      if (mounted)
        error =
          caught instanceof Error
            ? caught.message
            : "Sign-in status is unavailable.";
    } finally {
      polling = false;
    }
  }
  async function reopen() {
    if (!state?.authorization_url) return;
    try {
      await openWebLink(state.authorization_url);
    } catch {
      error =
        "The browser could not be opened. Check your default browser and try again.";
    }
  }
  onMount(() => {
    void poll();
    const timer = setInterval(() => {
      void poll();
    }, 1000);
    return () => clearInterval(timer);
  });
  onDestroy(() => {
    mounted = false;
    clientId = clientSecret = "";
  });
</script>

<section aria-label="Account sign-in">
  {#if workspace}
    <p class="hint">
      <strong>Read-only · {workspace.title}</strong>
      {workspace.access}
    </p>
    <p class="hint">
      Results can reach your chat model and stay in conversation history. Kejtu
      screens for suspicious instructions and credentials locally. This can miss
      attacks or block legitimate content.
    </p>
  {:else}
    <p class="hint">
      If this service requires an account, sign in through your browser. Your
      login is kept in this computer’s keyring.
    </p>
  {/if}
  {#if error}<p role="alert" class="error">{error}</p>{/if}
  {#if state?.message}<p role="status">{state.message}</p>{/if}
  {#if pending}
    <p role="status">
      {state?.stage === "ready"
        ? "Sign-in verified. Waiting for current work to finish…"
        : state?.stage === "exchanging"
          ? "Verifying sign-in…"
          : "Complete sign-in in your browser."}
    </p>
    <div class="actions">
      {#if state?.stage === "ready" && error}
        <button disabled={busy || disabled} on:click={() => act("finish")}
          >Finish connecting</button
        >
      {/if}
      {#if state?.authorization_url}<button on:click={reopen}
          >Open sign-in page</button
        >{/if}
      <button disabled={busy} on:click={() => act("cancel")}
        >Cancel sign-in</button
      >
    </div>
  {:else}
    {#if needsClient}
      <p class="hint">
        Set up your own Google account once. Create a personal project, name the
        Desktop app and leave “Use this client for an AI-powered agent” checked.
        Review the terms and continue.
      </p>
      <div class="actions">
        <button disabled={busy || disabled} on:click={googleSetup}
          >Open Google setup ↗</button
        >
        <label class="upload"
          >Load desktop JSON
          <input
            type="file"
            accept=".json,application/json"
            disabled={busy || disabled}
            on:change={(event) => readClient(event.currentTarget)}
          />
        </label>
      </div>
      <p class="hint">
        Load the downloaded file or enter both fields. Kejtu keeps the details
        in this computer’s keyring after sign-in. Keep the downloaded file
        private.
      </p>
      <label
        >Client ID<input
          type="text"
          autocomplete="off"
          spellcheck="false"
          maxlength="256"
          bind:value={clientId}
          disabled={disabled || busy}
        /></label
      >
      <label
        >Client secret<input
          type="password"
          autocomplete="off"
          maxlength="256"
          bind:value={clientSecret}
          disabled={disabled || busy}
        /></label
      >
    {:else if workspace && !state?.connected}
      <p class="hint">
        Using your saved Google desktop client. Approve access in your browser.
      </p>
    {/if}
    {#if state?.connected}<p class="hint">
        {workspace
          ? "Disconnecting removes this service’s saved login. You can also revoke access in your Google account."
          : setup
            ? "Sign-in saved. Continuing package setup…"
            : "Sign-in saved. Check the connection and choose its tools below."}
        {#if !workspace}Disconnecting here removes this computer’s login.
          Account access can also be revoked at the service.{/if}
      </p>{/if}
    <div class="actions">
      <button
        class:primary={setup && !state?.connected}
        disabled={busy ||
          disabled ||
          (!!needsClient && (!clientId.trim() || !clientSecret.trim()))}
        on:click={() => act("start")}
        >{workspace && setup
          ? state?.connected
            ? "Reconnect and enable"
            : "Connect and enable " + workspace.title
          : state?.connected
            ? "Sign in again"
            : "Sign in with browser"}</button
      >
      {#if state?.connected}<button
          disabled={busy || disabled}
          on:click={() => act("disconnect")}>Disconnect account</button
        >{/if}
    </div>
  {/if}
</section>

<style>
  section {
    margin: 16px 0;
  }
  .hint {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  .error {
    color: var(--ke-danger);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .upload {
    position: relative;
    overflow: hidden;
  }
  .upload:focus-within {
    outline: 2px solid currentColor;
  }
  input[type="file"] {
    position: absolute;
    inset: 0;
    width: 100%;
    opacity: 0;
    cursor: pointer;
  }
  label:not(.upload) {
    display: grid;
    gap: 4px;
    margin: 10px 0;
    font-size: var(--ke-text-sm);
  }
  input:not([type="file"]) {
    min-width: 0;
    padding: 8px;
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    background: var(--ke-surface);
    color: inherit;
  }
  .upload,
  button {
    font: inherit;
    padding: 8px 12px;
    color: inherit;
    background: var(--ke-surface);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    cursor: pointer;
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
</style>
