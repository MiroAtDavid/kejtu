<script lang="ts">
  import { onMount } from "svelte";
  import { request } from "$lib/api/client";
  import type {
    PreferenceChoice,
    PreferenceSettings,
  } from "$lib/api/wire.generated";
  import { choiceSelect } from "$lib/design/choice-select";
  import Notebook from "./Notebook.svelte";

  export let busy = false;
  export let locked = false;
  export let conversation = "";
  export let onRemoved: () => void = () => {};
  const maxWords = 300;
  const maxBytes = 6144;
  let removing: PreferenceChoice | null = null;
  let expanded = "";
  let saved: PreferenceSettings | null = null;
  let strength: PreferenceSettings["strength"] = "balanced";
  let loading = true;
  let uncertain = false;
  let error = "";
  let notice = "";
  let destroyed = false;
  let choices: PreferenceChoice[] | null = null;
  let cursor: string | null = null;
  let original: string[] = [];
  let selected: string[] = [];
  $: changed = selected.join() !== original.join();
  $: dirty = saved !== null && (strength !== saved.strength || changed);
  $: locked = loading || uncertain || dirty || !!removing;
  $: checked = (choices ?? []).filter((item) =>
    selected.includes(item.revision_id),
  );
  $: words = checked.reduce((count, item) => count + item.words, 0);
  $: bytes = checked.reduce(
    (count, item) => count + new TextEncoder().encode(item.text).length,
    0,
  );
  $: over = words > maxWords || bytes > maxBytes;

  function closeChoices() {
    expanded = "";
    choices = null;
    cursor = null;
    original = [];
    selected = [];
  }

  function finishRemoval(deleted: boolean) {
    removing = null;
    closeChoices();
    if (deleted) onRemoved();
    void showChoices();
    if (deleted) notice = "Preference and its notebook revisions removed.";
  }

  async function showChoices() {
    if (!saved || !conversation || busy || loading || uncertain) return;
    loading = true;
    error = notice = "";
    try {
      const page = await request("preferences.read", {
        conversation,
        ...(cursor ? { cursor } : {}),
      });
      if (destroyed) return;
      if (page.revision !== saved.revision) {
        error = "Preferences changed. Reload the saved setting.";
        return;
      }
      if (!choices) {
        choices = page.always ?? [];
        original = choices.map((item) => item.revision_id);
        selected = [...original];
      }
      choices = [...choices, ...(page.choices ?? [])];
      cursor = page.next_cursor ?? null;
    } catch (caught) {
      if (!destroyed) error = String(caught);
    } finally {
      if (!destroyed) loading = false;
    }
  }

  async function load() {
    loading = true;
    error = "";
    try {
      const value = await request("preferences.read", {});
      if (destroyed) return;
      closeChoices();
      saved = value;
      strength = value.strength;
      if (uncertain) notice = "Saved setting checked. Nothing was retried.";
      uncertain = false;
    } catch (caught) {
      if (!destroyed) error = String(caught);
    } finally {
      if (!destroyed) loading = false;
    }
  }
  async function save() {
    if (!saved || !dirty || over || loading || busy || uncertain) return;
    loading = true;
    error = "";
    notice = "";
    try {
      const value = await request("preferences.save", {
        strength,
        expected_revision: saved.revision,
        ...(changed ? { conversation, always: selected } : {}),
      });
      if (destroyed) return;
      saved = value;
      strength = value.strength;
      closeChoices();
      notice = "Preference recall updated for future replies.";
    } catch (caught) {
      if (!destroyed) {
        uncertain = true;
        error = `${String(caught)} Reload the saved setting before trying again.`;
      }
    } finally {
      if (!destroyed) loading = false;
    }
  }
  onMount(() => {
    void load();
    return () => {
      destroyed = true;
    };
  });
</script>

