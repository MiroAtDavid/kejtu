<script lang="ts">
  import { onMount, tick } from "svelte";
  import { request } from "$lib/api/client";
  import type { ShellJob, ShellOutput } from "$lib/api/wire.generated";
  import type { ShellLink } from "../workspace/document-tabs";

  // Material keys this view by the click, and unmounts it on tab/dock hide.
  export let link: ShellLink;
  let rows: ShellOutput[] = [];
  let unavailable = false;

  onMount(() => {
    const numbers = link.jobs.map((job) => job.number);
    let timer: ReturnType<typeof setTimeout>;
    let closed = false,
      reading = false,
      done = false;
    async function read() {
      if (closed || reading || done || document.hidden) return;
      reading = true;
      try {
        const state = await request("host.development", {
          action: "output",
          conversation_id: link.conversation,
          expected_revision: link.revision,
          turn_id: link.turn,
          numbers,
        });
        if (closed) return;
        if (
          !state.enabled ||
          state.revision !== link.revision ||
          state.commands?.length !== numbers.length ||
          state.commands.some((row, i) => row.number !== numbers[i])
        )
          throw Error();
        rows = state.commands;
        done = !rows.some((row) => row.status === "running");
        if (!done && !document.hidden) timer = setTimeout(read, 1000);
      } catch {
        if (closed) return;
        rows = [];
        unavailable = done = true;
      } finally {
        reading = false;
      }
    }
    function visibility() {
      clearTimeout(timer);
      void read();
    }
    document.addEventListener("visibilitychange", visibility);
    void read();
    return () => {
      closed = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", visibility);
    };
  });

  function follow(node: HTMLElement, _output: string) {
    let atEnd = true;
    function moved() {
      atEnd = node.scrollHeight - node.clientHeight - node.scrollTop < 12;
    }
    async function update() {
      await tick();
      if (atEnd && node.isConnected) node.scrollTop = node.scrollHeight;
    }
    node.addEventListener("scroll", moved);
    void update();
    return { update, destroy: () => node.removeEventListener("scroll", moved) };
  }
  function title(job: ShellJob) {
    const label = {
      test: "Tests",
      build: "Build",
      git: "Git",
      other: "Command",
    }[job.workload];
    return link.jobs.length === 1 ? label : `${label} ${job.number}`;
  }
  function status(row: ShellOutput) {
    switch (row.status) {
      case "running":
        return "Running";
      case "timed_out":
        return "Timed out";
      case "stopped":
        return "Stopped";
      case "not_started":
        return "Not started";
      case "completed":
        if (row.signal) return `Signal ${row.signal}`;
        if (row.exit_code !== null) return `Exit ${row.exit_code}`;
    }
    return "Status unknown";
  }
  function duration(ms: number) {
    const seconds = Math.floor(ms / 1000);
    if (seconds < 60) return `${seconds}s`;
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  }
</script>

<div class="output">
  {#if !rows.length}
    <p role="status">
      {unavailable ? "Command output is unavailable." : "Reading output…"}
    </p>
  {/if}
  {#each rows as row, i (row.number)}
    {@const label = title(link.jobs[i])}
    <section aria-label={label}>
      <header>
        <span>{label} · {status(row)}</span>
        {#if row.elapsed_ms !== null}
          <span title="Command time" aria-live="off"
            >{duration(row.elapsed_ms)}</span
          >
        {/if}
      </header>
      {#if row.at_limit}
        <small
          >Live limit reached. Final lines will appear when the command ends.</small
        >
      {:else if row.trimmed}<small>Showing the latest output</small>{/if}
      {#if row.output}
        <pre use:follow={row.output}>{row.output}</pre>
      {:else}
        <p>
          {row.output === undefined
            ? "Log unavailable."
            : row.status === "running"
              ? "Waiting for output…"
              : "No output."}
        </p>
      {/if}
    </section>
  {/each}
</div>

<style>
  .output {
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow: auto;
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
  }
  section {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 120px;
    border-top: 1px solid var(--ke-border);
  }
  header,
  p,
  small {
    padding: 10px 12px;
    margin: 0;
  }
  header {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-variant-numeric: tabular-nums;
  }
  small {
    padding-block: 0 6px;
    font: inherit;
  }
  pre {
    margin: 0;
    padding: 4px 12px 12px;
    flex: 1;
    overflow: auto;
    overscroll-behavior: contain;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    tab-size: 4;
    color: var(--ke-text-primary);
    font: 400 var(--ke-text-xs)/1.6 var(--ke-font-mono);
  }
</style>
