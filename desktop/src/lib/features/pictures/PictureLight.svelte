<script lang="ts">
  import { light } from "./pictures";
  export let src = "";
  /** Fills the page around the picture instead of only its edge. */
  export let wide = false;
  let glow = "";
  $: if (src) {
    const current = src;
    void light(src)
      .then((value) => {
        if (src === current) glow = value;
      })
      .catch(() => {});
  }
</script>

{#if glow}<span
    class="light"
    class:wide
    aria-hidden="true"
    style:background-image={`url(${glow})`}
  ></span>{/if}

<style>
  .light {
    position: absolute;
    inset: -9%;
    z-index: 0;
    background-size: 100% 100%;
    opacity: 0;
    pointer-events: none;
    -webkit-mask-image: radial-gradient(
      closest-side,
      #000 40%,
      rgb(0 0 0 / 0.3) 76%,
      transparent
    );
    mask-image: radial-gradient(
      closest-side,
      #000 40%,
      rgb(0 0 0 / 0.3) 76%,
      transparent
    );
  }
  .light.wide {
    inset: -38% -40%;
    -webkit-mask-image: radial-gradient(
      closest-side,
      #000 30%,
      rgb(0 0 0 / 0.62) 52%,
      rgb(0 0 0 / 0.24) 72%,
      rgb(0 0 0 / 0.06) 88%,
      transparent
    );
    mask-image: radial-gradient(
      closest-side,
      #000 30%,
      rgb(0 0 0 / 0.62) 52%,
      rgb(0 0 0 / 0.24) 72%,
      rgb(0 0 0 / 0.06) 88%,
      transparent
    );
  }
  /* On a light page the same light reads as a smudge. */
  :global([data-theme="dark"]) .light {
    opacity: 0.34;
  }
  @media (prefers-color-scheme: dark) {
    :global(:root:not([data-theme="light"])) .light {
      opacity: 0.34;
    }
  }
</style>
