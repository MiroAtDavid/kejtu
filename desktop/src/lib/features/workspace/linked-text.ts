import { previewFile } from "../chat/file-links";
import type { PreviewLink } from "./html-preview";

export type TextPosition = { offset: number; line: number };
export type TextSection = { text: string; next: TextPosition | null };

// Match the local editor's 2 MiB working size. Each native read is at most
// 32 KiB and can stop a few bytes earlier to leave a UTF-8 character intact.
const sectionBytes = 2 * 1024 * 1024;
const frameBytes = 32768;

function splitSection(text: string, start: TextPosition): TextSection {
  // Start the next section at a line boundary. A trailing CR may be the
  // first byte of a CRLF split between native reads.
  let line = start.line;
  let end = 0;
  let display = 0;
  for (const match of text.matchAll(/\r\n?|\n/g)) {
    if (match[0] === "\r" && match.index + 1 === text.length) break;
    display = match.index;
    end = display + match[0].length;
    line++;
  }
  // An individual line can exceed the working size. Continue that line
  // under the same number without dropping any of its content.
  if (!end) display = end = text.length - Number(text.endsWith("\r"));
  const offset =
    start.offset + new TextEncoder().encode(text.slice(0, end)).length;
  return { text: text.slice(0, display), next: { offset, line } };
}

/** A tab retains only the link. Recheck authority and identity on every read. */
export async function readLinkedText(
  link: PreviewLink,
  start: TextPosition,
  current: () => boolean,
  format: "text" | "markdown",
): Promise<TextSection | undefined> {
  const { conversation, path, version } = link;
  let offset = start.offset;
  let size: number | undefined;
  const parts: string[] = [];
  while (current()) {
    const page = await previewFile(conversation, path, {
      version_id: version,
      offset,
    });
    if (!current()) return;
    if (
      page.kind !== "text" ||
      page.path !== path ||
      page.version !== version ||
      page.offset !== offset ||
      (size !== undefined && size !== page.size)
    )
      throw Error("This file changed. Reopen its link.");
    size = page.size;
    if (format === "markdown" && size > 200_000)
      throw Error(
        "This file is too large to format. Choose Source to read it.",
      );
    const length = new TextEncoder().encode(page.content).length;
    const end = offset + length;
    if (
      !Number.isSafeInteger(size) ||
      length > frameBytes ||
      end !== (page.next_offset ?? size) ||
      (page.next_offset !== null && (!length || end >= size))
    )
      throw Error("Could not read the full file. Reopen its link.");
    parts.push(page.content);
    if (page.next_offset === null) return { text: parts.join(""), next: null };
    offset = page.next_offset;
    if (offset - start.offset > sectionBytes - frameBytes)
      return splitSection(parts.join(""), start);
  }
}
