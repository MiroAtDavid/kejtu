<script lang="ts">
  import { onMount, tick } from "svelte";
  import { request } from "$lib/api/client";
  import type { ShellJob, ShellOutput } from "$lib/api/wire.generated";

  // Each open row watches just its own launch in the original host session.
  export let conversation: string;
  export let turn: string;
  export let revision: string;
  export let job: ShellJob;
  let row: ShellOutput | undefined;
  let unavailable = false;

  onMount(() => {
    const number = job.number;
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
          conversation_id: conversation,
          expected_revision: revision,
          turn_id: turn,
          numbers: [number],
        });
        if (closed) return;
        if (
          !state.enabled ||
          state.revision !== revision ||
          state.commands?.length !== 1 ||
          state.commands[0].number !== number
        )
          throw Error();
        row = state.commands[0];
        done = row.status !== "running";
        if (!done && !document.hidden) timer = setTimeout(read, 1000);
      } catch {
        if (closed) return;
        row = undefined;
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
    return {
      test: "Tests",
      build: "Build",
      git: "Git",
      other: "Command",
    }[job.workload];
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
  function observation(row: ShellOutput) {
    if (row.status !== "running") return "";
    const activity =
      row.activity &&
      {
        cpu: "Recent CPU activity",
        io: "Recent I/O activity",
        both: "Recent CPU and I/O activity",
        quiet: "No recent CPU or I/O change observed",
      }[row.activity];
    const last =
      row.output && row.last_output_ms != null && !row.at_limit
        ? row.last_output_ms < 1000
          ? "Output just now"
          : `Last output ${duration(row.last_output_ms)} ago`
        : "";
    return [activity, last].filter(Boolean).join(" · ");
  }
</script>

<div class="output">
  {#if !row}
    <p role="status">
      {unavailable ? "Command output is unavailable." : "Reading output…"}
    </p>
  {:else}
    {@const label = title(job)}
    <section aria-label={label}>
      <header>
        <span>{label} · {status(row)}</span>
        {#if row.elapsed_ms !== null}
          <span title="Command time" aria-live="off"
            >{duration(row.elapsed_ms)}</span
          >
        {/if}
      </header>
      {#if observation(row)}<small>{observation(row)}</small>{/if}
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
              ? "No output yet. Some programs print only when they finish."
              : "No output."}
        </p>
      {/if}
    </section>
  {/if}
</div>

<style>
  .output {
    font-size: var(--ke-text-xs);
    color: var(--ke-text-secondary);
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
    display: block;
    padding-block: 0 6px;
    font: inherit;
  }
  pre {
    margin: 0;
    padding: 4px 12px 12px;
    max-height: 15rem;
    overflow: auto;
    overscroll-behavior: contain;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    tab-size: 4;
    color: var(--ke-text-primary);
    font: 400 var(--ke-text-xs)/1.6 var(--ke-font-mono);
  }
</style>
