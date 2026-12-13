<script lang="ts">
  export let disabled: boolean;
  export let share: () => void;
</script>

<button
  type="button"
  class="share"
  {disabled}
  title="Add a screenshot of this view to your draft"
  on:click={share}>Show Kejtu</button
>

<style>
  .share {
    margin-left: auto;
  }
  :global(.workspace .document-toolbar) .share:not(:disabled) {
    background: var(--ke-surface-inset);
    color: var(--ke-text-primary);
  }
</style>
