import type { Picture } from "$lib/api/wire.generated";

const start = (day: Date) =>
  new Date(day.getFullYear(), day.getMonth(), day.getDate()).getTime();

// Today and yesterday by name, everything before by month. The order of the
// list is kept as the collection returned it.
export function byDay(items: Picture[], now = new Date()) {
  const today = start(now);
  const yesterday = start(
    new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1),
  );
  const days: { name: string; items: Picture[] }[] = [];
  for (const item of items) {
    const made = new Date(item.created_at);
    const day = start(made);
    const sameYear = made.getFullYear() === now.getFullYear();
    const month = made.toLocaleDateString("en", {
      month: "long",
      ...(sameYear ? {} : { year: "numeric" }),
    });
    const name =
      day >= today
        ? "Today"
        : day === yesterday
          ? "Yesterday"
          : sameYear && made.getMonth() === now.getMonth()
            ? "Earlier in " + month
            : month;
    const group = days.find((other) => other.name === name);
    if (group) group.items.push(item);
    else days.push({ name, items: [item] });
  }
  return days;
}

// "Today, 16:21", "Yesterday, 22:10", "19 December, 23:05".
export function madeAt(item: Picture, now = new Date()) {
  const made = new Date(item.created_at);
  const day = start(made);
  const time = made.toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
  const name =
    day >= start(now)
      ? "Today"
      : day ===
          start(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1))
        ? "Yesterday"
        : made.toLocaleDateString("en-GB", {
            day: "numeric",
            month: "long",
            ...(made.getFullYear() === now.getFullYear()
              ? {}
              : { year: "numeric" }),
          });
  return name + ", " + time;
}
