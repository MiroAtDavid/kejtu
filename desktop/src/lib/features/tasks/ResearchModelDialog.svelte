<script lang="ts">
  import { onMount } from "svelte";
  import { NativeFailure, request } from "$lib/api/client";
  import type { ModelSettings, Provider } from "$lib/api/wire.generated";
  import ProviderWays from "../settings/ProviderWays.svelte";
  import ShelfDialog from "../settings/ShelfDialog.svelte";
  import { entries, entryOf, plainWays } from "../settings/model-choice";

  export let onClose: () => void;
  const id = crypto.randomUUID();
  let settings: ModelSettings | null = null;
  let provider: Provider | "" = "";
  let model = "";
  let busy = false;
  let error = "";
  let inventory: string[] | null = null;
  $: descriptor = settings?.providers.find((item) => item.id === provider);
  $: providers = entries(settings?.providers ?? []);
  $: entry = provider
    ? providers.find((item) => item.id === entryOf(provider as Provider))
    : undefined;
  $: ways = plainWays(entry);
  $: known = descriptor?.models.map((item) => item.model) ?? [];
  $: options = inventory ?? known;

  function selectProvider(value: Provider | "") {
    provider = value;
    model = value && settings ? settings.profiles[value].model : "";
    inventory = null;
    error = "";
  }
  function selectEntry(value: string) {
    // A plan comes before a key, which is billed per use.
    selectProvider(
      providers.find((item) => item.id === value)?.ways[0].id ?? "",
    );
  }
  async function load() {
    settings = await request("models.read", {});
    selectProvider(settings.research_model?.provider ?? "");
    if (settings.research_model) model = settings.research_model.model;
  }
  async function action(fn: () => Promise<void>) {
    busy = true;
    error = "";
    try {
      await fn();
    } catch (caught) {
      if (
        caught instanceof NativeFailure &&
        caught.code === "settings_conflict"
      )
        settings = null;
      error =
        caught instanceof Error
          ? caught.message
          : "Could not read the model settings.";
    } finally {
      busy = false;
    }
  }
  async function check() {
    if (!provider || !settings) return;
    const result = await request("models.check", {
      profile: settings.profiles[provider],
    });
    inventory = result.models.filter(
      (name) => !known.length || known.includes(name),
    );
    if (!inventory.includes(model)) model = "";
  }
  async function save() {
    if (!settings) return;
    await request("models.research", {
      selection: provider ? { provider, model: model.trim() } : null,
      expected_revision: settings.revision,
    });
    onClose();
  }
  onMount(() => {
    void action(load);
  });
</script>

<ShelfDialog
  title="Research model"
  closeLabel="Close research model"
  {busy}
  {onClose}
>
  <p>One choice applies to every search when its next run starts.</p>
  {#if settings}
    <div class="field">
      <label for={id + "-source"}>Model source</label>
      <select
        id={id + "-source"}
        value={provider && entryOf(provider)}
        disabled={busy}
        on:change={(event) => selectEntry(event.currentTarget.value)}
      >
        <option value="">Use current model</option>
        <optgroup label="Choose a research model">
          {#each providers as item (item.id)}<option value={item.id}
              >{item.label}</option
            >{/each}
        </optgroup>
      </select>
    </div>
    {#if entry && ways.length}
      <div class="field">
        <ProviderWays
          label={entry.label}
          {ways}
          selected={provider}
          disabled={busy}
          onPick={selectProvider}
        />
      </div>
    {/if}
    {#if provider}
      <div class="field">
        <label for={id + "-model"}>Model</label>
        {#if known.length || inventory}
          <select id={id + "-model"} bind:value={model} disabled={busy}>
            {#if !model || !options.includes(model)}<option value={model}
                >{model || "Choose a model"}</option
              >{/if}
            {#each options as name}<option value={name}>{name}</option>{/each}
          </select>
        {:else}
          <input
            id={id + "-model"}
            bind:value={model}
            disabled={busy}
            maxlength="1024"
            spellcheck="false"
          />
        {/if}
      </div>
      <button class="cp-action" disabled={busy} on:click={() => action(check)}
        >Load available models</button
      >
      {#if inventory?.length === 0}<p role="status">
          No supported models were listed by this provider.
        </p>{/if}
    {:else}
      <p>
        Currently selected for new chats: <strong
          >{settings.profiles[settings.active].model}</strong
        >
      </p>
    {/if}
  {:else if busy}
    <p role="status">Loading model settings…</p>
  {:else}
    <button class="cp-action" on:click={() => action(load)}
      >Reload settings</button
    >
  {/if}
  {#if error}<p role="alert">{error}</p>{/if}
  <svelte:fragment slot="footer">
    <button class="cp-action" disabled={busy} on:click={onClose}>Cancel</button>
    <button
      class="cp-action primary"
      disabled={busy || !settings || (!!provider && !model.trim())}
      on:click={() => action(save)}>Save</button
    >
  </svelte:fragment>
</ShelfDialog>

<style>
  p {
    margin: 14px 0;
    color: var(--ke-text-secondary);
  }
  .field {
    display: grid;
    gap: 6px;
    margin: 16px 0;
  }
  select,
  input {
    width: 100%;
    box-sizing: border-box;
    padding: 4px 8px;
    color: var(--ke-text-primary);
    background: var(--ke-surface-inset);
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-md);
    font: inherit;
  }
  select {
    min-height: var(--ke-control-height);
  }
  input {
    min-height: 34px;
  }
</style>
