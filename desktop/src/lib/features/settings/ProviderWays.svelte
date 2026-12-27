<script context="module" lang="ts">
  import type { Provider } from "$lib/api/wire.generated";
  /** One way to use a provider: its plan, or a key. */
  export type Way = {
    id: Provider;
    name: string;
    /** What there is to know about it in a few words. */
    state?: string;
    /** What the button that opens its details says. */
    action?: string;
    /** Nothing works this way until that button was used. */
    needed?: boolean;
  };
  let count = 0;
</script>

<script lang="ts">
  import { tick } from "svelte";
  /** The provider's name as the page shows it. */
  export let label: string;
  export let ways: Way[];
  export let selected: Provider | "";
  /** The way whose details are open. */
  export let open: Provider | "" = "";
  export let disabled = false;
  export let onPick: (id: Provider) => unknown;
  export let onOpen: ((id: Provider | "") => void) | undefined = undefined;
  const name = `provider-way-${++count}`;
  let group: HTMLElement;

  async function pick(id: Provider) {
    await onPick(id);
    await tick();
    const dots = [
      ...(group?.querySelectorAll<HTMLInputElement>("input[type=radio]") ?? []),
    ].filter((input) => input.name === name);
    // A pick can be refused; the dots then show what is really chosen.
    for (const input of dots) input.checked = input.value === selected;
    // Saving locks the rows for a moment, which drops the keyboard's place.
    if (document.activeElement === document.body)
      dots.find((input) => input.checked)?.focus({ preventScroll: true });
  }
</script>

<div class="provider-ways">
  {#if ways.length > 1}<p class="caption" id={name}>Use {label} with</p>{/if}
  <div
    class="ways"
    class:single={ways.length < 2}
    bind:this={group}
    role={ways.length > 1 ? "radiogroup" : undefined}
    aria-labelledby={ways.length > 1 ? name : undefined}
  >
    {#each ways as way (way.id)}
      <div class="way" class:open={open === way.id}>
        <div class="row">
          {#if ways.length > 1}
            <label class="pick" class:chosen={selected === way.id}
              ><input
                type="radio"
                {name}
                value={way.id}
                checked={selected === way.id}
                {disabled}
                on:change={() => pick(way.id)}
              /><span class="name">{way.name}</span>{#if way.state}<span
                  class="state">{way.state}</span
                >{/if}</label
            >
          {:else}
            <div class="pick chosen">
              <span class="name">{way.name}</span>{#if way.state}<span
                  class="state">{way.state}</span
                >{/if}
            </div>
          {/if}
          {#if onOpen}<button
              type="button"
              class="manage"
              class:needed={way.needed && open !== way.id}
              aria-expanded={open === way.id}
              aria-label={`${open === way.id ? "Close" : (way.action ?? "Manage")} · ${label} ${way.name}`}
              on:click={() => onOpen?.(open === way.id ? "" : way.id)}
              >{open === way.id ? "Close" : (way.action ?? "Manage")}</button
            >{/if}
        </div>
        {#if onOpen}<div class="details" inert={open !== way.id}>
            <div class="clip"><div class="inside"><slot {way} /></div></div>
          </div>{/if}
      </div>
    {/each}
  </div>
</div>

<style>
  .provider-ways .caption {
    margin: 0 0 8px;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
    line-height: 1.6;
  }
  .ways {
    overflow: hidden;
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-md);
  }
  .way + .way {
    border-top: 1px solid var(--ke-border);
  }
  .row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 0 8px 0 14px;
  }
  .provider-ways .pick {
    display: flex;
    flex: 1;
    flex-direction: row;
    align-items: center;
    gap: 11px;
    min-width: 0;
    min-height: 46px;
    margin: 0;
    line-height: 1.5;
  }
  .provider-ways label.pick {
    cursor: pointer;
  }
  .provider-ways input[type="radio"] {
    appearance: none;
    -webkit-appearance: none;
    display: grid;
    flex: none;
    place-items: center;
    width: 15px;
    height: 15px;
    min-height: 0;
    margin: 0;
    padding: 0;
    border: 1.5px solid var(--ke-border-strong);
    border-radius: 50%;
    background: none;
    cursor: inherit;
    transition: border-color var(--ke-motion-fast);
  }
  input[type="radio"]::before {
    content: "";
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--ke-text-primary);
    transform: scale(0);
    transition: transform var(--ke-motion-base) var(--ke-motion-ease);
  }
  .provider-ways input[type="radio"]:checked {
    border-color: var(--ke-text-primary);
  }
  input[type="radio"]:checked::before {
    transform: scale(1);
  }
  input[type="radio"]:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 2px;
  }
  .name {
    flex: none;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-sm);
  }
  .chosen .name,
  .pick:hover .name {
    color: var(--ke-text-primary);
  }
  .state {
    overflow: hidden;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .provider-ways .row .manage {
    flex: none;
    min-height: 30px;
    padding: 0 10px;
    background: none;
    color: var(--ke-text-secondary);
  }
  .provider-ways .row .manage:hover {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
  .provider-ways .row .manage.needed {
    background: var(--ke-control-bg);
    color: var(--ke-text-primary);
  }
  .details {
    display: grid;
    grid-template-rows: 0fr;
    visibility: hidden;
    transition:
      grid-template-rows var(--ke-motion-slow) var(--ke-motion-ease),
      visibility var(--ke-motion-slow);
  }
  .open .details {
    grid-template-rows: 1fr;
    visibility: visible;
  }
  .clip {
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .inside {
    padding: 4px 14px 16px 40px;
  }
  /* What opens here belongs to its row, so it brings no frame of its own. */
  .provider-ways .way .inside :global(section) {
    margin: 0;
    padding: 0;
    border: 0;
  }
  .provider-ways .way .inside :global(section > p) {
    margin: 0 0 12px;
  }
  .provider-ways .way .inside :global(section > label) {
    margin: 0 0 14px;
  }
  .provider-ways .way .inside :global(.actions) {
    margin: 0;
  }
  .single .inside {
    padding-left: 14px;
  }
  @media (prefers-reduced-motion: reduce) {
    .details,
    input[type="radio"],
    input[type="radio"]::before {
      transition: none;
    }
  }
</style>
