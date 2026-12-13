import { readable } from "svelte/store";
import { readLinkedDocument } from "../workspace/document-bytes";
import { imagePath, previewFile } from "./file-links";
import { queuedImage, type GalleryLink } from "./images";

/** A click groups paths, without importing files into a message or the archive.
 * The native reader checks the conversation grant and version on each read. */
export function linkedGallery(
  conversation: string,
  selected: string,
  paths: string[],
): GalleryLink {
  let active = false;
  const current = () => active;
  const items = paths.filter(imagePath).map((path) => ({
    id: path,
    async load() {
      if (!current()) throw new Error("This gallery has closed.");
      const file = await previewFile(conversation, path);
      if (file.kind !== "image")
        throw new Error("This file is not an available image.");
      const { bytes } = await readLinkedDocument(
        conversation,
        file.path,
        file.version,
        current,
      );
      // A data URL has the same lifetime as the displayed tile. Avoid retaining
      // blob URLs for every full-size file ever visited in this gallery.
      return new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () =>
          reject(new Error("This image could not be read."));
        reader.readAsDataURL(new Blob([bytes], { type: file.mime }));
      });
    },
  }));
  return {
    images: readable(items, () => {
      active = true;
      return () => {
        active = false;
      };
    }),
    index: items.findIndex((item) => item.id === selected),
    load: (image) => queuedImage(image.load!),
  };
}
