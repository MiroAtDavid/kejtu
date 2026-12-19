<script lang="ts">
  import { onDestroy } from "svelte";
  import type { Inspection, Results, Turn } from "$lib/api/wire.generated";
  export let turn: Turn;
  export let contextOpen = false;
  export let readInspection:
    | ((id: string, cursor: string | null) => Promise<Results["turn.inspect"]>)
    | undefined = undefined;
  let items: Inspection[] = [];
  let cursor: string | null = null;
  let loaded = false;
  let loading = false;
  let error = "";
  let alive = true;
  let revision = 0;
  let observed = "";
  const number = (value: number) => value.toLocaleString();

  $: identity = `${turn.id}:${turn.status}`;
  $: if (identity !== observed) {
    const refresh = loaded || loading || contextOpen;
    observed = identity;
    revision++;
    items = [];
    cursor = null;
    loaded = false;
    loading = false;
    error = "";
    // Only refresh an inspected reply. Normal text delivery/completion does not
    // wait for metadata or cause every historical turn to fetch inspection pages.
    if (refresh && readInspection) void load();
  }
  $: summary = items.find((item) => item.kind === "summary");
  $: attempts = items.filter((item) => item.kind === "model_attempt");
  $: cacheReads = attempts.filter((item) => item.cached_input_tokens != null);
  $: cached = cacheReads.reduce(
    (total, item) => total + (item.cached_input_tokens ?? 0),
    0,
  );
  // An unreported read could be a hit. For partial telemetry only show
  // a lower bound, rounded down, once the denominator is known.
  $: cacheShare =
    summary?.profile.provider === "kimi" &&
    loaded &&
    !loading &&
    !cursor &&
    !error &&
    turn.status !== "running" &&
    turn.input_tokens &&
    turn.calls === attempts.length &&
    cacheReads.length &&
    attempts.every((item) => item.input_tokens != null) &&
    attempts.reduce((n, item) => n + (item.input_tokens ?? 0), 0) ===
      turn.input_tokens
      ? Math.floor((cached * 1000) / turn.input_tokens) / 10
      : null;
  $: accounting = items.filter((item) => item.kind === "context_accounting");
  $: checkpoints = items.filter((item) => item.kind === "context_checkpoint");
  $: latest = attempts.reduce<(typeof attempts)[number] | undefined>(
    (last, item) => (!last || item.ordinal > last.ordinal ? item : last),
    undefined,
  );
  $: latestAccounting = accounting.findLast(
    (item) => item.ordinal === latest?.ordinal,
  );
  $: windowSize =
    latestAccounting?.context_limit ?? summary?.profile.context_limit;
  // Never use cumulative turn tokens or a partially loaded inspection as the
  // latest request's occupancy. Unknown measurements stay unknown, not zero.
  $: used =
    loaded &&
    !cursor &&
    !loading &&
    !error &&
    turn.status !== "running" &&
    latest?.input_tokens != null &&
    latest.output_tokens != null &&
    windowSize
      ? latest.input_tokens + latest.output_tokens
      : null;
  $: meterLabel =
    used !== null && windowSize
      ? `Latest request: ${number(used)} of ${number(windowSize)} tokens`
      : "Context usage not loaded or not measured";

  async function load(more = false) {
    if (!readInspection || loading) return;
    const token = revision;
    const id = turn.id;
    loading = true;
    error = "";
    try {
      const page = await readInspection(id, more ? cursor : null);
      if (!alive || token !== revision) return;
      items = more ? [...items, ...page.items] : page.items;
      cursor = page.next_cursor;
      loaded = true;
    } catch {
      if (alive && token === revision)
        error = "Could not load reply information.";
    } finally {
      if (alive && token === revision) loading = false;
    }
  }
  function opened(event: Event) {
    if (
      (event.currentTarget as HTMLDetailsElement).open &&
      !loaded &&
      !loading &&
      !error
    )
      void load();
  }
  onDestroy(() => {
    alive = false;
    revision++;
  });
</script>

