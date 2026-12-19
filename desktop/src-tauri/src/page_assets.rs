//! A private URI scheme, NOT a filesystem or a listening HTTP server. The
//! backend owns the pinned entry, path validation and live permission checks.
use crate::{backend::request_id, wire, Session};
use base64::{engine::general_purpose::STANDARD, Engine};
use gtk::{gio, glib};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{cell::Cell, rc::Rc};
use tauri::{AppHandle, Manager, Url};
use webkit2gtk::{
    SecurityManagerExt, URISchemeRequest, URISchemeRequestExt, WebContext, WebContextExt,
};

const SCHEME: &str = "ke-page";
const ROOT: &str = "ke-page://preview.invalid/";

pub fn path(uri: &str) -> Option<String> {
    let encoded = uri.strip_prefix(ROOT)?.split(['?', '#']).next()?;
    if encoded.is_empty() || encoded.len() > 49152 || encoded.contains('\\') {
        return None;
    }
    let decoded = glib::uri_unescape_string(encoded, Some("\\"))?;
    if decoded
        .split('/')
        .any(|p| p.is_empty() || p == "." || p == "..")
    {
        return None;
    }
    Some(decoded.to_string())
}

pub fn address(entry: &str) -> Option<Url> {
    let mut url = Url::parse(ROOT).ok()?;
    url.path_segments_mut()
        .ok()?
        .clear()
        .extend(entry.split('/'));
    (path(url.as_str())?.as_str() == entry).then_some(url)
}

#[derive(Deserialize)]
struct Chunk {
    mime: String,
    data: String,
    size: usize,
    sha256: String,
}

async fn read(app: AppHandle, mut bound: Value, name: String) -> Option<(String, Vec<u8>)> {
    let mut digest = String::new();
    let mut bytes = Vec::new();
    loop {
        bound["data"] =
            json!({"action":"asset", "name": name, "offset":bytes.len(), "digest":digest});
        let request = json!({"protocol": wire::PROTOCOL, "request_id":request_id(), "operation":"workspace",
            "arguments":{"action":"materials.preview", "payload_json":bound.to_string()}});
        let result = {
            let state = app.state::<Session>();
            let mut session = state.lock().await;
            session.as_mut().ok()?.request(request).await.ok()?
        };
        let part: Chunk = serde_json::from_str(result["data"]["result_json"].as_str()?).ok()?;
        if part.size > 8 * 1024 * 1024
            || part.sha256.len() != 64
            || (!digest.is_empty() && part.sha256 != digest)
        {
            return None;
        }
        digest = part.sha256;
        STANDARD.decode_vec(&part.data, &mut bytes).ok()?;
        if bytes.len() == part.size {
            return Some((part.mime, bytes));
        }
        if bytes.len() > part.size || part.data.is_empty() {
            return None;
        }
    }
}

fn reject(request: &URISchemeRequest) {
    request.finish_error(&mut glib::Error::new(
        gio::IOErrorEnum::PermissionDenied,
        "Unavailable preview resource",
    ));
}

pub fn register(ctx: &WebContext, app: AppHandle, bound: Value) -> Result<(), String> {
    let policy = ctx
        .security_manager()
        .ok_or("No preview security manager.")?;
    policy.register_uri_scheme_as_cors_enabled(SCHEME);
    policy.register_uri_scheme_as_display_isolated(SCHEME);
    let count = Rc::new(Cell::new(0usize));
    let remaining = Rc::new(Cell::new(32 * 1024 * 1024usize));
    let pending = Rc::new(Cell::new(0u32));
    ctx.register_uri_scheme(SCHEME, move |request| {
        let Some(name) = request.uri().and_then(|uri| path(&uri)) else {
            return reject(request);
        };
        if request.http_method().as_deref() != Some("GET")
            || count.get() >= 256
            || pending.get() >= 32
            || remaining.get() == 0
        {
            return reject(request);
        }
        count.set(count.get() + 1);
        pending.set(pending.get() + 1);
        let request = request.clone();
        let (remaining, pending) = (remaining.clone(), pending.clone());
        let task = tauri::async_runtime::spawn(read(app.clone(), bound.clone(), name));
        glib::MainContext::default().spawn_local(async move {
            let result = task.await;
            pending.set(pending.get() - 1);
            let Ok(Some((mime, bytes))) = result else {
                return reject(&request);
            };
            let len = bytes.len();
            if len > remaining.get() {
                return reject(&request);
            }
            remaining.set(remaining.get() - len);
            let stream = gio::MemoryInputStream::from_bytes(&glib::Bytes::from_owned(bytes));
            request.finish(&stream, len as i64, Some(&mime));
        });
    });
    Ok(())
}
