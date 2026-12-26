<script lang="ts">
  import { choiceSelect } from "$lib/design/choice-select";
  import { onMount, onDestroy } from "svelte";
  import { request } from "$lib/api/client";
  import type {
    ModelSettings,
    Profile,
    Provider,
  } from "$lib/api/wire.generated";
  import ChatGPTConnection from "./ChatGPTConnection.svelte";
  import ProviderKey from "./ProviderKey.svelte";
  import { CREDENTIAL_PROVIDERS } from "$lib/api/wire.generated";
  import {
    isReady,
    level,
    missing,
    modelOptions,
    ordered,
    thinkingFor,
    unlevel,
    type Connected,
    type ModelList,
  } from "./model-choice";

  export let ownerBusy = false;
  export let busy = false;
  export let onChanged: () => Promise<void> = async () => {};
  let saved: ModelSettings | null = null;
  // The fields below the pick edit copies; a field is saved when it changes.
  let drafts: Record<Provider, Profile> | null = null;
  // The provider the page shows. It is the one in use, except while one was
  // picked that is not set up yet: that one is shown, with what it needs,
  // and comes into use once it has it.
  let shown: Provider | "" = "";
  let picked = { provider: "" as Provider | "", model: "", thinking: "off" };
  // Secret entry stays only in this component, its key field and the private
  // native request. Never use localStorage, mutation journals, profile drafts
  // or URL state.
  let key = "";
  let error = "";
  // What the last look at a provider's model list found wrong, and for whom.
  let trouble = "";
  let troubleFor: Provider | null = null;
  let lists: Partial<Record<Provider, ModelList>> = {};
  let looks = 0;
  // Providers already asked because their model field was used.
  const asked = new Set<Provider>();
  let chatgptConnected: Connected = null;
  // The local sign-in state could not be read; the sign-in panel reports why.
  let chatgptUnread = false;
  // Something happened that can make the shown provider usable: "look" also
  // reads its model list, "adopt" only takes it into use.
  let arrived: "" | "adopt" | "look" = "";
  // Where the shown provider's sign-in or key is: in view while it is still
  // needed, under Advanced once it is set up. Decided when the provider comes
  // into view and kept, so nothing moves while someone signs in.
  let placedFor: Provider | "" = "";
  let accessFirst = false;
  $: disabled = busy || ownerBusy;
  $: providers = saved ? ordered(saved.providers) : [];
  $: descriptor = saved?.providers.find((item) => item.id === shown);
  $: current = saved && shown ? saved.profiles[shown] : null;
  $: capacity = descriptor?.models.find(
    (item) => item.model === current?.model,
  )?.context_window;
  $: inUse = !!saved && shown === saved.active;
  $: ready =
    !!saved && !!descriptor && isReady(descriptor, saved, chatgptConnected);
  $: inUseLabel = saved?.providers.find(
    (item) => item.id === saved?.active,
  )?.label;
  $: options =
    descriptor && current
      ? modelOptions(descriptor, current, lists[descriptor.id])
      : [];
  $: thinkingOptions =
    descriptor && current ? thinkingFor(descriptor, current.model) : [];
  $: keyStatus = (saved && shown && saved.key_statuses[shown]) || "missing";
  // Known from saved state alone, so the page says it without asking anyone.
  $: unset =
    saved && descriptor ? missing(descriptor, saved, chatgptConnected) : "";
  $: if (saved && descriptor && placedFor !== descriptor.id) {
    const known =
      descriptor.id === "chatgpt"
        ? chatgptConnected !== null || chatgptUnread
        : saved.key_statuses[descriptor.id] !== "loading";
    if (known) {
      placedFor = descriptor.id;
      accessFirst = !isReady(descriptor, saved, chatgptConnected);
    }
  }
  $: placed = !!descriptor && placedFor === descriptor.id;
  $: if (arrived && !disabled) {
    const check = arrived === "look";
    arrived = "";
    queueMicrotask(() => void arrive(check));
  }

  function show() {
    if (!saved) return;
    if (!shown || !saved.profiles[shown]) shown = saved.active;
    const profile = saved.profiles[shown];
    picked = {
      provider: shown,
      model: profile.model,
      thinking: level(profile.thinking_level),
    };
  }
  function receive(value: ModelSettings, fields = true) {
    saved = value;
    if (fields || !drafts) {
      drafts = structuredClone(value.profiles);
      show();
    }
  }
  async function run(action: () => Promise<void>, readOnly = false) {
    // Reading saved local profiles is safe during foreground work. Blocking the
    // initial read would leave this retained panel empty even after work ends.
    if (busy || (ownerBusy && !readOnly)) return;
    busy = true;
    error = "";
    try {
      await action();
    } catch (caught) {
      error =
        caught instanceof Error
          ? caught.message
          : "The model settings operation could not be confirmed.";
    } finally {
      busy = false;
    }
  }
  async function reload() {
    await run(async () => receive(await request("models.read", {})), true);
  }
  /** One save, with the provider new conversations use. A pick is this and
   * nothing more: no separate save, check or selection step. */
  async function apply(profile: Profile, active: Provider) {
    if (!saved) return false;
    const revision = saved.revision;
    let done = false;
    await run(async () => {
      try {
        receive(
          await request("models.save", {
            profile: structuredClone(profile),
            active,
            expected_revision: revision,
          }),
        );
        done = true;
      } catch (caught) {
        // A save that failed or could not be confirmed is never sent again.
        // What is saved is read back, so the fields show it.
        try {
          receive(await request("models.read", {}));
        } catch {
          show();
        }
        throw caught;
      }
      await onChanged();
    });
    if (!done) {
      if (saved) drafts = structuredClone(saved.profiles);
      show();
    }
    return done;
  }
  /** The provider a save names as the one in use: the shown one when it can
   * answer, otherwise the one already in use. */
  function used(): Provider {
    return ready && shown ? shown : saved!.active;
  }
  /** Back to the provider in use, after a switch that did not happen. */
  function fallBack() {
    if (!saved) return;
    shown = saved.active;
    show();
  }
  /** Ask the provider for its model list. Nothing is generated. This is the
   * connection check; it reports only when something is wrong. */
  async function look(id: Provider) {
    if (!saved) return;
    const provider = saved.providers.find((item) => item.id === id);
    // Without its key or sign-in the answer is known; the page says so already.
    if (!provider || missing(provider, saved, chatgptConnected)) return;
    const turn = ++looks;
    const profile = structuredClone(saved.profiles[id]);
    trouble = "";
    troubleFor = id;
    try {
      const result = await request("models.check", { profile });
      if (turn !== looks) return;
      lists = {
        ...lists,
        [id]: {
          models: result.models,
          choices: result.choices ?? [],
          hasMore: result.has_more,
        },
      };
      if (!result.model_available)
        trouble = `${profile.model} is not in this ${id === "chatgpt" ? "account’s" : "key’s"} model list.`;
    } catch (caught) {
      if (turn !== looks) return;
      // Work that started meanwhile is no fault of the provider.
      if ((caught as { code?: string } | null)?.code === "busy") return;
      trouble =
        caught instanceof Error
          ? caught.message
          : "The model list could not be read.";
    }
  }
  /** The shown provider may have just become usable. If it is not in use
   * yet, it is taken into use: one attempt, never repeated by itself. */
  async function arrive(check: boolean) {
    if (!saved || !shown) return;
    const id = shown;
    const provider = saved.providers.find((item) => item.id === id);
    if (!provider || !isReady(provider, saved, chatgptConnected)) return;
    if (id !== saved.active) {
      if (await apply(saved.profiles[id], id)) void look(id);
      else fallBack();
    } else if (check) void look(id);
  }
  // Each handler takes what was picked from the control itself, so it does
  // not depend on the order in which the binding and the handler run.
  async function pickProvider(value: string) {
    const provider = saved?.providers.find((item) => item.id === value);
    if (!saved || !provider || provider.id === shown) return;
    const id = provider.id;
    key = "";
    error = "";
    if (!isReady(provider, saved, chatgptConnected) || id === saved.active) {
      // Not set up: what it needs is shown and nothing is switched. Or the
      // one in use again, after looking at another: nothing to save.
      shown = id;
      show();
      // A keyring that could not be read is read again for the one picked.
      if (saved.key_statuses[id] === "unavailable") void changeKey("reload");
      return;
    }
    shown = id;
    if (await apply(saved.profiles[id], id)) void look(id);
    else fallBack();
  }
  async function pickModel(model: string) {
    if (!saved || !current || !descriptor || !model || model === current.model)
      return;
    const choices = thinkingFor(descriptor, model);
    const kept =
      !choices.length ||
      choices.some((option) => option === level(current!.thinking_level));
    const id = descriptor.id;
    if (
      await apply(
        {
          ...current,
          model,
          thinking_level: kept ? current.thinking_level : unlevel(choices[0]),
        },
        used(),
      )
    )
      void look(id);
  }
  async function pickThinking(option: string) {
    if (!saved || !current || !option) return;
    if (option === level(current.thinking_level)) return;
    await apply({ ...current, thinking_level: unlevel(option) }, used());
  }
  /** The first use of the model field asks once for what Kejtu does not hold
   * itself: the models of a provider it knows none for, and the names and
   * availability a plan gives its models. */
  function wantList() {
    if (!saved || !descriptor || disabled || lists[descriptor.id]) return;
    if (
      descriptor.models.length &&
      descriptor.id !== "chatgpt" &&
      descriptor.id !== "greenpt"
    )
      return;
    if (asked.has(descriptor.id)) return;
    if (!isReady(descriptor, saved, chatgptConnected)) return;
    asked.add(descriptor.id);
    void look(descriptor.id);
  }
  /** Tells when a field is used. Moving through it with Tab is not a use,
   * so that alone asks no provider for anything. */
  function fieldUse(node: HTMLElement, callback: () => void) {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Tab" && event.key !== "Shift") callback();
    };
    node.addEventListener("pointerdown", callback);
    node.addEventListener("keydown", onKey);
    return {
      destroy() {
        node.removeEventListener("pointerdown", callback);
        node.removeEventListener("keydown", onKey);
      },
    };
  }
  /** A changed setting of the shown provider is saved at once. */
  async function saveField() {
    if (!saved || !drafts || !shown) return;
    const id = shown;
    const profile = drafts[id];
    const before = saved.profiles[id];
    if (JSON.stringify(profile) === JSON.stringify(before)) return;
    const renamed = profile.model !== before.model;
    if ((await apply(profile, used())) && renamed) void look(id);
  }
  async function changeKey(action: "save" | "remove" | "reload") {
    const provider = CREDENTIAL_PROVIDERS.find((item) => item === shown);
    if (!provider) return;
    await run(async () => {
      const value =
        action === "save"
          ? { action, provider, api_key: key.trim() }
          : { action, provider };
      key = "";
      receive(await request("models.key", value), false);
      // Another key may see another list.
      looks++;
      const { [provider]: _old, ...rest } = lists;
      lists = rest;
      asked.delete(provider);
      if (troubleFor === provider) trouble = "";
      // A new key is checked at once; a provider that was waiting for its
      // key comes into use.
      if (action === "save") arrived = "look";
      else if (action === "reload") arrived = arrived || "adopt";
    }, action === "reload");
  }
  function connected(value: boolean) {
    // The plan was picked before its sign-in was known or done.
    if (value && chatgptConnected !== true && shown === "chatgpt" && !inUse)
      arrived = arrived || "adopt";
    chatgptConnected = value;
  }
  function signedIn() {
    // Another account may see another list.
    const { chatgpt: _old, ...rest } = lists;
    lists = rest;
    asked.delete("chatgpt");
    if (troubleFor === "chatgpt") trouble = "";
    arrived = "look";
  }
  function keyNote(id: Provider) {
    if (id === "greenpt")
      return "Use a GreenPT key for the EU endpoint. A Pro Max plan key covers GLM 5.3 Flash. An API credits key can use both GLM models.";
    return id === "openai"
      ? "Use an OpenAI API key. Usage is billed to your API account."
      : id === "anthropic"
        ? "Use an Anthropic API key scoped to one workspace. Usage is billed to your API account, separately from a Claude subscription."
        : "";
  }
  onMount(() => {
    let mounted = true;
    void reload().then(async () => {
      // A local read of the sign-in state; no provider is contacted.
      if (!mounted || !saved?.providers.some((item) => item.id === "chatgpt"))
        return;
      try {
        const state = await request("models.chatgpt.read", {});
        if (mounted && chatgptConnected === null)
          chatgptConnected =
            state.accounts.find((account) => account.id === state.active)
              ?.status === "connected";
      } catch {
        chatgptUnread = true;
      }
    });
    // Only while startup keyring restoration is pending; this reads local
    // status and never checks a provider or leaves periodic model traffic.
    const timer = setInterval(() => {
      if (!Object.values(saved?.key_statuses ?? {}).includes("loading")) {
        clearInterval(timer);
        return;
      }
      if (!busy)
        void request("models.read", {})
          .then((value) => {
            if (!mounted || busy) return;
            receive(value, false);
            // The picked provider's key may have been restored meanwhile.
            arrived = arrived || "adopt";
          })
          .catch(() => {});
    }, 1000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  });
  onDestroy(() => {
    key = "";
    busy = false;
  });
</script>

<div class="models-panel">
  <h2 class="settings-title">Models</h2>
  <p class="muted">
    New conversations use the model chosen here. Existing conversations keep
    their own.
  </p>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  {#if !saved && busy}<p role="status">Loading saved model settings…</p>{/if}
  {#if !saved && !busy && error}
    <button type="button" on:click={reload}>Read settings again</button>
  {/if}
  {#if ownerBusy && !busy}
    <p class="muted">Model changes are available when current work finishes.</p>
  {/if}
  {#if saved && current && descriptor && drafts && shown}
    <h3 id="models-new-conversations">New conversations</h3>
    <fieldset
      {disabled}
      class="choice"
      aria-labelledby="models-new-conversations"
    >
      <label
        >Provider<select
          name="provider"
          use:choiceSelect={picked.provider}
          bind:value={picked.provider}
          on:change={(event) => pickProvider(event.currentTarget.value)}
        >
          {#each providers as item (item.id)}<option value={item.id}
              >{item.label}</option
            >{/each}
        </select></label
      >
      <label use:fieldUse={wantList}
        >Model<select
          name="model"
          use:choiceSelect={picked.model}
          bind:value={picked.model}
          on:change={(event) => pickModel(event.currentTarget.value)}
        >
          {#each options as item (item.model)}<option
              value={item.model}
              disabled={item.disabled}>{item.label}</option
            >{/each}
        </select></label
      >
      {#if thinkingOptions.length}
        <label
          >Thinking<select
            name="thinking"
            use:choiceSelect={picked.thinking}
            bind:value={picked.thinking}
            on:change={(event) => pickThinking(event.currentTarget.value)}
          >
            {#each thinkingOptions as option (option)}<option value={option}
                >{option.charAt(0).toUpperCase() + option.slice(1)}</option
              >{/each}
          </select></label
        >
      {/if}
    </fieldset>
    {#if !inUse && !ready}
      <p class="muted line">
        {unset || `${descriptor.label} is not ready yet.`}
        New conversations stay on {inUseLabel} until then.
        {#if keyStatus === "unavailable"}
          <button
            type="button"
            class="quiet"
            disabled={busy}
            on:click={() => changeKey("reload")}>Try again</button
          >
        {/if}
      </p>
    {:else if unset}
      <p class="error line">
        {unset}
        {#if keyStatus === "unavailable"}
          <button
            type="button"
            class="quiet"
            disabled={busy}
            on:click={() => changeKey("reload")}>Try again</button
          >
        {/if}
      </p>
    {:else if trouble && troubleFor === shown}
      <p class="error line" role="alert">
        {trouble}
        <button
          type="button"
          class="quiet"
          {disabled}
          on:click={() => shown && look(shown)}>Try again</button
        >
      </p>
    {/if}
    {#if placed && accessFirst}
      <div class="access">
        {#if descriptor.id === "chatgpt"}
          <ChatGPTConnection
            bind:busy
            {disabled}
            onStatus={connected}
            onConnected={async () => signedIn()}
          />
        {:else if descriptor.credential_required}
          <ProviderKey
            label={descriptor.label}
            status={keyStatus}
            note={keyNote(descriptor.id)}
            {disabled}
            bind:key
            onSave={() => changeKey("save")}
            onRemove={() => changeKey("remove")}
          />
        {/if}
      </div>
    {/if}
    <fieldset {disabled} class="basic">
      <legend>{descriptor.label} settings</legend>
      {#if descriptor.editable_endpoint}
        <label
          >Ollama address<input
            type="url"
            bind:value={drafts[shown].endpoint}
            on:change={saveField}
            spellcheck="false"
          /></label
        >
      {/if}
      <label
        >Context window<input
          type="number"
          min="1"
          step="1"
          bind:value={drafts[shown].context_limit}
          on:change={saveField}
        /></label
      >
      {#if capacity}
        <p class="line" class:error={drafts[shown].context_limit > capacity}>
          {drafts[shown].context_limit > capacity
            ? "Above the model’s advertised window of"
            : "Model capacity"}
          {capacity.toLocaleString()} tokens
        </p>
      {/if}
      {#if descriptor.keep_loaded}<label class="checkbox"
          ><input
            type="checkbox"
            bind:checked={drafts[shown].keep_loaded}
            on:change={saveField}
          /> Keep model loaded</label
        >{/if}
    </fieldset>
  {/if}
  <details class="advanced">
    <summary>Advanced</summary>
    {#if saved && current && descriptor && drafts && shown}
      <fieldset {disabled}>
        <legend>{descriptor.label} advanced settings</legend>
        <div class="fields">
          <label>
            Output tokens per model call (includes thinking)
            <input
              type="number"
              min="1"
              step="1"
              bind:value={drafts[shown].generation_limit}
              on:change={saveField}
            />
          </label>
          <label>
            Fallback time limit (seconds)
            <input
              type="number"
              min="1"
              max="86400"
              bind:value={drafts[shown].timeout_seconds}
              on:change={saveField}
            />
          </label>
        </div>
        <p class="muted">
          Kejtu reserves this many tokens in the context window each time it
          asks the model. A message with several tool steps can make several
          model calls. The operation and time limits for the whole message are
          under Limits per message below.
        </p>
        {#if descriptor.id === "chatgpt"}<p class="muted">
            ChatGPT reports output usage when the call finishes. It can generate
            more than this limit. If the count is missing or too high, Kejtu
            stops before running tools from that response.
          </p>{/if}
        <p class="muted">
          The fallback time applies when a chat or background job has no
          explicit time limit.
        </p>
        <!-- Only where Kejtu holds no list of its own: a name outside a list it
             holds is refused, so there the field could only repeat the list. -->
        {#if !descriptor.models.length}
          <label
            >Model name<input
              bind:value={drafts[shown].model}
              on:change={saveField}
              spellcheck="false"
            /></label
          >
          <p class="muted">
            For a model the list above does not offer. Type its exact name.
          </p>
        {/if}
      </fieldset>
      {#if placed && !accessFirst}
        <div class="access">
          {#if descriptor.id === "chatgpt"}
            <ChatGPTConnection
              bind:busy
              {disabled}
              onStatus={connected}
              onConnected={async () => signedIn()}
            />
          {:else if descriptor.credential_required}
            <ProviderKey
              label={descriptor.label}
              status={keyStatus}
              note={keyNote(descriptor.id)}
              {disabled}
              bind:key
              onSave={() => changeKey("save")}
              onRemove={() => changeKey("remove")}
            />
          {/if}
        </div>
      {/if}
    {/if}
    <div class="limits"><slot name="limits" /></div>
  </details>
</div>

<style>
  .models-panel {
    max-width: 680px;
    font: inherit;
  }
  .muted {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  fieldset {
    border: 0;
    padding: 0;
    margin: 0;
    min-width: 0;
  }
  legend {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 20px;
    font-size: var(--ke-text-sm);
  }
  input,
  select {
    box-sizing: border-box;
    width: 100%;
    min-width: 0;
  }
  .choice {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr) minmax(0, 0.8fr);
    gap: 0 16px;
  }
  .models-panel .choice label {
    margin-bottom: 0;
  }
  .models-panel .line {
    margin: 12px 0 0;
  }
  .models-panel .quiet {
    min-height: 0;
    margin-left: 8px;
    padding: 0;
    border: 0;
    border-radius: 0;
    background: none;
    color: var(--ke-text-primary);
    font-size: inherit;
    text-decoration: underline;
    text-decoration-color: var(--ke-border-strong);
    text-underline-offset: 3px;
  }
  .models-panel .quiet:hover:not(:disabled) {
    background: none;
    text-decoration-color: currentColor;
  }
  .basic,
  .access {
    margin-top: 24px;
  }
  /* Advanced follows the last basic field closely: it continues the list. */
  .models-panel fieldset.basic {
    margin-bottom: 0;
  }
  .models-panel .basic > label:last-child {
    margin-bottom: 8px;
  }
  /* The sign-in panel frames itself for a page of its own. Here it is one
     block among others, with one rule above it like the key block. */
  .models-panel .access > :global(.connection) {
    margin: 0;
    padding: 24px 0 0;
    border-bottom: 0;
  }
  .models-panel .access > :global(.connection > h3:first-child) {
    margin-top: 0;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0 20px;
  }
  .advanced {
    margin: 4px 0 20px;
  }
  .advanced summary {
    cursor: pointer;
    font-size: var(--ke-text-sm);
  }
  .advanced[open] summary {
    margin-bottom: 16px;
  }
  .limits {
    margin-top: 28px;
    padding-top: 20px;
    border-top: 1px solid var(--ke-border);
  }
  .limits:empty {
    display: none;
  }
  .limits > :global(* > h3:first-child) {
    margin-top: 0;
  }
  .checkbox {
    flex-direction: row;
    align-items: center;
  }
  .checkbox input {
    width: auto;
  }
  .error {
    color: var(--ke-danger);
    font-size: var(--ke-text-sm);
  }
  @media (max-width: 680px) {
    .fields,
    .choice {
      grid-template-columns: 1fr;
    }
    .models-panel .choice label {
      margin-bottom: 16px;
    }
  }
</style>
