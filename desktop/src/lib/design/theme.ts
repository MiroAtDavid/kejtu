import { derived, get, readonly, writable } from "svelte/store";

export type ThemeChoice = "system" | "light" | "dark";
export const PALETTES = [
  "default",
  "kejtu",
  "ash",
  "stone",
  "ink",
  "slate",
  "sage",
  "lavender",
  "sand",
  "rose",
] as const;
export type PaletteChoice = (typeof PALETTES)[number];
export type DensityChoice = "comfortable" | "compact";
export const READING_SIZES = ["small", "default", "large", "larger"] as const;
export type ReadingChoice = (typeof READING_SIZES)[number];
const STORAGE_KEY = "kejtu-next.appearance.theme.v1";
const PALETTE_KEY = "kejtu-next.appearance.palette.v1";
const DENSITY_KEY = "kejtu-next.appearance.density.v1";
const READING_KEY = "kejtu-next.appearance.reading.v1";
const CHAT_KEY = "kejtu-next.appearance.chat.v1";
export type ChatAppearance = {
  userThumbnail: boolean;
  kejtuThumbnail: boolean;
  rotateKejtu: boolean;
};
const DEFAULT_CHAT: ChatAppearance = {
  userThumbnail: false,
  kejtuThumbnail: true,
  rotateKejtu: true,
};
const chat = writable<ChatAppearance>({ ...DEFAULT_CHAT });
export const chatAppearance = readonly(chat);
// A hidden thumbnail cannot carry activity. Use the same decision in the reply
// and its collapsed/other-conversation fallback so work never loses its indicator.
export const rotatingKejtu = derived(
  chat,
  (value) => value.kejtuThumbnail && value.rotateKejtu,
);
const choice = writable<ThemeChoice>("system");
export const themeChoice = readonly(choice);
const palette = writable<PaletteChoice>("default");
const density = writable<DensityChoice>("compact");
export const paletteChoice = readonly(palette);
export const densityChoice = readonly(density);
const reading = writable<ReadingChoice>("default");
export const readingChoice = readonly(reading);

function apply(value: ThemeChoice): void {
  choice.set(value);
  if (value === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = value;
}

export function restoreTheme(): void {
  let value: ThemeChoice = "system";
  let paletteValue: PaletteChoice = "default";
  let densityValue: DensityChoice = "compact";
  let readingValue: ReadingChoice = "default";
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "light" || saved === "dark") value = saved;
    const savedPalette = window.localStorage.getItem(PALETTE_KEY);
    if ((PALETTES as readonly (string | null)[]).includes(savedPalette))
      paletteValue = savedPalette as PaletteChoice;
    if (window.localStorage.getItem(DENSITY_KEY) === "comfortable")
      densityValue = "comfortable";
    const savedReading = window.localStorage.getItem(READING_KEY);
    if ((READING_SIZES as readonly (string | null)[]).includes(savedReading))
      readingValue = savedReading as ReadingChoice;
  } catch {
    // Unavailable storage follows the system; appearance never blocks startup.
  }
  apply(value);
  applyPalette(paletteValue);
  applyDensity(densityValue);
  applyReading(readingValue);
  let chatValue = { ...DEFAULT_CHAT };
  try {
    const saved = JSON.parse(window.localStorage.getItem(CHAT_KEY) ?? "null");
    if (saved && typeof saved === "object" && !Array.isArray(saved)) {
      // Retired per-move flags are ignored; the saved master switch owns all motion.
      for (const key of Object.keys(chatValue) as (keyof ChatAppearance)[]) {
        if (typeof saved[key] === "boolean") chatValue[key] = saved[key];
      }
    }
  } catch {
    // Missing, malformed or unavailable storage keeps the existing appearance.
  }
  chat.set(chatValue);
}

function remember(key: string, value: string): boolean {
  try {
    window.localStorage.setItem(key, value);
    return true;
  } catch {
    // A preference still works for this window if it cannot be remembered.
    return false;
  }
}

export function setTheme(value: ThemeChoice): boolean {
  apply(value);
  return remember(STORAGE_KEY, value);
}

function applyPalette(value: PaletteChoice): void {
  palette.set(value);
  document.documentElement.dataset.palette = value;
}
export function setPalette(value: PaletteChoice): boolean {
  applyPalette(value);
  return remember(PALETTE_KEY, value);
}
function applyDensity(value: DensityChoice): void {
  density.set(value);
  document.documentElement.dataset.density = value;
}
export function setDensity(value: DensityChoice): boolean {
  applyDensity(value);
  return remember(DENSITY_KEY, value);
}

function applyReading(value: ReadingChoice): void {
  reading.set(value);
  if (value === "default") delete document.documentElement.dataset.reading;
  else document.documentElement.dataset.reading = value;
}
export function setReading(value: ReadingChoice): boolean {
  applyReading(value);
  return remember(READING_KEY, value);
}
/** One step smaller (-1) or larger (1), staying within the sizes; 0 returns to
 *  Default. */
export function stepReading(step: -1 | 0 | 1): boolean {
  const index = READING_SIZES.indexOf(get(reading)) + step;
  return setReading(
    step === 0
      ? "default"
      : READING_SIZES[Math.min(READING_SIZES.length - 1, Math.max(0, index))],
  );
}

export function setChatAppearance(
  key: keyof ChatAppearance,
  enabled: boolean,
): boolean {
  const value = { ...get(chat), [key]: enabled };
  chat.set(value);
  return remember(CHAT_KEY, JSON.stringify(value));
}
