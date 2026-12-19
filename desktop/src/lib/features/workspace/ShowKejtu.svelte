<script lang="ts">
  import Icon from "$lib/design/Icon.svelte";

  export let disabled: boolean;
  export let share: () => void;
  export let quote: (() => void) | undefined = undefined;
  /** Quote found nothing selected: the next click on the page is the quote. */
  export let pointing = false;
  export let push = true;
</script>

{#if quote}
  <button
    type="button"
    class="labelled"
    class:push
    {disabled}
    aria-pressed={pointing}
    title={pointing
      ? "Click a part of the page to add it to your draft. Press Escape to stop."
      : "Add selected page text to your draft. With nothing selected, click a part of the page."}
    on:click={quote}><Icon name="quote" size={15} />Quote</button
  >
{/if}
<button
  type="button"
  class="labelled share"
  class:push={push && !quote}
  {disabled}
  title="Add a screenshot of this view to your draft"
  on:click={share}><Icon name="image" size={15} />Show Kejtu</button
>

<style>
  .push {
    margin-left: auto;
  }
  :global(.workspace .document-toolbar) .share:not(:disabled) {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
</style>
