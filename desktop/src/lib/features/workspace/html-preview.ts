import { identity } from "$lib/api/client";
import {
  checkImageCapacity,
  draftImages,
  imageAllowance,
  validateDraftImage,
  withImages,
} from "$lib/features/chat/images";
import { workspaceRequest } from "./workspace";

export const PREVIEW_CHAT = Symbol("html-preview-chat");
export type PreviewImage = { path: string; image: string };
export type CapturePreview = (
  allowance: (path: string) => number,
) => Promise<PreviewImage>;
export type ShowPreview = (capture: CapturePreview) => Promise<void>;

function captionedDraft(draft: string, path: string) {
  const parts = draftImages(draft);
  const caption = "Preview of " + path;
  const text = parts.text ? parts.text + "\n\n" + caption : caption;
  return { text, images: parts.images };
}

export function previewImageAllowance(
  draft: string,
  path: string,
  maximum: number | null,
) {
  if (maximum === null) return 0;
  const { text, images } = captionedDraft(draft, path);
  const existing = images.reduce((size, image) => size + image.length + 1, 0);
  return imageAllowance(text, 1, maximum - existing);
}

export function withPreviewImage(
  draft: string,
  frame: PreviewImage,
  maximum: number | null,
) {
  validateDraftImage(frame.image);
  const { text, images } = captionedDraft(draft, frame.path);
  images.push(frame.image);
  checkImageCapacity(
    text,
    images.map((image) => image.length),
    maximum,
  );
  return withImages(text, images);
}

export type PreviewFrame = {
  width: number;
  height: number;
  path: string;
  image?: string;
};
export type PreviewEvent = { action: string; [key: string]: string | number };

export function previewSession(courseId: string, file: string) {
  const session = identity();
  return (data: PreviewEvent) =>
    workspaceRequest<PreviewFrame>("materials.preview", {
      course_id: courseId,
      path: file,
      session,
      data,
    });
}
