import { invoke, isTauri } from "@tauri-apps/api/core";

export async function copyText(text: string): Promise<void> {
  if (isTauri() && /Linux/i.test(navigator.userAgent)) {
    // WebKitGTK can reject navigator.clipboard in the embedded desktop UI.
    await invoke("write_clipboard_text", { text });
  } else {
    await navigator.clipboard.writeText(text);
  }
}
