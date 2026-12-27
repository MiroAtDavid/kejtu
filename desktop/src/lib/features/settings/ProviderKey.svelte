<script lang="ts">
  import type { KeyStatus } from "$lib/api/wire.generated";

  /** The provider's name as the page shows it. */
  export let label: string;
  export let status: KeyStatus;
  /** A sentence about this provider's key, shown above the field. */
  export let note = "";
  /** Its row already carries the heading and what is saved. */
  export let inRow = false;
  export let disabled = false;
  // Secret entry stays only in this field, the Models page that owns it and
  // the private native request. Never use localStorage, mutation journals,
  // profile drafts or URL state.
  export let key = "";
  export let onSave: () => void = () => {};
  export let onRemove: () => void = () => {};
</script>

<section class="credential" aria-label={`${label} API key`}>
  {#if !inRow}<h3>API key</h3>{/if}
  {#if note}<p class="muted">{note}</p>{/if}
  {#if !inRow || status !== "saved"}<p class="muted">
      {status === "saved"
        ? "Saved in your desktop keyring. Restored automatically when Kejtu starts."
        : status === "loading"
          ? "Reading the desktop keyring…"
          : status === "unavailable"
            ? "The desktop keyring could not be read. Unlock it, then try again."
            : status === "session"
              ? "A key is available for this session. Save it here to remember it after restart."
              : `No saved API key. Add it once to use ${label} after restart.`}
    </p>{/if}
  <label
    >{status === "saved" ? "Replace API key" : "API key"}<input
      type="password"
      bind:value={key}
      autocomplete="off"
      autocapitalize="none"
      spellcheck="false"
      {disabled}
    /></label
  >
  <div class="actions">
    <button type="button" disabled={disabled || !key.trim()} on:click={onSave}
      >Save key</button
    >
    {#if !inRow || status !== "missing"}<button
        type="button"
        disabled={disabled || status === "missing" || status === "loading"}
        on:click={onRemove}>Remove key</button
      >{/if}
  </div>
</section>

<style>
  .muted {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 20px;
    font-size: var(--ke-text-sm);
  }
  input {
    box-sizing: border-box;
    width: 100%;
    min-width: 0;
  }
</style>