<div class="answer-information">
  <details class="context-usage" bind:open={contextOpen} on:toggle={opened}>
    <summary>
      <span>Context</span>
      {#if used !== null && windowSize}
        <meter
          min="0"
          max={windowSize}
          value={used}
          aria-label={meterLabel}
          title={meterLabel}
        ></meter>
      {:else}
        <span
          class="unknown-meter"
          role="img"
          aria-label={meterLabel}
          title={meterLabel}
        ></span>
      {/if}
    </summary>
    <div class="information">
      {#if summary}<p class="model">{summary.profile.model}</p>{/if}
      {#if used !== null && windowSize}
        <p>
          {number(used)} / {number(windowSize)} tokens · {Math.round(
            (used / windowSize) * 100,
          )}% in the latest request.
        </p>
      {:else if loaded}<p>
          Latest request occupancy is {cursor
            ? "unavailable until all records are loaded"
            : "not measured"}.
        </p>{/if}
      {#if loading}<p role="status">Loading…</p>{/if}
      {#if error}<p role="status">{error}</p>{/if}
      {#each attempts as attempt (attempt.ordinal)}
        {@const allocation = accounting.findLast(
          (item) => item.ordinal === attempt.ordinal,
        )}
        <div class="call">
          <strong>Request {attempt.ordinal}</strong>
          <p>
            {attempt.input_tokens === null
              ? "Input unknown"
              : `${number(attempt.input_tokens)} input`} · {attempt.output_tokens ===
            null
              ? "Output unknown"
              : `${number(attempt.output_tokens)} generated`}
          </p>
          {#if attempt.cache_write_tokens != null}
            <p>
              {#if attempt.cached_input_tokens != null && attempt.input_tokens != null}
                {number(attempt.cached_input_tokens)} read from cache · {number(
                  attempt.cache_write_tokens,
                )} written to cache · {number(
                  attempt.input_tokens -
                    attempt.cached_input_tokens -
                    attempt.cache_write_tokens,
                )} uncached input tokens
              {:else}
                {number(attempt.cache_write_tokens)} written to cache · Cache reads
                unknown
              {/if}
            </p>
          {:else if attempt.cached_input_tokens != null && attempt.input_tokens != null}
            <p>
              {number(attempt.cached_input_tokens)} cached · {number(
                attempt.input_tokens - attempt.cached_input_tokens,
              )}
              {summary?.profile.provider === "kimi"
                ? "other input tokens · Cache writes unknown"
                : "uncached input tokens"}
            </p>
          {:else}
            <p>Cache usage unknown</p>
          {/if}
          {#if allocation}
            <p>
              {number(allocation.context_limit)} token window · {number(
                allocation.generation_reserved,
              )} reserved for reply and reasoning.
            </p>
            <p>
              {number(allocation.request_input)} estimated input · {number(
                allocation.safety_margin + allocation.framing_allowance,
              )} margin/framing ({allocation.method}).
            </p>
          {/if}
          {#if attempt.finish_reason}<p>
              Completion: {attempt.finish_reason.replaceAll("_", " ")}
            </p>{/if}
        </div>
      {/each}
      {#if summary?.admission}
        <p>
          {summary.admission.admitted_turns} of {summary.admission
            .earlier_turns} earlier exchanges admitted; {summary.admission
            .omitted_turns} omitted.
        </p>
      {/if}
      {#each checkpoints as checkpoint}
        <p>
          {#if checkpoint.phase === "openai_coding"}
            OpenAI compacted the coding context. Earlier messages are available
            in this chat.
          {:else}
            Context compression: {checkpoint.status.replaceAll("_", " ")}.
            Original messages retained.
          {/if}
        </p>
      {/each}
      <div class="metrics">
        <strong>Total usage for this reply</strong>
        {#if turn.status === "running"}<span>Usage pending</span>{:else}
          <span
            >{turn.input_tokens === null
              ? "Input usage unknown"
              : `${number(turn.input_tokens)} input tokens`}</span
          >
          <span
            >{turn.output_tokens === null
              ? "Output usage unknown"
              : `${number(turn.output_tokens)} output tokens`}</span
          >
        {/if}
        <span>{turn.calls} model {turn.calls === 1 ? "call" : "calls"}</span>
        {#if cacheShare !== null}
          <p>
            {#if cacheReads.length < turn.calls}
              At least {number(cacheShare)}% of input read from cache · {cacheReads.length}
              of {turn.calls} calls reported cache reads
            {:else}
              {number(cacheShare)}% of input read from cache
            {/if}
          </p>
        {/if}
        <p>Totals across this response’s calls; not context occupancy.</p>
      </div>
      {#if cursor}<p>Showing loaded records only.</p>{/if}
      {#if readInspection}
        <button
          type="button"
          disabled={loading}
          on:click={() => load(!!cursor)}
        >
          {error
            ? "Retry context information"
            : cursor
              ? "More context information"
              : "Refresh context information"}
        </button>
      {/if}
    </div>
  </details>
</div>

<style>
  .answer-information {
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    padding: 0;
    display: grid;
    gap: 1.25rem;
  }
  summary {
    display: flex;
    align-items: center;
    gap: 0.3rem;
    cursor: pointer;
    width: fit-content;
    min-height: 1.25rem;
    list-style: none;
  }
  summary::-webkit-details-marker {
    display: none;
  }
  summary::before {
    content: "›";
  }
  details[open] summary::before {
    content: "⌄";
  }
  summary:hover {
    color: var(--ke-text-primary);
  }
  summary:focus-visible,
  button:focus-visible {
    outline: 2px solid var(--ke-border-strong);
    outline-offset: 3px;
  }
  .information {
    display: grid;
    gap: 0.65rem;
    margin-top: 0.65rem;
    padding-left: 0.75rem;
    border-left: 1px solid var(--ke-border);
    max-width: 42rem;
  }
  p {
    margin: 0;
    line-height: 1.5;
    overflow-wrap: anywhere;
  }
  strong {
    font-weight: 550;
  }
  .model {
    color: var(--ke-text-secondary);
  }
  .call {
    display: grid;
    gap: 0.2rem;
  }
  .metrics {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
  }
  .metrics strong,
  .metrics p {
    flex-basis: 100%;
  }
  button {
    color: inherit;
    font: inherit;
    border: 0;
    background: none;
    padding: 0;
    width: fit-content;
    text-decoration: underline;
    cursor: pointer;
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  meter,
  .unknown-meter {
    appearance: none;
    -webkit-appearance: none;
    width: 1.5rem;
    height: 3px;
    border: 0;
    border-radius: var(--ke-radius-pill);
    background: var(--ke-border);
  }
  meter::-webkit-meter-bar {
    height: 3px;
    border: 0;
    border-radius: var(--ke-radius-pill);
    background: var(--ke-border);
    box-shadow: none;
  }
  meter::-webkit-meter-optimum-value {
    border-radius: var(--ke-radius-pill);
    background: var(--ke-text-tertiary);
  }
  meter::-moz-meter-bar {
    border-radius: var(--ke-radius-pill);
    background: var(--ke-text-tertiary);
  }
</style>
