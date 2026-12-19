<script lang="ts">
  import { cubicInOut } from "svelte/easing";

  export let open: boolean;
  export let onClosed: (() => void) | undefined = undefined;

  function fold(node: HTMLElement) {
    if (
      !node.parentElement ||
      !node.animate ||
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
    )
      return { duration: 0 };

    // A fractional track follows incoming rows and command output during the
    // transition. Take the parent gap with it so the last frame doesn't snap.
    const gap = parseFloat(getComputedStyle(node.parentElement).rowGap) || 0;
    return {
      duration: 240,
      easing: cubicInOut,
      css: (t: number, u: number) =>
        `grid-template-rows: ${t}fr; margin-top: ${-gap * u}px; opacity: ${t}; overflow: clip`,
    };
  }
</script>

{#if open}
  <div class="fold" transition:fold on:outroend={onClosed}>
    <div><slot /></div>
  </div>
{/if}

<style>
  .fold {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .fold > div {
    min-height: 0;
    display: flow-root;
  }
</style>
