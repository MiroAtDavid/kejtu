import type {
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
// Every provider is offered, always in this order. A plan comes before the
// key of the same maker; a provider this list does not know yet goes last.
const ORDER: Provider[] = [
  "chatgpt",
  "openai",
  "deepseek",
  "kimi",
  "greenpt",
  "anthropic",
  "ollama",
];
export function ordered(providers: ProviderDescriptor[]) {
  const place = (item: ProviderDescriptor) => {
    const index = ORDER.indexOf(item.id);
    return index < 0 ? ORDER.length : index;
  };
  return [...providers].sort((a, b) => place(a) - place(b));
}

/** Whether the plan is signed in. Read locally after the page; null until
 * that answer is there. */
export type Connected = boolean | null;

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
