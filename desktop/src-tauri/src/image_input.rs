//! Explicit composer paste and OS image drop. No path-based file reader is exposed to JS.
use base64::Engine;
use serde::Serialize;
use std::io::Read;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::{Duration, Instant};
use tauri::{Emitter, Manager};

const MAX_BYTES: usize = 1_400_000;
const MAX_IMAGES: usize = 32;
const DROP_LIFETIME: Duration = Duration::from_secs(30);

#[derive(Default)]
pub struct ImageInput(Mutex<Drops>);

#[derive(Default)]
struct Drops {
    sequence: u64,
    current: Option<DropGrant>,
}

struct DropGrant {
    token: String,
    created: Instant,
    paths: Vec<Option<PathBuf>>,
}

impl Drops {
    fn offer(&mut self, paths: Vec<PathBuf>, now: Instant) -> Result<String, String> {
        self.current = None;
        if paths.is_empty() || paths.len() > MAX_IMAGES {
            return Err("Drop between 1 and 32 PNG or JPEG images.".into());
        }
        self.sequence = self
            .sequence
            .checked_add(1)
            .ok_or("Image drop counter exhausted.")?;
        let token = format!("{}-{}", std::process::id(), self.sequence);
        self.current = Some(DropGrant {
            token: token.clone(),
            created: now,
            paths: paths.into_iter().map(Some).collect(),
        });
        Ok(token)
    }

    fn take(&mut self, token: &str, index: usize, now: Instant) -> Result<PathBuf, String> {
        let grant = self.current.as_mut().ok_or("Drop the image again.")?;
        if now.duration_since(grant.created) > DROP_LIFETIME {
            self.current = None;
            return Err("The image drop expired. Drop the image again.".into());
        }
        if grant.token != token {
            return Err("This image drop is no longer current.".into());
        }
        grant
            .paths
            .get_mut(index)
            .and_then(Option::take)
            .ok_or_else(|| "This dropped image is unavailable. Drop it again.".into())
    }
}

fn image_url(bytes: &[u8]) -> Result<String, String> {
    if bytes.is_empty() || bytes.len() > MAX_BYTES {
        return Err("Choose an image smaller than 1.4 MB.".into());
    }
    let mime = if bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        "image/png"
    } else if bytes.starts_with(b"\xff\xd8\xff") {
        "image/jpeg"
    } else {
        return Err("Choose a PNG or JPEG image.".into());
    };
    // Preserve the OS-provided bytes; the existing ingress validates the container.
    Ok(format!(
        "data:{mime};base64,{}",
        base64::engine::general_purpose::STANDARD.encode(bytes)
    ))
}

fn read_image(path: PathBuf) -> Result<Option<String>, String> {
    if !path.is_absolute() {
        // A non-file drag can arrive as a relative path. Never try to open it.
        return Ok(None);
    }
    let mut options = std::fs::OpenOptions::new();
    options.read(true);
    // An explicitly dropped special file must not block a worker on open/read.
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NONBLOCK);
    }
    let file = options
        .open(path)
        .map_err(|_| "The dropped image could not be opened.")?;
    let info = file
        .metadata()
        .map_err(|_| "The dropped image could not be read.")?;
    if !info.is_file() {
        return Err("Drop an image file, not a folder or special file.".into());
    }
    if info.len() == 0 || info.len() > MAX_BYTES as u64 {
        return Err("Choose an image smaller than 1.4 MB.".into());
    }
    let mut bytes = Vec::with_capacity(info.len() as usize);
    file.take((MAX_BYTES + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|_| "The dropped image could not be read.")?;
    image_url(&bytes).map(Some)
}

#[derive(Clone, Serialize)]
struct DropNotice {
    kind: &'static str,
    x: f64,
    y: f64,
    token: Option<String>,
    count: usize,
    error: Option<String>,
}

