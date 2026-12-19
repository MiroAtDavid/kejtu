<script lang="ts">
  import Icon from "$lib/design/Icon.svelte";
  import { nativePages } from "./native-page";

  export let live: boolean;
  export let loading: boolean;
  export let ready: boolean;
  export let change: () => void;
  export let find: () => void;
  const supported = nativePages();
  $: title = live
    ? "Open this page in Chromium compatibility mode. Starts a fresh session."
    : "Return to the live desktop view. Starts a fresh session.";
</script>

{#if supported}
  {#if live}
    <button
      type="button"
      class="tool"
      title="Find on page (Ctrl+F)"
      aria-label="Find on page"
      disabled={!ready}
      on:click={find}
    >
      <Icon name="search" size={15} />
    </button>
  {/if}
  <!-- One lit view button, like Preview and Compare. The live view needs no
       word; compatibility mode names itself while it is on, and a second
       press returns to the live view. -->
  <button
    type="button"
    class={live ? "tool renderer" : "labelled renderer"}
    {title}
    aria-label={title}
    aria-pressed={!live}
    disabled={loading}
    on:click={change}
  >
    <Icon name="swap" size={15} />{live ? "" : "Chromium"}
  </button>
{/if}
