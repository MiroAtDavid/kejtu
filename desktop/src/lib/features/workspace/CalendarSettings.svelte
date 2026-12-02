<script lang="ts">
  import ChoicePicker from "$lib/design/ChoicePicker.svelte";
  import fallbackTimezones from "$lib/design/timezones.json";
  import { workspaceRequest, type Workspace, type Settings } from "./workspace";

  export let workspace: Workspace;
  export let busy = false;
  let draft: Settings | null = null,
    revision = -1,
    dirty = false,
    error = "";
  $: snapshot = $workspace.snapshot;
  $: computerTimezone =
    snapshot?.settings.availability.timezone_mode === "computer"
      ? snapshot.settings.availability.timezone
      : Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  let knownTimezones: string[];
  try {
    knownTimezones = (
      Intl as typeof Intl & { supportedValuesOf(key: string): string[] }
    ).supportedValuesOf("timeZone");
  } catch {
    knownTimezones = fallbackTimezones;
  }
  $: timezones = Array.from(
    new Set([
      "UTC",
      computerTimezone,
      draft?.availability.timezone || "UTC",
      ...knownTimezones,
    ]),
  )
    .sort()
    .map((value) => ({ value, label: value.replaceAll("_", " ") }));
  function chooseTimezone(value: string) {
    if (!draft || locked) return;
    draft.availability.timezone_mode = "manual";
    draft.availability.timezone = value;
    dirty = true;
  }
  let calendars: { id: string; name: string; selected: boolean }[] = [];
  let loadingCalendars = false;
  // The effective computer zone can change without a saved settings revision.
  $: if (snapshot && !dirty) {
    draft = structuredClone(snapshot.settings);
    revision = snapshot.revision;
  }
  $: locked = busy || $workspace.busy || !!$workspace.pending;
  async function save() {
    if (!draft || !snapshot || locked) return false;
    if (snapshot.revision !== revision) {
      error =
        "Calendar settings changed elsewhere. Discard this draft to load the saved settings.";
      return false;
    }
    const result = await workspace.mutate("settings.save", {
      settings: {
        ...snapshot.settings,
        calendar_enabled: draft.calendar_enabled,
        calendars: draft.calendars,
        // Legacy weekly windows were retired from the planning form.
        availability: { ...draft.availability, windows: [] },
      },
      expected_revision: revision,
      expected_layout_revision: snapshot.layout_revision,
    });
    if (result) {
      dirty = false;
      error = "";
    }
    return !!result;
  }
  async function listCalendars() {
    if (locked || loadingCalendars || !draft?.calendar_enabled) return;
    error = "";
    // The button explicitly says when finding calendars also saves this form.
    if (!$workspace.snapshot?.settings.calendar_enabled && !(await save()))
      return;
    loadingCalendars = true;
    try {
      calendars = (
        await workspaceRequest<{ calendars: typeof calendars }>(
          "calendars.list",
        )
      ).calendars;
    } catch (caught) {
      error = String(caught);
    } finally {
      loadingCalendars = false;
    }
  }
</script>

<section class="calendar-settings" aria-label="Calendar settings">
  <h2>Calendar settings</h2>
  {#if draft}
    <form
      on:submit|preventDefault={save}
      on:input={() => (dirty = true)}
      on:change={() => (dirty = true)}
    >
      <fieldset disabled={locked}>
        <label class="follow">
          <input
            type="checkbox"
            checked={draft.availability.timezone_mode === "computer"}
            on:change={(event) => {
              if (!draft) return;
              draft.availability.timezone_mode = event.currentTarget.checked
                ? "computer"
                : "manual";
              dirty = true;
            }}
          />
          Follow computer time zone
        </label>
        {#if draft.availability.timezone_mode === "computer"}
          <p class="hint">{computerTimezone.replaceAll("_", " ")}</p>
        {:else}
          <ChoicePicker
            id="calendar-timezone"
            label="Time zone"
            labelOnly
            value={draft.availability.timezone}
            options={timezones}
            searchable
            disabled={locked}
            required
            onChange={chooseTimezone}
          />
        {/if}
        <label class="buffer-field"
          >Break / travel time (minutes)<input
            type="number"
            min="0"
            max="240"
            required
            bind:value={draft.availability.buffer_minutes}
          /></label
        >
        <p class="hint">Time to leave between planned commitments.</p>
      </fieldset>
      <details class="workspace-options">
        <summary>External calendars</summary>
        <fieldset disabled={locked}>
          <legend class="cp-sr">Choose desktop calendars</legend>
          <label
            ><input
              type="checkbox"
              bind:checked={draft.calendar_enabled}
            />Allow read-only access to desktop calendars</label
          >
          {#if draft.calendar_enabled}
            <p class="hint">
              Choose which desktop calendars Kejtu can read. Week and Month show
              events saved in Kejtu.
            </p>
            <button
              type="button"
              disabled={locked || loadingCalendars}
              on:click={listCalendars}
            >
              {loadingCalendars
                ? "Finding calendars…"
                : $workspace.snapshot?.settings.calendar_enabled
                  ? "Choose calendars"
                  : "Save and find calendars"}</button
            >
            {#each calendars as calendar}
              <label
                ><input
                  type="checkbox"
                  value={calendar.id}
                  bind:group={draft.calendars}
                />{calendar.name}</label
              >
            {/each}
            {#if !calendars.length && draft.calendars.length}
              <p class="hint">
                {draft.calendars.length} saved calendar{draft.calendars
                  .length === 1
                  ? ""
                  : "s"} selected.
              </p>
            {/if}
          {/if}
        </fieldset>
      </details>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
      <div class="row">
        <button disabled={locked || !dirty}>Save calendar settings</button>
        {#if dirty}<button
            type="button"
            disabled={locked}
            on:click={() => {
              dirty = false;
              error = "";
            }}>Discard changes</button
          >{/if}
      </div>
    </form>
  {:else}<p class="muted">Loading calendar settings…</p>{/if}
</section>

<style>
  .calendar-settings {
    display: grid;
    gap: 16px;
  }
  .calendar-settings h2 {
    margin: 0;
    font: var(--ke-title-section);
  }
  .row,
  .follow {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  fieldset {
    display: grid;
    gap: 8px;
    margin: 0;
    min-width: 0;
    border: 0;
    padding: 0;
  }
  fieldset > button {
    justify-self: start;
  }
  legend {
    font-size: var(--ke-text-sm);
    color: var(--ke-text-secondary);
    padding: 0;
  }
  .hint {
    margin: 0;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
  }
  .workspace-options {
    border-top: 1px solid var(--ke-border);
    padding-top: 12px;
  }
  .buffer-field {
    display: grid;
    gap: 6px;
    max-width: 220px;
  }
</style>
