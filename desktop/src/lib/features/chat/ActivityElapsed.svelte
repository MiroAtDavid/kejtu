<script lang="ts">
  export let seconds: number | undefined = undefined;

  function duration(value: number) {
    if (value < 60) return `${value}s`;
    const minutes = Math.floor(value / 60);
    const tail = String(value % 60).padStart(2, "0");
    if (minutes < 60) return `${minutes}:${tail}`;
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}:${tail}`;
  }
</script>

<span
  class="elapsed"
  role="timer"
  aria-label="Time on this action"
  aria-live="off"
  aria-hidden={seconds === undefined || seconds < 10}
  title="Time on this action"
  >{seconds !== undefined && seconds >= 10 ? duration(seconds) : ""}</span
>

<style>
  .elapsed {
    flex: 0 0 7.5ch;
    margin-inline-start: auto;
    color: var(--ke-text-tertiary);
    font-size: var(--ke-text-xs);
    font-variant-numeric: tabular-nums;
    text-align: end;
    white-space: nowrap;
  }
</style>
