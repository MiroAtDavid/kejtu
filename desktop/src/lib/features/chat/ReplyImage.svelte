<script lang="ts">
  import { getContext } from "svelte";
  import {
    REGISTER_PICTURE,
    isPictureRef,
    type RegisterPicture,
  } from "./images";
  import SourceLink from "./SourceLink.svelte";
  import { CHAT_FILE, localFilePath, imagePath } from "./file-links";

  let { href, text }: { href?: string; text?: string } = $props();
  const register = getContext<RegisterPicture | undefined>(REGISTER_PICTURE);
  $effect(() => {
    if (register && isPictureRef(href)) return register(href, text ?? "");
  });
  const openFile = getContext(CHAT_FILE);
  const path = $derived(openFile ? localFilePath(href) : null);
</script>

{#if path && imagePath(path)}
  <SourceLink {href}>{text || path.split("/").pop()}</SourceLink>
{/if}
