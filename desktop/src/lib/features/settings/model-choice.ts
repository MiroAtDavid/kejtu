import type {
  ChatgptStatus,
  ModelSettings,
  Profile,
  Provider,
  ProviderDescriptor,
  ThinkingOption,
} from "$lib/api/wire.generated";

/** What a supplier answered when asked for its models. */
export type ModelList = {
  models: string[];
  hasMore: boolean;
  choices: { model: string; label: string }[];
};
// A provider whose plan and key are separate connections is still one provider
// to the person choosing. The plan belongs to the entry named here.
const PLANS: Partial<Record<Provider, { id: Provider; label: string }>> = {
  chatgpt: { id: "openai", label: "OpenAI" },
};
type Named = { id: Provider; label: string };
export type Entry<T extends Named = Named> = Named & { ways: T[] };

/** The entry a connection is listed under. */
export function entryOf(id: Provider): Provider {
  return PLANS[id]?.id ?? id;
}
export function isPlan(id: Provider) {
  return !!PLANS[id];
}
/** One entry per provider, from A to Z, with its plan before its key. */
export function entries<T extends Named>(providers: readonly T[]): Entry<T>[] {
  const found = new Map<Provider, Entry<T>>();
  for (const item of providers) {
    const { id, label } = PLANS[item.id] ?? item;
    const entry = found.get(id) ?? { id, label, ways: [] };
    if (isPlan(item.id)) entry.ways.unshift(item);
    else entry.ways.push(item);
    found.set(id, entry);
  }
  return [...found.values()].sort((a, b) =>
    a.label.localeCompare(b.label, "en"),
  );
}
/** The rows below a provider that can be used in more than one way, where only
 * the choice matters and not how each is set up. */
export function plainWays(entry: Entry | undefined) {
  if (!entry || entry.ways.length < 2) return [];
  return entry.ways.map(({ id, label }) =>
    isPlan(id)
      ? { id, name: label }
      : { id, name: "API key", state: "Billed per use" },
  );
}

/** Whether the plan is signed in. Read locally after the page; null until
 * that answer is there. */
export type Connected = boolean | null;

type Account = ChatgptStatus["accounts"][number];
/** The plan's own row: whose it is, or why it cannot be used. */
export function planState(account: Account | undefined) {
  return account?.status === "connected"
    ? account.label
    : account?.status === "permission_needed"
      ? "Plan usage disabled"
      : "Not signed in";
}

/** Whether new conversations could run on this supplier now. */
export function isReady(
  descriptor: ProviderDescriptor,
  saved: ModelSettings,
  chatgptConnected: Connected,
) {
  if (descriptor.id === "chatgpt") return chatgptConnected === true;
  const status = saved.key_statuses[descriptor.id];
  return (
    !descriptor.credential_required ||
    status === "saved" ||
    status === "session"
  );
}

/** What is known to be missing before this supplier can answer; empty when
 * nothing is, or while that is still being read. */
export function missing(
  descriptor: ProviderDescriptor,
  saved: ModelSettings,
  chatgptConnected: Connected,
) {
  if (descriptor.id === "chatgpt")
    return chatgptConnected === false
      ? `${descriptor.label} is not signed in.`
      : "";
  if (!descriptor.credential_required) return "";
  const status = saved.key_statuses[descriptor.id];
  return status === "missing"
    ? `${descriptor.label} has no API key yet.`
    : status === "unavailable"
      ? `The desktop keyring with the ${descriptor.label} key could not be read.`
      : "";
}

/** The way a newly picked provider starts with: its plan when that is signed
 * in or not read yet, otherwise its key when there is one. A key is billed per
 * use, so it is never what an open question falls back to. */
export function startWith(
  entry: Entry<ProviderDescriptor>,
  saved: ModelSettings,
  chatgptConnected: Connected,
) {
  const own = entry.ways.find((item) => item.id === saved.active);
  return (
    own ??
    entry.ways.find(
      (item) =>
        isReady(item, saved, chatgptConnected) ||
        (isPlan(item.id) && chatgptConnected === null),
    ) ??
    entry.ways[0]
  );
}

export function thinkingFor(
  descriptor: ProviderDescriptor,
  model: string,
): ThinkingOption[] {
  return (
    descriptor.models.find((item) => item.model === model)?.thinking_options ??
    descriptor.thinking_options ??
    []
  );
}
export function level(value: Profile["thinking_level"] | undefined | null) {
  return value === false ? "off" : value === true ? "on" : (value ?? "off");
}
export function unlevel(option: string): Profile["thinking_level"] {
  return option === "off"
    ? false
    : option === "on"
      ? true
      : (option as Profile["thinking_level"]);
}

/** The models offered for one supplier: the ones Kejtu knows for it, or, where
 * it knows none, the ones the supplier listed. The saved one is always there. */
export function modelOptions(
  descriptor: ProviderDescriptor,
  profile: Profile,
  list: ModelList | undefined,
) {
  const known = descriptor.models.map((item) => item.model);
  const names = known.length ? known : (list?.models ?? []);
  const all = names.includes(profile.model) ? names : [profile.model, ...names];
  return all.map((model) => {
    const choice = list?.choices.find((item) => item.model === model);
    const option = descriptor.models.find((item) => item.model === model);
    // A GreenPT plan key can list Flash alone. A partial inventory is
    // insufficient to rule out the other model.
    const absent =
      (descriptor.id === "chatgpt" && !!list?.choices.length && !choice) ||
      (descriptor.id === "greenpt" &&
        !!list &&
        !list.hasMore &&
        !list.models.includes(model));
    return {
      model,
      label:
        (choice?.label ?? model) +
        (option?.legacy ? " · Legacy" : "") +
        (absent
          ? descriptor.id === "greenpt"
            ? " · Unavailable with this key"
            : " · Not in this account’s model list"
          : ""),
      disabled: absent && model !== profile.model,
    };
  });
}
