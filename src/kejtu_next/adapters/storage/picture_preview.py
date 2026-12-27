"""Decode a verified local Gallery original into a disposable chat preview."""
import base64
from io import BytesIO

from ...core.records import Failure
from ...core.vision import inspect_image


def preview(mime, original):
    # No paths, provider metadata, embedded thumbnails or EXIF leave this adapter.
    # Restrict the decoder before loading any pixels, even for an older archive.
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise Failure('picture_preview', 'The local picture resizer is unavailable.') from None
    try:
        kind = {'image/jpeg': 'JPEG', 'image/png': 'PNG'}[mime]
        with Image.open(BytesIO(original), formats=[kind]) as image:
            if max(image.size) > 8192 or image.width * image.height > 32 * 1024 * 1024:
                raise ValueError
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            oriented = ImageOps.exif_transpose(image).convert('RGBA')
            rgb = Image.new('RGB', oriented.size, 'white')
            rgb.paste(oriented, mask=oriented.getchannel('A'))
            output = BytesIO()
            rgb.save(output, 'JPEG', quality=88)
        return inspect_image('image/jpeg', base64.b64encode(output.getvalue()).decode('ascii'), side=512)
    except (OSError, ValueError, KeyError, SyntaxError, Image.DecompressionBombError):
        raise Failure('picture_preview', 'The saved picture could not be previewed.') from None
