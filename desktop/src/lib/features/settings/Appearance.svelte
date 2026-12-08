<script lang="ts">
  import {
    setTheme,
    themeChoice,
    type ThemeChoice,
    setPalette,
    paletteChoice,
    type PaletteChoice,
    setDensity,
    densityChoice,
    type DensityChoice,
    setReading,
    readingChoice,
    READING_SIZES,
    chatAppearance,
    setChatAppearance,
    type ChatAppearance,
  } from "$lib/design/theme";
  import UserThumbnail from "./UserThumbnail.svelte";

  let saved = true;
  const themes: ThemeChoice[] = ["system", "light", "dark"];
  const densities: DensityChoice[] = ["comfortable", "compact"];
  const chatChoices: { key: keyof ChatAppearance; label: string }[] = [
    { key: "userThumbnail", label: "Show your thumbnail" },
    { key: "kejtuThumbnail", label: "Show Kejtu’s thumbnail" },
    { key: "rotateKejtu", label: "Animate Kejtu" },
  ];
  const palettes: {
    id: PaletteChoice;
    name: string;
    label?: string;
    tinted?: boolean;
    detail: string;
    colors: string[];
  }[] = [
    {
      id: "default",
      name: "Default",
      detail: "Sage in light mode, Ink in dark mode.",
      colors: ["#fafaf8", "#18181a", "#829b85"],
    },
    {
      id: "kejtu",
      name: "Kejtu",
      detail: "Neutral whites and charcoal.",
      colors: ["#fafafa", "#212121", "#8c94ac"],
    },
    {
      id: "ash",
      name: "Ash",
      detail: "Neutral grey with a cool lean.",
      colors: ["#fafafb", "#212224", "#8f99a8"],
    },
    {
      id: "stone",
      name: "Stone",
      detail: "Neutral grey with a warm lean.",
      colors: ["#fbfaf8", "#232220", "#a39683"],
    },
    {
      id: "ink",
      name: "Ink",
      detail: "Crisp paper and a deeper dark.",
      colors: ["#fbfbfb", "#18181a", "#7e8598"],
    },
    {
      id: "slate",
      name: "Soft slate",
      label: "Slate",
      tinted: true,
      detail: "A subtle blue-grey tint.",
      colors: ["#f9fafb", "#202226", "#8e9fb6"],
    },
    {
      id: "sage",
      name: "Sage",
      tinted: true,
      detail: "Soft greens and warm neutrals.",
      colors: ["#fafaf8", "#20231f", "#829b85"],
    },
    {
      id: "lavender",
      name: "Muted lavender",
      label: "Lavender",
      tinted: true,
      detail: "Quiet lilac and soft violet-grey.",
      colors: ["#faf9fc", "#242129", "#a295b3"],
    },
    {
      id: "sand",
      name: "Warm sand",
      label: "Sand",
      tinted: true,
      detail: "Warm ivory and gentle earth tones.",
      colors: ["#fcfaf6", "#26231e", "#b39b79"],
    },
    {
      id: "rose",
      name: "Dusty rose",
      label: "Rose",
      tinted: true,
      detail: "Soft blush and muted rosewood.",
      colors: ["#fcf9f9", "#292123", "#bd949d"],
    },
  ];
  const paletteRows = [
    { name: "Grey", items: palettes.filter((value) => !value.tinted) },
    { name: "Tinted", items: palettes.filter((value) => value.tinted) },
  ];
  // The line under the tiles describes the palette under the pointer or
  // keyboard focus, otherwise the chosen one.
  let pointed: PaletteChoice | null = null;
  $: described =
    palettes.find((value) => value.id === (pointed ?? $paletteChoice)) ??
    palettes[0];
</script>

