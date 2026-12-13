/** Opt-in fake-only desktop acceptance probe. Runs from the real chat UI, not a model tool. */
import type { Arguments, Results } from "$lib/api/wire.generated";
import { tick } from "svelte";
import { request, recordRendered } from "$lib/api/client";

const key = () => crypto.randomUUID().replaceAll("-", "");
const sleep = () => new Promise<void>((resolve) => setTimeout(resolve, 80));
async function until<T>(read: () => T | null): Promise<T> {
  const end = performance.now() + 20_000;
  while (performance.now() < end) {
    await tick();
    const result = read();
    if (result !== null) return result;
    await sleep();
  }
  throw Error(
    "Timed out waiting for the simulated result in the assigning chat.",
  );
}

/** Compare rendered code bodies to the exact answer returned by body.read, not to just a heading. */
export function matchesWorkerAnswer(turn: Element, answer: string): boolean {
  const diff = /```diff\n([\s\S]+?)```/.exec(answer)?.[1];
  const output = /Independent reviewer output:\n\n```text\n([\s\S]+?)```/.exec(
    answer,
  )?.[1];
  const bodies = [...turn.querySelectorAll("pre code")].map((el) =>
    el.textContent?.replace(/\n$/, ""),
  );
  return (
    !!diff &&
    !!output &&
    answer.startsWith("**Verified in the simulation**") &&
    !!turn.textContent?.includes("Verified in the simulation") &&
    diff.includes("+GREETING = 'Hello, worker!'") &&
    output.includes("test_default_greeting") &&
    output.includes("OK") &&
    bodies.includes(diff.replace(/\n$/, "")) &&
    bodies.includes(output.replace(/\n$/, ""))
  );
}

type UI = {
  draftProject: (id: string) => Promise<void>;
  send: (text: string) => Promise<Results["turn.submit"] | undefined>;
  open: (id: string) => Promise<void>;
  current: () => string;
  idle: () => boolean;
};
export async function workerDesktopSmoke(ui: UI) {
  const hello = await request("hello", {});
  if (
    import.meta.env.VITE_KEJTU_WORKER_SMOKE !== "1" ||
    !hello.worker_smoke_id ||
    hello.provider_mode !== "development_fake" ||
    hello.capabilities.host_development
  )
    throw Error("Worker smoke requires an isolated fake-only launch.");
  if ((await request("conversations.list", { cursor: null })).items.length)
    throw Error("Worker smoke refuses an existing profile.");
  async function workspace(
    action: Arguments["workspace"]["action"],
    values: Record<string, unknown> = {},
  ) {
    const r = await request("workspace", {
      action,
      payload_json: JSON.stringify(values),
    });
    return JSON.parse(r.result_json);
  }
  const settings = await workspace("settings.read");
  await workspace("settings.save", {
    settings: { ...settings.settings, university_enabled: true },
    expected_revision: settings.revision,
    expected_layout_revision: settings.layout_revision,
    mutation_key: key(),
  });
  const project = await workspace("record.save", {
    kind: "semester",
    mutation_key: key(),
    data: {
      title: "Worker desktop check",
      starts_on: null,
      ends_on: null,
      timezone: "UTC",
      breaks: [],
    },
  });
  const other = (
    await request("conversation.create", {
      mutation_key: key(),
      project_id: project.id,
    })
  ).conversation_id;
  await ui.draftProject(project.id);
  const accepted = await ui.send("Run the simulated coding worker");
  if (!accepted) throw Error("Worker turn was not accepted.");
  const cid = await until(() =>
    ui.idle() && ui.current() ? ui.current() : null,
  );
  if (
    cid === other ||
    (await workspace("conversation.project", { conversation_id: cid }))
      .project_id !== project.id
  )
    throw Error("Wrong assigning chat.");
  const page = await request("turns.page", { conversation_id: cid });
  const one = page.items[0];
  if (
    page.items.length !== 1 ||
    one.id !== accepted.turn_id ||
    one.status !== "completed"
  )
    throw Error("Expected one completed simulated job.");
  const turn = await request("turn.status", { turn_id: one.id });
  const body = turn.bodies.find((b) => b.role === "answer");
  if (!body) throw Error("Missing worker answer.");
  const answer = await request("body.read", {
    conversation_id: cid,
    turn_id: one.id,
    body_id: body.body_id,
    offset: 0,
    maximum_bytes: 32768,
  });
  if (!answer.complete) throw Error("Incomplete worker answer.");
  const diff = /```diff\n([\s\S]+?)```/.exec(answer.content)?.[1];
  if (!diff) throw Error("Missing returned diff.");
  const digest = [
    ...new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(diff)),
    ),
  ]
    .map((n) => n.toString(16).padStart(2, "0"))
    .join("");
  if (!answer.content.includes("Patch SHA-256: `" + digest + "`"))
    throw Error("Diff digest mismatch.");
  await until(() => {
    const el = document.querySelector(`.turns [data-turn="${one.id}"]`);
    return el &&
      el.getBoundingClientRect().height > 0 &&
      matchesWorkerAnswer(el, answer.content)
      ? true
      : null;
  });
  await ui.open(other);
  if (
    ui.current() !== other ||
    (await request("turns.page", { conversation_id: other })).items.length ||
    document.querySelector(".turns [data-turn]")
  )
    throw Error("Worker result leaked into the second chat.");
  await recordRendered("worker");
  // A normal window close lets the backend release its owned processes.
  const { getCurrentWindow } = await import("@tauri-apps/api/window");
  await getCurrentWindow().close();
}