<section aria-label="Preference recall" class="preference-recall">
  {#if removing}
    <Notebook
      conversationId={conversation}
      removalTarget={removing}
      {busy}
      onRemoved={() => finishRemoval(true)}
      onCancelRemoval={() => finishRemoval(false)}
    />
  {:else}
    <h3>Preference recall</h3>
    <p class="muted">
      Match saved preferences to the task. Subtle skips uncertain matches. Your
      current request takes priority.
    </p>
    <div class="preference-controls">
      <label>
        Recall sensitivity
        <select
          use:choiceSelect={strength}
          bind:value={strength}
          disabled={loading || busy || uncertain || !saved}
        >
          <option value="off">Off</option>
          <option value="subtle">Subtle</option>
          <option value="balanced">Balanced</option>
          <option value="broader">Broader</option>
        </select>
      </label>
      <button
        disabled={!dirty || over || loading || busy || uncertain}
        on:click={save}>Save preference recall</button
      >
      {#if dirty && !uncertain}
        <button
          disabled={loading}
          on:click={() => {
            if (saved) strength = saved.strength;
            selected = [...original];
          }}>Discard change</button
        >
      {/if}
      {#if error || uncertain}<button disabled={loading || busy} on:click={load}
          >Reload saved setting</button
        >{/if}
    </div>
    {#if conversation}
      <button
        class="always"
        aria-expanded={choices !== null}
        disabled={!saved || loading || busy || uncertain || changed}
        on:click={() => (choices ? closeChoices() : showChoices())}
        >Always preferences</button
      >
      {#if choices}
        <div class="selection">
          <div class="summary">
            <strong>Use in every chat with memory</strong>
            <span aria-live="polite">{words} / {maxWords} words</span>
          </div>
          {#if choices.length}
            <p class="muted">
              {#if dirty}
                Save or discard changes before deleting a note.
              {:else}
                Select a title to read it. Uncheck to keep the note for relevant
                tasks.
              {/if}
            </p>
            <div class="choices">
              {#each choices as item (item.revision_id)}
                {@const title = item.title || item.text}
                <div class="choice">
                  <input
                    type="checkbox"
                    aria-label={title}
                    value={item.revision_id}
                    bind:group={selected}
                    disabled={loading || busy || uncertain}
                  />
                  <button
                    class="title"
                    aria-expanded={expanded === item.revision_id}
                    on:click={() =>
                      (expanded =
                        expanded === item.revision_id ? "" : item.revision_id)}
                    >{title}</button
                  >
                  <span class="muted"
                    >{item.words} {item.words === 1 ? "word" : "words"}</span
                  >
                  <button
                    class="delete"
                    aria-label={`Delete ${title}`}
                    title="Delete from notebook"
                    disabled={dirty || loading || busy || uncertain}
                    on:click={() => (removing = item)}>Delete</button
                  >
                  {#if expanded === item.revision_id}
                    <div class="text">{item.text}</div>
                  {/if}
                </div>
              {/each}
            </div>
          {:else if !cursor}
            <p class="muted">
              No eligible notes yet. Ask Kejtu to save a short, general
              preference.
            </p>
          {/if}
          {#if cursor}
            <button
              disabled={busy || loading || uncertain}
              on:click={showChoices}>Show more</button
            >
          {/if}
          {#if over}
            <p role="alert">
              Deselect or shorten a preference to fit {words > maxWords
                ? `${maxWords} words`
                : `${maxBytes.toLocaleString("en-US")} bytes`}.
            </p>
          {/if}
        </div>
      {/if}
    {:else}
      <p class="muted">Open a chat with memory to choose Always preferences.</p>
    {/if}
    {#if strength === "off"}
      <p class="muted">
        Off pauses automatic preferences, including Always. Ordinary memory and
        explicit searches stay available.
      </p>
    {/if}
    {#if notice}<p role="status">{notice}</p>{/if}
    {#if error}<p role="alert">{error}</p>{/if}
  {/if}
</section>

<style>
  .preference-recall {
    margin: 24px 0;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--ke-border);
  }
  h3 {
    font-size: var(--ke-text-base);
    font-weight: 500;
  }
  p {
    font-size: var(--ke-text-xs);
    line-height: 1.6;
  }
  .muted {
    color: var(--ke-text-secondary);
  }
  .preference-controls {
    display: flex;
    gap: 12px;
    align-items: end;
    flex-wrap: wrap;
  }
  label {
    margin: 0;
    display: grid;
    gap: 8px;
    font-size: var(--ke-text-xs);
    min-width: 190px;
  }
  .always {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 0;
    margin-top: 12px;
    color: inherit;
    font-size: var(--ke-text-xs);
    background: none;
    border: 0;
  }
  .always::before {
    content: "";
    width: 6px;
    height: 6px;
    margin: 0 4px;
    border-right: 1.5px solid currentColor;
    border-bottom: 1.5px solid currentColor;
    transform: rotate(-45deg);
  }
  .always[aria-expanded="true"]::before {
    transform: rotate(45deg);
  }
  .selection {
    margin-top: 6px;
    padding: 12px 14px;
    border: 1px solid var(--ke-border);
    border-radius: 8px;
    font-size: var(--ke-text-xs);
  }
  .summary {
    display: flex;
    justify-content: space-between;
    gap: 6px;
    flex-wrap: wrap;
  }
  .summary span {
    font-variant-numeric: tabular-nums;
  }
  .choices {
    max-height: 16rem;
    overflow: auto;
  }
  .choice {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto;
    gap: 4px 10px;
    align-items: center;
    font-variant-numeric: tabular-nums;
  }
  .choice + .choice {
    border-top: 1px solid var(--ke-border);
  }
  .choices .choice button {
    color: inherit;
    border: 0;
    background: none;
    padding: 8px 2px;
    font-size: inherit;
    min-width: 0;
  }
  .choice .title {
    text-align: left;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .choice .title:hover,
  .choice .title[aria-expanded="true"] {
    text-decoration: underline;
  }
  .choices .choice .delete {
    color: var(--ke-text-secondary);
  }
  .choices .choice .delete:hover:enabled {
    color: var(--ke-danger);
  }
  .text {
    grid-column: 2 / -1;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
    padding-bottom: 10px;
    line-height: 1.6;
  }
  [role="alert"] {
    color: var(--ke-danger);
  }
</style>