<section aria-label="Appearance">
  <h2 class="settings-title">Appearance</h2>
  <p>Choose how Kejtu looks on this computer.</p>
  <h3>Theme</h3>
  <div class="choices" role="group" aria-label="Theme">
    {#each themes as value}<button
        type="button"
        aria-pressed={$themeChoice === value}
        on:click={() => (saved = setTheme(value))}
        >{value[0].toUpperCase() + value.slice(1)}</button
      >{/each}
  </div>
  <h3>Spacing</h3>
  <div class="choices" role="group" aria-label="Interface spacing">
    {#each densities as value}<button
        type="button"
        aria-pressed={$densityChoice === value}
        on:click={() => (saved = setDensity(value))}
        >{value[0].toUpperCase() + value.slice(1)}</button
      >{/each}
  </div>
  <p class="hint">
    Compact uses smaller interface labels and tighter gaps. Reading text keeps
    its size.
  </p>
  <h3>Text size</h3>
  <div class="choices" role="group" aria-label="Conversation text size">
    {#each READING_SIZES as value}<button
        type="button"
        aria-pressed={$readingChoice === value}
        on:click={() => (saved = setReading(value))}
        >{value[0].toUpperCase() + value.slice(1)}</button
      >{/each}
  </div>
  <p class="hint">
    Changes the text you read and write in conversations. With a conversation
    open, Ctrl + and Ctrl − step the size and Ctrl 0 returns to Default.
  </p>
  <h3>Palette</h3>
  <div class="palettes" role="group" aria-label="Colour palette">
    {#each paletteRows as row}
      <p class="caption">{row.name}</p>
      <div class="row">
        {#each row.items as value}<button
            class="palette"
            type="button"
            aria-pressed={$paletteChoice === value.id}
            on:click={() => (saved = setPalette(value.id))}
            on:mouseenter={() => (pointed = value.id)}
            on:mouseleave={() => (pointed = null)}
            on:focus={() => (pointed = value.id)}
            on:blur={() => (pointed = null)}
          >
            <span class="swatch" aria-hidden="true"
              ><i style:background={value.colors[0]}></i><i
                style:background={value.colors[1]}
              ></i><b style:background={value.colors[2]}></b></span
            >
            <span aria-hidden="true">{value.label ?? value.name}</span>
            <span class="spoken">{value.name} {value.detail}</span>
          </button>{/each}
      </div>
    {/each}
  </div>
  <p class="described" aria-hidden="true">
    {described.name} · {described.detail}
  </p>
  <p class="hint">
    Applies immediately. System follows your computer’s appearance. Your choice
    is remembered when you reopen Kejtu.
  </p>
  <h3>Conversation</h3>
  <div class="chat-choices" role="group" aria-label="Conversation appearance">
    {#each chatChoices as option}
      <label>
        <input
          type="checkbox"
          checked={$chatAppearance[option.key]}
          on:change={(event) =>
            (saved = setChatAppearance(
              option.key,
              event.currentTarget.checked,
            ))}
        />
        <span>{option.label}</span>
      </label>
    {/each}
  </div>
  <p class="hint">
    One switch controls Kejtu’s animations throughout the app. Double-click
    Kejtu to spin. Three dots show activity when animation or Kejtu’s thumbnail
    is off. Your computer’s reduced-motion setting is respected.
  </p>
  {#if !saved}
    <p role="status">
      The appearance changed for this session, but your choice could not be
      saved.
    </p>
  {/if}
  <h3>Your thumbnail</h3>
  <UserThumbnail />
</section>

<style>
  section {
    max-width: 560px;
  }
  .choices {
    display: flex;
    gap: 8px;
  }
  .chat-choices {
    display: grid;
    gap: 12px;
  }
  .chat-choices label {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: var(--ke-text-xs);
    cursor: pointer;
  }
  .chat-choices input {
    margin: 0;
    accent-color: var(--ke-accent);
  }
  button {
    border: 1px solid var(--ke-border);
    border-radius: var(--ke-radius-sm);
    background: none;
    color: var(--ke-text-secondary);
    padding: 8px 12px;
    font: inherit;
    font-size: var(--ke-text-xs);
    cursor: pointer;
  }
  button[aria-pressed="true"] {
    background: var(--ke-accent-soft);
    color: var(--ke-accent);
  }
  button:focus-visible {
    outline: 2px solid var(--ke-focus-ring);
    outline-offset: 3px;
  }
  .palettes {
    display: grid;
    gap: 4px;
  }
  .caption {
    margin: 6px 0 0;
    font-size: var(--ke-text-2xs);
    color: var(--ke-text-tertiary);
  }
  .caption:first-child {
    margin-top: 0;
  }
  .row {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 104px));
    gap: 6px;
  }
  .palette {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 7px;
    min-width: 0;
    border-color: transparent;
    padding: 9px 4px 8px;
  }
  .palette:hover {
    background: var(--ke-surface-sidebar);
  }
  .palette[aria-pressed="true"] {
    border-color: var(--ke-border);
  }
  .palette[aria-pressed="true"]:hover {
    background: var(--ke-accent-soft);
  }
  .swatch {
    position: relative;
    display: flex;
    width: 100%;
    max-width: 52px;
    height: 28px;
    border-radius: 7px;
    overflow: hidden;
    border: 1px solid var(--ke-border-strong);
  }
  .swatch i {
    flex: 1;
  }
  .swatch b {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 10px;
    height: 10px;
    margin: -5px 0 0 -5px;
    border-radius: 50%;
  }
  .palette span[aria-hidden="true"]:not(.swatch) {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* Read aloud as the tile's name; the short label beside it is for the eye. */
  .spoken {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  .described {
    margin: 8px 0 0;
    min-height: 1.5em;
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
  }
  .hint {
    color: var(--ke-text-secondary);
    font-size: var(--ke-text-xs);
    line-height: 1.7;
  }
</style>
