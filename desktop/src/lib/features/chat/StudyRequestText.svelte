<script lang="ts">
  import DocumentEditCard from "./DocumentEditCard.svelte";
  import { editSummary } from "$lib/features/workspace/document-assist";
  import StudyRequestCard from "./StudyRequestCard.svelte";
  import SourceLink from "./SourceLink.svelte";
  import { studyParts, type StudyReference } from "./study-requests";
  export let text = "";
  export let complete = true;
  export let disabled = false;
  export let onOpen:
    ((reference: StudyReference) => Promise<void>) | undefined = undefined;
  $: parts = studyParts(text, complete);
  // Add link inserts a URL on its own line. Keep the user's text literal,
  // including whitespace, and never turn code or a partial URL into an action.
  $: offerLinks = complete && !/^[ \t]*(?:```|~~~)/m.test(text);
  const addressLine = /^(https?:\/\/[^\s\\]+)$/im;
</script>

{#if editSummary(text)}<DocumentEditCard
    {text}
  />{:else}{#each parts as part}{#if part.kind === "text"}{#each offerLinks ? part.text.split(addressLine) : [part.text] as line, index}{#if index % 2}<SourceLink
            plain
            href={line}>{line}</SourceLink
          >{:else}{line}{/if}{/each}{:else}<StudyRequestCard
        request={part.request}
        {onOpen}
        {disabled}
      />{/if}{/each}
{/if}
