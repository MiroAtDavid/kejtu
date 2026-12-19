import { request } from "$lib/api/client";
import type { Arguments, Results } from "$lib/api/wire.generated";

// Only these reads may be repeated. In particular, a lost submit acknowledgement
// belongs to mutation.lookup, even when the underlying transport error is identical.
type ChatRead =
  | "conversations.list"
  | "turns.page"
  | "body.view"
  | "body.read"
  | "turn.stream"
  | "turn.status";

const delays = [200, 600, 1200];

function interrupted(error: unknown) {
  // Native refusals and protocol/integrity errors must reach the caller.
  if (error instanceof Error && "code" in error) return false;
  const message = error instanceof Error ? error.message : error;
  return (
    message === "native transport unavailable" ||
    message === "native response unavailable"
  );
}

export async function readChat<O extends ChatRead>(
  operation: O,
  args: Arguments[O],
  current: () => boolean,
): Promise<Results[O]> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await request(operation, args);
    } catch (error) {
      if (attempt === delays.length || !interrupted(error) || !current())
        throw error;
      // Retain the exact read position. A later response still has to pass
      // the normal identity, epoch, offset and digest checks.
      await new Promise((resolve) => setTimeout(resolve, delays[attempt]));
      if (!current()) throw error;
    }
  }
}
