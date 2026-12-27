<script lang="ts">
  import { onMount } from "svelte";
  import { request } from "$lib/api/client";
  import type {
    PictureSettings,
    PictureProvider,
    PictureMode,
    ModelSettings,
  } from "$lib/api/wire.generated";
  import ProviderKey from "../settings/ProviderKey.svelte";
  import { examples, providerNames, message } from "./pictures";
  export let disabled = false;
  export let showPictures = 0;
  let section: HTMLDetailsElement;
  $: if (section && showPictures) {
    section.open = true;
    requestAnimationFrame(() => section?.scrollIntoView?.({ block: "start" }));
  }
  export let busy = false;
  export let models: ModelSettings | null = null;
  export let receive: (models: ModelSettings) => void;
  let saved: PictureSettings | null = null;
  let provider: PictureProvider = "openrouter",
    mode: PictureMode = "off",
    model = "",
    key = "",
    error = "",
    notice = "";
  async function run(action: () => Promise<void>) {
    if (busy) return;
    busy = true;
    error = notice = "";
    try {
      await action();
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }
  async function load() {
    saved = await request("pictures.settings", {});
    provider = saved.provider;
    model = saved.model;
    // Nothing saved yet: offer the automatic mode. It is off until Save.
    mode = saved.revision === 0 ? "automatic" : saved.mode;
  }
  onMount(() => {
    void run(load);
  });
  function selectProvider(p: PictureProvider) {
    provider = p;
    key = notice = error = "";
    model = provider === saved?.provider ? saved.model : examples[provider][0];
    if (provider === "google")
      void run(async () => {
        saved = await request("pictures.key", { action: "reload" });
      });
  }
  function changeKey(action: "save" | "remove") {
    void run(async () => {
      const args =
        action === "save" ? { action, api_key: key.trim() } : { action };
      key = "";
      if (provider === "google") saved = await request("pictures.key", args);
      else {
        receive(await request("models.key", { ...args, provider }));
        saved = await request("pictures.settings", {});
      }
      notice = action === "save" ? "API key saved." : "API key removed.";
    });
  }
  $: status =
    provider === "google"
      ? saved?.connected.includes("google")
        ? "saved"
        : "missing"
      : (models?.key_statuses[provider] ?? "missing");
  function save() {
    if (!saved) return;
    const revision = saved.revision;
    void run(async () => {
      saved = await request("pictures.configure", {
        revision,
        mode,
        provider,
        model: model.trim(),
      });
      model = saved.model;
      notice =
        mode === "off"
          ? "Picture generation is off. Your Gallery is still available."
          : "Picture settings saved. Your chat model stays the same.";
    });
  }
</script>

<details class="picture-settings" bind:this={section}>
  <summary
    >Image generation <span
      >{saved?.mode === "off"
        ? "Off"
        : saved
          ? providerNames[saved.provider]
          : ""}</span
    ></summary
  >
  {#if saved}
    <p>
      Use a separate model to make pictures in any chat or in Gallery. The image
      provider receives the picture instructions and any original selected for
      editing. When enabled, your chat model can look up instructions and dates
      for pictures made in that chat. Vision models can request small previews.
      Generation and image input may cost money.
    </p>
    <fieldset disabled={disabled || busy}>
      <label
        >Picture requests
        <select bind:value={mode} on:change={() => (notice = "")}>
          <option value="off">Off</option>
          <option value="automatic">Start new pictures automatically</option>
          <option value="review">Review chat requests before sending</option>
        </select>
      </label>
      {#if mode === "automatic"}<p class="warning">
          Chat tools can spend credits and send instructions without asking.
          Edits still require review.
        </p>{/if}
      <label
        >Image provider
        <select
          value={provider}
          on:change={(e) =>
            selectProvider(e.currentTarget.value as PictureProvider)}
        >
          {#each Object.entries(providerNames) as [id, label]}<option value={id}
              >{label}</option
            >{/each}
        </select>
      </label>
      <label
        >Image model
        <input
          list="image-models"
          bind:value={model}
          placeholder={examples[provider][0]}
          on:input={() => (notice = "")}
          maxlength="160"
          spellcheck="false"
          autocomplete="off"
        />
        <datalist id="image-models"
          >{#each examples[provider] as slug}<option value={slug}
            ></option>{/each}</datalist
        >
      </label>
      <p>
        Choose an example or enter a model ID from {providerNames[provider]}. {provider ===
        "openai"
          ? "Pictures use your OpenAI API key, billed per use. The ChatGPT plan does not cover them."
          : ""}
      </p>
      {#if provider === "google" || status === "missing" || status === "unavailable"}
        <ProviderKey
          label={providerNames[provider]}
          {status}
          disabled={disabled || busy}
          bind:key
          note={provider === "google"
            ? "Use a Gemini API key."
            : "This key is shared with the same provider in Models. Saving it here leaves the chat selection unchanged."}
          onSave={() => changeKey("save")}
          onRemove={() => changeKey("remove")}
        />
      {:else}
        <p>{providerNames[provider]} uses the API key from Models.</p>
      {/if}
      <button
        type="button"
        class="save"
        disabled={mode !== "off" &&
          (!model.trim() || !["saved", "session"].includes(status))}
        on:click={save}>Save picture settings</button
      >
    </fieldset>
  {:else if error}<button type="button" on:click={() => run(load)}
      >Reload</button
    >{/if}
  {#if error}<p role="alert">{error}</p>{/if}
  {#if notice}<p role="status">{notice}</p>{/if}
</details>

<style>
  .picture-settings {
    border-top: 1px solid var(--ke-border);
    margin-top: 16px;
    padding: 14px 0;
  }
  summary {
    font-size: var(--ke-text-sm);
    font-weight: 550;
    cursor: pointer;
  }
  summary span {
    color: var(--ke-text-secondary);
    font-weight: 400;
    margin-left: 6px;
  }
  fieldset {
    display: grid;
    min-width: 0;
    border: 0;
    padding: 0;
    margin: 0;
    gap: 12px;
  }
  label {
    display: grid;
    gap: 6px;
    font-size: var(--ke-text-sm);
  }
  select,
  input {
    font: inherit;
    width: 100%;
    min-width: 0;
    box-sizing: border-box;
    color: var(--ke-text-primary);
    background: var(--ke-control-bg);
    border-radius: var(--ke-radius-sm);
    border: 1px solid var(--ke-border);
    padding: 8px;
  }
  p {
    font-size: var(--ke-text-sm);
    color: var(--ke-text-secondary);
    line-height: 1.55;
  }
  fieldset p {
    margin: 0;
  }
  .save {
    justify-self: start;
    padding: 8px 14px;
    border: 0;
    border-radius: var(--ke-control-radius);
    background: var(--ke-accent);
    color: var(--ke-on-accent);
    cursor: pointer;
  }
  button:disabled {
    opacity: 0.55;
  }
  [role="alert"],
  .warning {
    color: var(--ke-danger);
  }
</style>