pub fn connect(app: &tauri::App) {
    app.manage(ImageInput::default());
    let Some(window) = app.get_webview_window("main") else {
        return;
    };
    let handle = window.clone();
    window.on_window_event(move |event| {
        let tauri::WindowEvent::DragDrop(event) = event else {
            return;
        };
        let (kind, position, paths) = match event {
            tauri::DragDropEvent::Enter { position, .. } => ("over", Some(position), None),
            tauri::DragDropEvent::Over { position } => ("over", Some(position), None),
            tauri::DragDropEvent::Drop { paths, position } => ("drop", Some(position), Some(paths)),
            tauri::DragDropEvent::Leave => ("leave", None, None),
            _ => return,
        };
        // Wry 0.55's GTK coordinates are already logical widget coordinates.
        // Other backends supply physical coordinates, as the Tauri type promises.
        #[cfg(target_os = "linux")]
        let scale = 1.0;
        #[cfg(not(target_os = "linux"))]
        let scale = handle.scale_factor().unwrap_or(1.0);
        let mut notice = DropNotice {
            kind,
            x: position.map_or(0.0, |p| p.x / scale),
            y: position.map_or(0.0, |p| p.y / scale),
            token: None,
            count: 0,
            error: None,
        };
        if let Some(paths) = paths {
            notice.count = paths.len();
            let state = handle.state::<ImageInput>();
            match state.0.lock().unwrap().offer(paths.clone(), Instant::now()) {
                Ok(token) => notice.token = Some(token),
                Err(error) => notice.error = Some(error),
            };
        }
        let _ = handle.emit("kejtu-image-input", notice);
    });
}

#[tauri::command]
pub async fn read_dropped_image(
    window: tauri::WebviewWindow,
    state: tauri::State<'_, ImageInput>,
    token: String,
    index: usize,
) -> Result<Option<String>, String> {
    if window.label() != "main" {
        return Err("Image input is unavailable here.".into());
    }
    let path = state
        .0
        .lock()
        .map_err(|_| "Image input is unavailable.")?
        .take(&token, index, Instant::now())?;
    tauri::async_runtime::spawn_blocking(move || read_image(path))
        .await
        .map_err(|_| "The dropped image could not be read.".to_string())?
}

#[cfg(target_os = "linux")]
#[derive(Serialize)]
#[serde(tag = "kind", content = "value", rename_all = "lowercase")]
pub enum ClipboardPaste {
    Text(String),
    Image(String),
}

#[cfg(target_os = "linux")]
type ClipboardSender = tokio::sync::oneshot::Sender<Result<Option<ClipboardPaste>, String>>;

// WSLg bridges Windows clipboard bitmaps as image/bmp. Bound the raw
// transfer and decoded pixels independently of the 1.4 MB PNG attachment cap.
#[cfg(target_os = "linux")]
const MAX_BITMAP_SIDE: u32 = 4096;
#[cfg(target_os = "linux")]
const MAX_BITMAP_BYTES: usize = 4 * (MAX_BITMAP_SIDE as usize).pow(2) + 4096;
#[cfg(target_os = "linux")]
const BITMAP_LIMIT: &str = "Copy a smaller screenshot (up to 4096 × 4096 pixels).";

#[cfg(target_os = "linux")]
fn bitmap_image_url(bytes: &[u8]) -> Result<String, String> {
    use gtk::gdk_pixbuf::{prelude::PixbufLoaderExt, PixbufLoader};

    const INVALID: &str = "The clipboard bitmap could not be read.";
    if bytes.len() > MAX_BITMAP_BYTES {
        return Err(BITMAP_LIMIT.into());
    }
    // Check Windows DIB dimensions before GdkPixbuf allocates any pixels.
    let header = bytes
        .get(..26)
        .filter(|h| h.starts_with(b"BM"))
        .ok_or(INVALID)?;
    let dib_size = u32::from_le_bytes(header[14..18].try_into().unwrap());
    if !matches!(dib_size, 40 | 52 | 56 | 108 | 124) || bytes.len() < 14 + dib_size as usize {
        return Err(INVALID.into());
    }
    let width = i32::from_le_bytes(header[18..22].try_into().unwrap());
    let height = i32::from_le_bytes(header[22..26].try_into().unwrap());
    if width <= 0
        || width as u32 > MAX_BITMAP_SIDE
        || !(1..=MAX_BITMAP_SIDE).contains(&height.unsigned_abs())
    {
        return Err(BITMAP_LIMIT.into());
    }
    let loader = PixbufLoader::with_type("bmp").map_err(|_| INVALID)?;
    let written = loader.write(bytes);
    let closed = loader.close();
    written.and(closed).map_err(|_| INVALID)?;
    let bitmap = loader.pixbuf().ok_or(INVALID)?;
    let png = bitmap.save_to_bufferv("png", &[]).map_err(|_| INVALID)?;
    image_url(&png)
}

#[cfg(target_os = "linux")]
fn clipboard_image(
    clipboard: &gtk::Clipboard,
    formats: &'static [&'static str],
    sender: ClipboardSender,
) {
    let Some((&format, rest)) = formats.split_first() else {
        let _ = sender.send(Ok(None));
        return;
    };
    clipboard.request_contents(&gtk::gdk::Atom::intern(format), move |clipboard, data| {
        if sender.is_closed() {
            return;
        }
        if data.length() <= 0 {
            clipboard_image(clipboard, rest, sender);
        } else if format == "image/bmp" {
            if data.length() as usize > MAX_BITMAP_BYTES {
                let _ = sender.send(Err(BITMAP_LIMIT.into()));
                return;
            }
            // Decode and compress away from the GTK UI thread.
            let bytes = data.data();
            tauri::async_runtime::spawn_blocking(move || {
                if !sender.is_closed() {
                    let _ = sender
                        .send(bitmap_image_url(&bytes).map(|url| Some(ClipboardPaste::Image(url))));
                }
            });
        } else {
            let result = if data.length() as usize > MAX_BYTES {
                Err("Choose an image smaller than 1.4 MB.".into())
            } else {
                image_url(&data.data()).map(|url| Some(ClipboardPaste::Image(url)))
            };
            let _ = sender.send(result);
        }
    });
}

#[cfg(target_os = "linux")]
#[tauri::command]
pub async fn read_composer_clipboard(
    window: tauri::WebviewWindow,
    prefer_text: bool,
) -> Result<Option<ClipboardPaste>, String> {
    if window.label() != "main" {
        return Err("Clipboard input is unavailable here.".into());
    }
    const IMAGE_FORMATS: &[&str] = &["image/png", "image/jpeg", "image/bmp"];
    let (sender, receiver) = tokio::sync::oneshot::channel();
    // No polling or startup reads: this is called by an explicit paste only.
    window
        .run_on_main_thread(move || {
            let clipboard = gtk::Clipboard::get(&gtk::gdk::SELECTION_CLIPBOARD);
            if prefer_text {
                clipboard.request_text(move |clipboard, text| match text {
                    // Bound the text passed through IPC; the composer still enforces
                    // the conversation's own (possibly smaller) message limit.
                    Some(text) if text.len() > 4 * 1024 * 1024 => {
                        let _ = sender.send(Err("Clipboard text is too large to paste.".into()));
                    }
                    Some(text) if !text.is_empty() => {
                        let _ = sender.send(Ok(Some(ClipboardPaste::Text(text.to_owned()))));
                    }
                    _ if !sender.is_closed() => clipboard_image(clipboard, IMAGE_FORMATS, sender),
                    _ => {}
                });
            } else {
                clipboard_image(&clipboard, IMAGE_FORMATS, sender);
            }
        })
        .map_err(|_| "The clipboard could not be read.")?;
    tokio::time::timeout(Duration::from_secs(3), receiver)
        .await
        .map_err(|_| "The clipboard did not respond. Try pasting again.")?
        .map_err(|_| "The clipboard could not be read.".to_string())?
}


