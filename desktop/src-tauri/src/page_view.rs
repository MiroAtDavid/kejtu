//! The human-facing page is a GTK sibling of the app, not a Tauri Webview.
//! No application URL, initialization script, shared context, opener or IPC.
#[path = "page_assets.rs"]
mod assets;
use base64::{engine::general_purpose::STANDARD, Engine};
use gtk::{gdk, gdk_pixbuf::Pixbuf, glib, prelude::*, Overlay};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    cell::{Cell, RefCell},
    collections::HashMap,
    rc::Rc,
};
use tauri::{ipc::Channel, Url, WebviewWindow};
use webkit2gtk as wk;
use webkit2gtk::{
    AuthenticationRequestExt, ContextMenuExt, DownloadExt, FileChooserRequestExt,
    FindControllerExt, HitTestResultExt, NavigationPolicyDecisionExt, PermissionRequestExt,
    PolicyDecisionExt, ResponsePolicyDecisionExt, SettingsExt, URIRequestExt, WebContextExt,
    WebView, WebViewExt, WebsiteDataManagerExt,
};

const CLOSED: &str = "This page has closed. Reopen it to continue.";
const UNAVAILABLE: &str = "The isolated native browser is unavailable.";

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "lowercase", deny_unknown_fields)]
pub enum Grant {
    Network {
        url: String,
        origin: Option<String>,
        port: u16,
        password: String,
    },
    Offline {
        entry: String,
        path: String,
        course_id: Option<String>,
        conversation_id: Option<String>,
    },
}

#[derive(Clone, Debug, PartialEq)]
enum Scope {
    Public,
    Local(String),
    Offline,
}

impl Scope {
    fn permits_request(&self, raw: &str, method: Option<&str>) -> bool {
        // WebKit reports no HTTP method on policy decisions for private
        // schemes. The actual asset handler still requires an explicit GET.
        self.allows(raw)
            && (matches!(method, Some("GET" | "HEAD"))
                || *self == Self::Offline && method.is_none())
    }

    fn allows(&self, raw: &str) -> bool {
        if *self == Self::Offline {
            return assets::path(raw).is_some();
        }
        if raw.len() > 2048
            || raw.contains('\\')
            || raw.chars().any(|c| c.is_control() || c.is_whitespace())
        {
            return false;
        }
        let Ok(url) = Url::parse(raw) else {
            return false;
        };
        if !url.username().is_empty() || url.password().is_some() {
            return false;
        }
        match self {
            Self::Public => {
                matches!(url.scheme(), "http" | "https")
                    && url.port().is_none()
                    && url
                        .host_str()
                        .is_some_and(|host| !matches!(host, "localhost" | "127.0.0.1" | "[::1]"))
            }
            Self::Local(origin) => {
                url.scheme() == "http"
                    && matches!(url.host_str(), Some("localhost" | "127.0.0.1"))
                    && matches!(url.port(), Some(1024..=65535))
                    && url.port() != Some(1431)
                    && url.origin().ascii_serialization() == format!("http://{origin}")
            }
            Self::Offline => false,
        }
    }

    fn csp(&self) -> &'static str {
        // Additive, including subsequent navigations. HTTPS tunnels can't
        // inspect verbs: no scripted connections or workers on public pages.
        // A form is a navigation, and every navigation is decided below by
        // its verb: a site's search box (GET) works, a POST never leaves.
        // A page may ask for a new tab so that the decision can open the
        // link here instead; no second view is ever created. Local GETs are
        // separately enforced by the broker.
        match self {
            Self::Public => "default-src http: https: data: blob: 'unsafe-inline' 'unsafe-eval'; connect-src 'none'; frame-src 'none'; object-src 'none'; worker-src 'none'; form-action http: https:; base-uri 'self'; sandbox allow-scripts allow-same-origin allow-forms allow-popups",
            Self::Local(_) => "default-src 'self' data: blob: 'unsafe-inline' 'unsafe-eval'; connect-src 'self'; frame-src 'none'; object-src 'none'; worker-src 'none'; form-action 'self'; base-uri 'self'; sandbox allow-scripts allow-same-origin allow-forms allow-popups",
            Self::Offline => "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; connect-src 'self'; frame-src 'none'; object-src 'none'; worker-src 'none'; form-action 'none'; base-uri 'self'; sandbox allow-scripts allow-same-origin",
        }
    }
}

// Only the GTK event thread ever owns a widget. One ephemeral session per
// kind, matching the two backend owners. Late commands require the exact id.
struct Page {
    view: WebView,
    scope: Scope,
    revision: Rc<Cell<u64>>,
    pointing: Rc<Pointing>,
}

// Pointing at a part of the page: Quote with nothing selected. While it
// lasts this widget owns the pointer: the page sees no move, press or
// release, nothing is written into it, and the outline is the widget's own
// drawing, so it is in no capture. The page is asked one fixed, read-only
// question with typed numbers; a script world keeps nothing between two
// calls on this WebKit, so neither does the question.
struct Pointing {
    out: PageEvents,
    on: Cell<bool>,
    pointer: Cell<Option<(f64, f64)>>,
    asking: Cell<bool>,
    taking: Cell<bool>,
    pressed: Cell<bool>,
    touched: Cell<bool>,
    outline: Cell<Option<(f64, f64, f64, f64)>>,
    cursor: RefCell<Option<gdk::Cursor>>,
    watch: RefCell<Option<(gdk::Window, glib::SignalHandlerId)>>,
    held: RefCell<Option<(u64, Pixbuf)>>,
}

#[derive(Deserialize)]
struct Block {
    picture: bool,
    name: String,
    text: String,
    x: f64,
    y: f64,
    w: f64,
    h: f64,
}

// Arguments x, y (page pixels), take and own (0 or 1; a boolean argument is
// refused). Answers '' or one JSON object. Never a form field or its value,
// never an address; a tag, id and class names only on the reader's own pages.
const BLOCK_AT: &str = r#"
const PICTURE = /^(img|svg|canvas|video|picture|figure)$/, WHOLE = /^(table|pre|button|summary)$/;
const root = document.documentElement, body = document.body;
let el = document.elementFromPoint(x, y);
const outer = el && (el.closest('figure') || el.closest('table'));
if (outer) el = outer;
let box = null;
while (el && el !== root && el !== body) {
  const tag = el.localName;
  if (/^(input|textarea|select|option)$/.test(tag) || el.isContentEditable) return '';
  box = el.getBoundingClientRect();
  // On the reader's own page a link is a part of its own, as a button is.
  if (WHOLE.test(tag) || (own && tag === 'a')) break;
  if (PICTURE.test(tag)) { if (box.width >= 48 && box.height >= 48) break; }
  else if (!/^(inline|contents|none)$/.test(getComputedStyle(el).display)) break;
  el = el.parentElement;
}
if (!el || el === root || el === body || !box) return '';
const tag = el.localName, picture = PICTURE.test(tag);
let left = box.left, top = box.top, right = box.right, bottom = box.bottom;
if (tag === 'figure') {
  // A figure is as wide as its column: keep to what it shows.
  let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity, seen = 0;
  const add = q => { if (q.width > 0 && q.height > 0) { l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); } };
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let node = walk.nextNode(); node && seen < 400; node = walk.nextNode(), seen++) {
    if (node.nodeType === 1) { if (/^(img|svg|canvas|video)$/.test(node.localName)) add(node.getBoundingClientRect()); }
    else if (node.data.trim()) { range.selectNodeContents(node); for (const q of range.getClientRects()) add(q); }
  }
  if (seen < 400 && r > l && b > t) { left = Math.max(left, l - 4); top = Math.max(top, t - 4); right = Math.min(right, r + 4); bottom = Math.min(bottom, b + 4); }
}
const width = root.clientWidth, height = root.clientHeight;
if (right - left < 4 || bottom - top < 4) return '';
if (left <= 0 && top <= 0 && right >= width && bottom >= height) return '';
let text = '';
if (picture) {
  // What a picture is called where the reader wrote it: caption or label.
  if (own) text = (tag === 'figure' ? (el.querySelector('figcaption') || {}).innerText : el.getAttribute('alt') || el.getAttribute('aria-label')) || '';
} else {
  if ((el.textContent || '').length > 32000) { if (!own) return ''; }
  else text = (el.innerText || '').trim();
  if (!own && (!text || text.length > 8000)) return '';
}
const clean = v => String(v).replace(/[^\w-]/g, '').slice(0, 40);
const name = own ? tag + (el.id ? '#' + clean(el.id) : '') + [...el.classList].slice(0, 3).map(c => '.' + clean(c)).join('') : '';
if (own) text = text.split(/\s+/).filter(Boolean).join(' ').slice(0, 120);
return JSON.stringify({picture, name, text: take ? text : '', x: left, y: top, w: right - left, h: bottom - top});
"#;

impl Pointing {
    fn new(out: PageEvents) -> Self {
        Self {
            out,
            on: Cell::new(false),
            pointer: Cell::new(None),
            asking: Cell::new(false),
            taking: Cell::new(false),
            pressed: Cell::new(false),
            touched: Cell::new(false),
            outline: Cell::new(None),
            cursor: RefCell::new(None),
            watch: RefCell::new(None),
            held: RefCell::new(None),
        }
    }

    fn start(self: &Rc<Self>, view: &WebView) {
        self.held.replace(None);
        self.pointer.set(None);
        self.outline.set(None);
        if self.on.replace(true) {
            return;
        }
        let Some(window) = view.window() else {
            return;
        };
        let Some(mark) = gdk::Cursor::from_name(&window.display(), "crosshair") else {
            return;
        };
        // The page's own cursor comes back when pointing ends. A page keeps
        // choosing cursors while it scrolls or loads a picture: the newest
        // one is remembered and the mark stays.
        self.cursor.replace(window.cursor());
        let state = Rc::downgrade(self);
        let shown = mark.clone();
        let watch = window.connect_cursor_notify(move |window| {
            let Some(state) = state.upgrade() else {
                return;
            };
            let now = window.cursor();
            if state.on.get() && now.as_ref() != Some(&shown) {
                state.cursor.replace(now);
                window.set_cursor(Some(&shown));
            }
        });
        window.set_cursor(Some(&mark));
        self.watch.replace(Some((window, watch)));
    }

    /// Ends pointing without a pick. Whether there was any to end.
    fn leave(&self, view: &WebView) -> bool {
        if !self.on.replace(false) {
            return false;
        }
        self.pointer.set(None);
        if let Some((window, watch)) = self.watch.take() {
            window.disconnect(watch);
            window.set_cursor(self.cursor.take().as_ref());
        }
        if self.outline.take().is_some() {
            view.queue_draw();
        }
        true
    }

    /// As leave, and says so: the reader, a new page or a hidden view ended it.
    fn end(&self, view: &WebView) {
        if self.leave(view) {
            self.out.send(json!({"kind":"unpointed"}));
        }
    }
}

async fn block_at(view: &WebView, x: f64, y: f64, take: bool, own: bool) -> Option<Block> {
    let zoom = view.zoom_level();
    if !(zoom.is_finite() && zoom > 0.0) {
        return None;
    }
    let args = glib::VariantDict::new(None);
    args.insert_value("x", &(x / zoom).to_variant());
    args.insert_value("y", &(y / zoom).to_variant());
    args.insert_value("take", &f64::from(u8::from(take)).to_variant());
    args.insert_value("own", &f64::from(u8::from(own)).to_variant());
    let answer = view
        .call_async_javascript_function_future(BLOCK_AT, Some(&args.end()), Some("ke-pick"), None)
        .await
        .ok()?
        .to_string();
    let block: Block = serde_json::from_str(&answer).ok()?;
    [block.x, block.y, block.w, block.h]
        .iter()
        .all(|v| v.is_finite())
        .then_some(block)
}

/// The block's place in the widget, for the outline and for the picture.
fn placed(view: &WebView, block: &Block) -> (f64, f64, f64, f64) {
    let zoom = view.zoom_level();
    (
        block.x * zoom,
        block.y * zoom,
        block.w * zoom,
        block.h * zoom,
    )
}

fn ask(view: &WebView, state: &Rc<Pointing>, revision: &Rc<Cell<u64>>, own: bool) {
    let Some((x, y)) = state.pointer.get() else {
        return;
    };
    if !state.on.get() || state.asking.replace(true) {
        return;
    }
    let (view, state, revision) = (view.clone(), state.clone(), revision.clone());
    let epoch = revision.get();
    glib::MainContext::default().spawn_local(async move {
        let block = block_at(&view, x, y, false, own).await;
        state.asking.set(false);
        if !state.on.get() || revision.get() != epoch {
            return;
        }
        let Some(now) = state.pointer.get() else {
            return;
        };
        let next = block.map(|b| placed(&view, &b));
        if state.outline.replace(next) != next {
            view.queue_draw();
        }
        if now != (x, y) {
            ask(&view, &state, &revision, own);
        }
    });
}

fn take(view: &WebView, state: &Rc<Pointing>, revision: &Rc<Cell<u64>>, own: bool, x: f64, y: f64) {
    if state.taking.replace(true) {
        return;
    }
    let (view, state, revision) = (view.clone(), state.clone(), revision.clone());
    let epoch = revision.get();
    glib::MainContext::default().spawn_local(async move {
        let block = block_at(&view, x, y, true, own).await;
        let current = || state.on.get() && revision.get() == epoch && view.is_mapped();
        let mut picture = None;
        if let Some(block) = block.as_ref().filter(|b| (b.picture || own) && current()) {
            picture = crop(&view, placed(&view, block)).await;
        }
        state.taking.set(false);
        if !current() {
            return;
        }
        // Nothing there, or nothing of it could be taken: keep pointing.
        let Some(block) = block else {
            return;
        };
        let quote = match (own, block.text.is_empty()) {
            (true, true) => block.name,
            (true, false) => format!("{} · {}", block.name, block.text),
            (false, _) => block.text,
        };
        if quote.is_empty() && picture.is_none() {
            return;
        }
        let held = picture.is_some();
        state.held.replace(picture.map(|frame| (epoch, frame)));
        state.leave(&view);
        state
            .out
            .send(json!({"kind":"picked","quote":quote,"picture":held}));
    });
}

/// The block as the view shows it now, cut from the view's own capture.
async fn crop(view: &WebView, (x, y, w, h): (f64, f64, f64, f64)) -> Option<Pixbuf> {
    let (width, height) = (view.allocated_width(), view.allocated_height());
    if !(1..=4096).contains(&width) || !(1..=4096).contains(&height) || width * height > 8_500_000 {
        return None;
    }
    let edge = |v: f64, most: i32| (v.clamp(0.0, f64::from(most))) as i32;
    let (x0, y0) = (edge(x.floor(), width), edge(y.floor(), height));
    let (x1, y1) = (edge((x + w).ceil(), width), edge((y + h).ceil(), height));
    if x1 - x0 < 4 || y1 - y0 < 4 {
        return None;
    }
    let surface = view
        .snapshot_future(wk::SnapshotRegion::Visible, wk::SnapshotOptions::NONE)
        .await
        .ok()?;
    gdk::pixbuf_get_from_surface(&surface, x0, y0, x1 - x0, y1 - y0)
}

fn pointing(view: &WebView, own: bool, state: Rc<Pointing>, revision: Rc<Cell<u64>>) {
    let (s, r) = (state.clone(), revision.clone());
    view.connect_motion_notify_event(move |page, event| {
        if !s.on.get() {
            return glib::Propagation::Proceed;
        }
        s.pointer.set(Some(event.position()));
        ask(page, &s, &r, own);
        glib::Propagation::Stop
    });
    let (s, r) = (state.clone(), revision.clone());
    view.connect_enter_notify_event(move |page, event| {
        if !s.on.get() {
            return glib::Propagation::Proceed;
        }
        // Arriving is a move too, and as little the page's.
        s.pointer.set(Some(event.position()));
        ask(page, &s, &r, own);
        glib::Propagation::Stop
    });
    let s = state.clone();
    view.connect_leave_notify_event(move |page, _| {
        if s.on.get() {
            s.pointer.set(None);
            if s.outline.take().is_some() {
                page.queue_draw();
            }
        }
        glib::Propagation::Proceed
    });
    let (s, r) = (state.clone(), revision.clone());
    view.connect_button_press_event(move |page, event| {
        if !s.on.get() {
            return glib::Propagation::Proceed;
        }
        s.pressed.set(true);
        if event.button() == 1 && event.event_type() == gdk::EventType::ButtonPress {
            let (x, y) = event.position();
            take(page, &s, &r, own, x, y);
        }
        glib::Propagation::Stop
    });
    let s = state.clone();
    view.connect_button_release_event(move |_, _| {
        // The release of a press the page never saw is not the page's either.
        if s.pressed.replace(false) || s.on.get() {
            glib::Propagation::Stop
        } else {
            glib::Propagation::Proceed
        }
    });
    let (s, r) = (state.clone(), revision.clone());
    view.connect_touch_event(move |page, event| {
        // A tap is a click made by hand: the same one pick, and as little
        // the page's, to the end of the touch that made it.
        let kind = event.event_type();
        let ours = s.touched.get();
        if kind == gdk::EventType::TouchEnd || kind == gdk::EventType::TouchCancel {
            s.touched.set(false);
        }
        if !s.on.get() {
            return if ours {
                glib::Propagation::Stop
            } else {
                glib::Propagation::Proceed
            };
        }
        if kind == gdk::EventType::TouchBegin {
            s.touched.set(true);
            if let Some((x, y)) = event.coords() {
                take(page, &s, &r, own, x, y);
            }
        }
        glib::Propagation::Stop
    });
    let (s, r) = (state.clone(), revision.clone());
    view.connect_scroll_event(move |page, _| {
        if s.on.get() {
            // The page moves under a still pointer: look again once it has.
            if s.outline.take().is_some() {
                page.queue_draw();
            }
            let (page, s, r) = (page.clone(), s.clone(), r.clone());
            glib::timeout_add_local_once(std::time::Duration::from_millis(120), move || {
                ask(&page, &s, &r, own)
            });
        }
        glib::Propagation::Proceed
    });
    view.connect_local("draw", true, move |values| {
        let context = values
            .get(1)
            .and_then(|v| v.get::<gtk::cairo::Context>().ok());
        if let (Some((x, y, w, h)), Some(c)) = (state.outline.get(), context) {
            // Readable on any page: the reader's marker blue inside a pale edge.
            let (x, y) = (x.floor() - 2.0, y.floor() - 2.0);
            let (w, h) = (w.ceil() + 4.0, h.ceil() + 4.0);
            for (grow, width, (r, g, b, a)) in [
                (1.5, 1.0, (1.0, 1.0, 1.0, 0.7)),
                (0.0, 2.0, (0.42, 0.47, 0.62, 0.95)),
            ] {
                c.set_source_rgba(r, g, b, a);
                c.set_line_width(width);
                c.rectangle(x - grow, y - grow, w + 2.0 * grow, h + 2.0 * grow);
                let _ = c.stroke();
            }
        }
        // Drawn after the page; the page's own drawing has already decided.
        Some(false.to_value())
    });
}

thread_local! {
    static PAGES: RefCell<HashMap<String,Page>> = RefCell::new(HashMap::new());
}

pub fn install(window: &gtk::ApplicationWindow) {
    // Wry's borderless resize handlers require the main WebView's grandparent
    // to be the window. Replace the single-child layout, never wrap it.
    if let Some(layout) = window.child().and_then(|w| w.downcast::<gtk::Box>().ok()) {
        let children = layout.children();
        let [content] = children.as_slice() else {
            return;
        };
        if !content.is::<WebView>() {
            return;
        }
        let layer = Overlay::new();
        layout.remove(content);
        window.remove(&layout);
        layer.add(content);
        window.add(&layer);
        layer.show();
        window.connect_destroy(|_| PAGES.with(|pages| pages.borrow_mut().clear()));
    }
}

fn install_policy(
    view: &WebView,
    scope: Scope,
    port: u16,
    password: String,
    out: PageEvents,
    said: Rc<Cell<bool>>,
) {
    view.drag_dest_unset();
    // A refusal the reader caused is said once, never silently dropped. One
    // note a second at most: a page cannot fill the channel with them.
    let told = Cell::new(None::<std::time::Instant>);
    let refused = move |what: &str, uri: Option<&str>| {
        // The load this ends, if any, needs no second, generic failure.
        said.set(true);
        let now = std::time::Instant::now();
        if told
            .get()
            .is_some_and(|last| now.duration_since(last).as_millis() < 1000)
        {
            return;
        }
        told.set(Some(now));
        // Only a plain web address is offered to the reader's own browser.
        let url = uri.filter(|raw| Scope::Public.allows(raw));
        out.send(json!({"kind":"blocked","what":what,"url":url}));
    };
    view.connect_decide_policy(move |page, decision, kind| {
        use wk::PolicyDecisionType::*;
        let action = decision
            .downcast_ref::<wk::NavigationPolicyDecision>()
            .and_then(|d| d.navigation_action());
        let response = decision.downcast_ref::<wk::ResponsePolicyDecision>();
        let request = match kind {
            NavigationAction | NewWindowAction => action.as_ref().and_then(|a| a.request()),
            Response => response
                .filter(|d| d.is_mime_type_supported())
                .and_then(|d| d.request()),
            _ => None,
        };
        let uri = request.as_ref().and_then(|r| r.uri());
        let allowed = request.as_ref().is_some_and(|r| {
            uri.as_deref()
                .is_some_and(|uri| scope.permits_request(uri, r.http_method().as_deref()))
        });
        // The reader's own click or form, as opposed to a page's script.
        let chosen = action.as_ref().map(|a| a.navigation_type());
        let form = chosen == Some(wk::NavigationType::FormSubmitted);
        let link = chosen == Some(wk::NavigationType::LinkClicked);
        if kind == NewWindowAction {
            // A page never gets a second view. A link or search meant for a
            // new tab opens here, as a fresh navigation under the same rules.
            decision.ignore();
            match uri {
                Some(uri) if allowed && (link || form) => page.load_uri(&uri),
                _ if form => refused("form", None),
                uri if link => refused("link", uri.as_deref()),
                _ => {}
            }
            return true;
        }
        if !allowed {
            decision.ignore();
            if form {
                refused("form", None);
            } else if link {
                refused("link", uri.as_deref());
            } else if let Some(reply) = response.filter(|d| d.is_main_frame_main_resource()) {
                // A download, or a redirect to an address this tab refuses.
                let what = if reply.is_mime_type_supported() {
                    "link"
                } else {
                    "file"
                };
                refused(what, reply.request().and_then(|r| r.uri()).as_deref());
            }
        }
        !allowed
    });
    view.connect_authenticate(move |_, req| {
        if port != 0
            && req.is_for_proxy()
            && !req.is_retry()
            && req.port() == u32::from(port)
            && req.host().as_deref() == Some("127.0.0.1")
            && req.realm().as_deref() == Some("Kejtu reader")
            && req.scheme() == wk::AuthenticationScheme::HttpBasic
        {
            use glib::translate::{ToGlibPtr, ToGlibPtrMut};
            let mut auth =
                wk::Credential::new("kejtu", &password, wk::CredentialPersistence::ForSession);
            // SAFETY: gtk-rs omits this one method. Both owned objects live
            // throughout this synchronous, transfer-none call on GTK's thread.
            unsafe {
                wk::ffi::webkit_authentication_request_authenticate(
                    req.to_glib_none().0,
                    auth.to_glib_none_mut().0,
                );
            }
        } else {
            req.cancel();
        }
        true
    });
    view.connect_create(|_, _| None);
    view.connect_permission_request(|_, req| {
        req.deny();
        true
    });
    view.connect_run_file_chooser(|_, req| {
        req.cancel();
        true
    });
    view.connect_context_menu(|_, menu, _, hit| {
        // Only what leaves the page as it is: copy the selection, copy a link.
        menu.remove_all();
        if hit.context_is_selection() {
            menu.append(&wk::ContextMenuItem::from_stock_action(
                wk::ContextMenuAction::Copy,
            ));
        }
        if hit.context_is_link() {
            menu.append(&wk::ContextMenuItem::from_stock_action(
                wk::ContextMenuAction::CopyLinkToClipboard,
            ));
        }
        menu.n_items() == 0
    });
    view.connect_script_dialog(|_, _| true);
    view.connect_print(|_, _| true);
    view.connect_enter_fullscreen(|_| true);
    view.connect_show_notification(|_, _| true);
}

// Dropping the last Tauri Channel sends an end marker back to Wry. During
// window destruction Wry already holds its windows map mutably: doing that
// inside GTK signal cleanup would re-enter Wry and abort the desktop. GTK
// owns only nonblocking senders; an async task owns and drops the IPC end.
#[derive(Clone)]
struct PageEvents(tokio::sync::mpsc::Sender<Value>);

impl PageEvents {
    fn relay(channel: Channel<Value>) -> Self {
        let (tx, mut rx) = tokio::sync::mpsc::channel(64);
        tauri::async_runtime::spawn(async move {
            while let Some(event) = rx.recv().await {
                if channel.send(event).is_err() {
                    break;
                }
            }
        });
        Self(tx)
    }

    fn send(&self, event: Value) {
        // Only GTK produces events. Reserve the last slot for fail-closed
        // delivery instead of silently showing an obsolete address.
        let event = if self.0.capacity() <= 1 {
            json!({"kind":"failed"})
        } else {
            event
        };
        let _ = self.0.try_send(event);
    }
}

fn events(
    view: &WebView,
    scope: Scope,
    out: PageEvents,
    revision: Rc<Cell<u64>>,
    host: gtk::Widget,
    said: Rc<Cell<bool>>,
    pointing: Rc<Pointing>,
) {
    let channel = out.clone();
    let notify = Rc::new(move |page: &WebView| {
        let Some(url) = page.uri().filter(|url| scope.allows(url)) else {
            return;
        };
        channel.send(
            json!({"kind":"location", "url": if scope==Scope::Offline {""} else {url.as_str()},
            "back":page.can_go_back(),"forward":page.can_go_forward(),"loading":page.is_loading()}),
        );
    });
    let changed = notify.clone();
    let epoch = revision.clone();
    view.connect_uri_notify(move |page| {
        epoch.set(epoch.get() + 1);
        if !page.is_loading() {
            changed(page);
        }
    });
    let status = out.clone();
    let shown = Rc::new(Cell::new(false));
    let (starting, page_shown) = (said.clone(), shown.clone());
    let leaving = pointing.clone();
    view.connect_load_changed(move |page, stage| {
        if stage == wk::LoadEvent::Started {
            leaving.end(page);
            leaving.held.replace(None);
            revision.set(revision.get() + 1);
            starting.set(false);
            status.send(json!({"kind":"loading"}));
        }
        if stage == wk::LoadEvent::Committed {
            page_shown.set(true);
        }
        if matches!(stage, wk::LoadEvent::Committed | wk::LoadEvent::Finished) {
            notify(page);
        }
    });
    let errors = out.clone();
    view.connect_load_failed(move |_, _, _, err| {
        // A download or address this view declined, and said so, ends that
        // one load: the page already shown stays, and the finished event
        // that follows reports it again. With no page to return to, or no
        // word said, the visit has failed.
        let explained = said.replace(false)
            && shown.get()
            && err.matches(wk::PolicyError::FrameLoadInterruptedByPolicyChange);
        if !err.matches(wk::NetworkError::Cancelled) && !explained {
            errors.send(json!({"kind":"failed"}));
        }
        true
    });
    let errors = out.clone();
    view.connect_web_process_terminated(move |_, _| {
        errors.send(json!({"kind":"failed"}));
    });
    let host = host.downgrade();
    view.connect_key_press_event(move |page, event| {
        use gdk::keys::constants as key;
        let ctrl = event.state().contains(gdk::ModifierType::CONTROL_MASK);
        let alt = event.state().contains(gdk::ModifierType::MOD1_MASK);
        match event.keyval() {
            // Escape first ends pointing and nothing else.
            key::Escape if pointing.on.get() => pointing.end(page),
            key::Escape | key::l | key::f if event.keyval() == key::Escape || ctrl => {
                if let Some(host) = host.upgrade() {
                    host.grab_focus();
                }
                out.send(json!({"kind":if event.keyval()==key::f {"find"} else {"escape"}}));
            }
            key::Left if alt && page.can_go_back() => page.go_back(),
            key::Right if alt && page.can_go_forward() => page.go_forward(),
            key::r if ctrl => page.reload(),
            key::equal | key::plus | key::minus | key::_0 if ctrl => {
                let level = match event.keyval() {
                    key::minus => (page.zoom_level() / 1.1).max(0.5),
                    key::_0 => 1.0,
                    _ => (page.zoom_level() * 1.1).min(3.0),
                };
                page.set_zoom_level(level);
                // The window keeps the reader's size for the next page.
                out.send(json!({"kind":"zoom","level":level}));
            }
            _ => return glib::Propagation::Proceed,
        }
        glib::Propagation::Stop
    });
}

fn remove(layer: &Overlay, page: Page) {
    page.view.hide();
    layer.remove(&page.view);
    page.view.stop_loading();
}

fn mount(
    layer: &Overlay,
    app: tauri::AppHandle,
    id: String,
    grant: Grant,
    output: PageEvents,
) -> Result<(), String> {
    let ctx = wk::WebContext::new_ephemeral();
    ctx.set_sandbox_enabled(true);
    if !ctx.is_sandbox_enabled() || !ctx.is_ephemeral() {
        return Err(UNAVAILABLE.into());
    }
    ctx.connect_download_started(|_, download| download.cancel());
    let (scope, url, port, password) = match grant {
        Grant::Network {
            origin,
            url,
            port,
            password,
        } => {
            if port < 1024
                || password.len() != 43
                || !password
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
            {
                return Err(UNAVAILABLE.into());
            }
            (
                origin.map(Scope::Local).unwrap_or(Scope::Public),
                url,
                port,
                password,
            )
        }
        Grant::Offline {
            entry,
            path,
            course_id,
            conversation_id,
        } => {
            let mut args = json!({"path":path,"session":id});
            match (course_id, conversation_id) {
                (Some(course), None) => args["course_id"] = json!(course),
                (None, Some(chat)) => args["conversation_id"] = json!(chat),
                _ => return Err(UNAVAILABLE.into()),
            }
            assets::register(&ctx, app, args)?;
            (
                Scope::Offline,
                assets::address(&entry).ok_or(UNAVAILABLE)?.to_string(),
                0,
                String::new(),
            )
        }
    };
    if !scope.allows(&url) {
        return Err("This address isn't available in this tab.".into());
    }
    // Never use ambient proxy settings. Offline views have only a private
    // scheme and CSP; send speculative HTTP(S) to an unusable endpoint too.
    let mut proxy = wk::NetworkProxySettings::new(Some(&format!("http://127.0.0.1:{port}")), &[]);
    ctx.website_data_manager()
        .ok_or(UNAVAILABLE)?
        .set_network_proxy_settings(wk::NetworkProxyMode::Custom, Some(&mut proxy));
    let settings = wk::Settings::new();
    settings.set_enable_webrtc(false);
    settings.set_enable_media_stream(false);
    settings.set_enable_developer_extras(false);
    settings.set_javascript_can_access_clipboard(false);
    settings.set_javascript_can_open_windows_automatically(false);
    settings.set_allow_file_access_from_file_urls(false);
    settings.set_allow_universal_access_from_file_urls(false);
    settings.set_enable_fullscreen(false);
    settings.set_media_playback_requires_user_gesture(true);
    let view = WebView::builder()
        .web_context(&ctx)
        .settings(&settings)
        .default_content_security_policy(scope.csp())
        .build();
    let said = Rc::new(Cell::new(false));
    install_policy(
        &view,
        scope.clone(),
        port,
        password,
        output.clone(),
        said.clone(),
    );
    let revision = Rc::new(Cell::new(0));
    let host = layer
        .child()
        .filter(|c| c.is::<WebView>())
        .ok_or(UNAVAILABLE)?;
    let marking = Rc::new(Pointing::new(output.clone()));
    pointing(
        &view,
        scope != Scope::Public,
        marking.clone(),
        revision.clone(),
    );
    events(
        &view,
        scope.clone(),
        output,
        revision.clone(),
        host,
        said,
        marking.clone(),
    );
    view.set_no_show_all(true);
    PAGES.with(|pages| {
        let mut pages = pages.borrow_mut();
        if let Some(old) = pages
            .iter()
            .find(|(_, p)| (p.scope == Scope::Offline) == (scope == Scope::Offline))
            .map(|(k, _)| k.clone())
        {
            if let Some(previous) = pages.remove(&old) {
                remove(layer, previous);
            }
        }
        layer.add_overlay(&view);
        pages.insert(
            id,
            Page {
                view: view.clone(),
                scope,
                revision,
                pointing: marking,
            },
        );
    });
    view.load_uri(&url);
    Ok(())
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub enum Action {
    Place {
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        screen_width: i32,
        screen_height: i32,
        #[serde(default)]
        resizing: bool,
    },
    Hide,
    Close,
    Focus,
    Reload,
    Navigate {
        url: String,
    },
    Back,
    Forward,
    Find {
        text: String,
    },
    Zoom {
        level: f64,
    },
    Next,
    Previous,
    Done,
    Capture {
        limit: usize,
    },
    Quote,
    Point,
    Leave,
    Take {
        limit: usize,
    },
}

fn place(
    layer: &Overlay,
    view: &WebView,
    x: i32,
    y: i32,
    w: i32,
    h: i32,
    sw: i32,
    sh: i32,
) -> Result<(), String> {
    if sw <= 0
        || sh <= 0
        || x < 0
        || y < 0
        || w <= 0
        || h <= 0
        || i64::from(x) + i64::from(w) > i64::from(sw)
        || i64::from(y) + i64::from(h) > i64::from(sh)
    {
        view.hide();
        return Err("The page moved. Try again.".into());
    }
    let scale = |v: i32, extent: i32, total: i32| {
        ((v as f64) * (extent as f64) / (total as f64)).round() as i32
    };
    let width = layer.allocated_width();
    let height = layer.allocated_height();
    view.set_margin_start(scale(x, width, sw));
    view.set_margin_top(scale(y, height, sh));
    view.set_margin_end(scale(sw - x - w, width, sw));
    view.set_margin_bottom(scale(sh - y - h, height, sh));
    view.show();
    Ok(())
}

fn image(surface: &gtk::cairo::Surface, w: i32, h: i32, limit: usize) -> Result<String, String> {
    let frame =
        gdk::pixbuf_get_from_surface(surface, 0, 0, w, h).ok_or("Could not capture this view.")?;
    encode(&frame, limit)
}

fn encode(frame: &Pixbuf, limit: usize) -> Result<String, String> {
    let cap = limit.min(1_400_000);
    for quality in ["", "88", "70", "48", "30"] {
        let format = if quality.is_empty() { "png" } else { "jpeg" };
        let options = if quality.is_empty() {
            vec![]
        } else {
            vec![("quality", quality)]
        };
        if let Ok(bytes) = frame.save_to_bufferv(format, &options) {
            if bytes.len() <= cap {
                return Ok(format!(
                    "data:image/{format};base64,{}",
                    STANDARD.encode(bytes)
                ));
            }
        }
    }
    Err("Not enough room for this screenshot. Try a smaller page or draft.".into())
}

async fn capture(view: WebView, revision: Rc<Cell<u64>>, action: Action) -> Result<String, String> {
    let size = || (view.allocated_width(), view.allocated_height());
    let (w, h) = size();
    let epoch = revision.get();
    let ready =
        || view.is_mapped() && !view.is_loading() && revision.get() == epoch && size() == (w, h);
    if !ready() {
        return Err(CLOSED.into());
    }
    let output = match action {
        Action::Quote => {
            // Fixed read in a separate script world. No arbitrary evaluation
            // command and no form values, URL, DOM serialization or history.
            let script="(() => { if (document.activeElement?.matches('input,textarea')) return ''; const s=getSelection()?.toString() || ''; return s.length > 8000 ? '' : s; })()";
            let text = view
                .evaluate_javascript_future(script, Some("ke-selection"), None)
                .await
                .map_err(|_| "Select text on the page first.")?
                .to_string();
            if text.chars().count() > 8000 {
                return Err("Select up to 8,000 characters of page text first.".into());
            }
            // Nothing selected is an answer: the reader may point instead.
            if text.trim().is_empty() {
                String::new()
            } else {
                text
            }
        }
        Action::Capture { limit } => {
            if !(1..=4096).contains(&w) || !(1..=4096).contains(&h) || w * h > 8_500_000 {
                return Err("Make the page smaller before sharing.".into());
            }
            let surface = view
                .snapshot_future(wk::SnapshotRegion::Visible, wk::SnapshotOptions::NONE)
                .await
                .map_err(|_| "This page could not be captured.")?;
            image(&surface, w, h, limit)?
        }
        _ => return Err(CLOSED.into()),
    };
    if !ready() {
        return Err("The page changed. Please select it again.".into());
    }
    Ok(output)
}

type Reply = Result<String, String>;
fn control(layer: &Overlay, id: String, action: Action, tx: tokio::sync::oneshot::Sender<Reply>) {
    let mut tx = Some(tx);
    let result = PAGES.with(|pages| -> Reply {
        let mut pages = pages.borrow_mut();
        if matches!(action, Action::Close) {
            if let Some(page) = pages.remove(&id) {
                remove(layer, page);
            }
            return Ok(String::new());
        }
        let page = pages.get(&id).ok_or(CLOSED)?;
        let v = &page.view;
        match action {
            Action::Place {
                x,
                y,
                width,
                height,
                screen_width,
                screen_height,
                resizing,
            } => {
                place(layer, v, x, y, width, height, screen_width, screen_height)?;
                layer.set_overlay_pass_through(v, resizing);
            }
            Action::Hide => {
                page.pointing.end(v);
                v.hide()
            }
            Action::Focus => v.grab_focus(),
            Action::Reload => v.reload(),
            Action::Navigate { url } if page.scope.allows(&url) => v.load_uri(&url),
            Action::Back if v.can_go_back() => v.go_back(),
            Action::Forward if v.can_go_forward() => v.go_forward(),
            Action::Find { text } if text.len() <= 1024 && !text.contains('\0') => {
                let f = v.find_controller().ok_or(CLOSED)?;
                if text.is_empty() {
                    f.search_finish();
                } else {
                    f.search(
                        &text,
                        (wk::FindOptions::CASE_INSENSITIVE | wk::FindOptions::WRAP_AROUND).bits(),
                        1000,
                    );
                }
            }
            Action::Zoom { level } if level.is_finite() => v.set_zoom_level(level.clamp(0.5, 3.0)),
            Action::Next => v.find_controller().ok_or(CLOSED)?.search_next(),
            Action::Previous => v.find_controller().ok_or(CLOSED)?.search_previous(),
            Action::Done => v.find_controller().ok_or(CLOSED)?.search_finish(),
            Action::Point if v.is_mapped() && !v.is_loading() => page.pointing.start(v),
            Action::Leave => {
                page.pointing.leave(v);
            }
            Action::Take { limit } => {
                let held = page.pointing.held.take();
                let (_, frame) = held
                    .filter(|(epoch, _)| *epoch == page.revision.get())
                    .ok_or("The page changed. Please select it again.")?;
                return encode(&frame, limit);
            }
            Action::Capture { .. } | Action::Quote => {
                page.pointing.end(v);
                let task = capture(v.clone(), page.revision.clone(), action);
                let reply = tx.take().unwrap();
                glib::MainContext::default().spawn_local(async move {
                    let _ = reply.send(task.await);
                });
            }
            _ => return Err("This navigation is unavailable.".into()),
        }
        Ok(String::new())
    });
    if let Some(tx) = tx {
        let _ = tx.send(result);
    }
}

fn valid(window: &WebviewWindow, id: &str) -> bool {
    window.label() == "main" && id.len() == 32 && id.bytes().all(|b| b.is_ascii_hexdigit())
}
fn overlay(window: &WebviewWindow) -> Option<Overlay> {
    window.gtk_window().ok()?.child()?.downcast().ok()
}

#[tauri::command]
pub async fn page_mount(
    window: WebviewWindow,
    app: tauri::AppHandle,
    id: String,
    grant: Grant,
    events: Channel<Value>,
) -> Result<(), String> {
    if !valid(&window, &id) {
        return Err(UNAVAILABLE.into());
    }
    let events = PageEvents::relay(events);
    let (tx, rx) = tokio::sync::oneshot::channel();
    let parent = window.clone();
    window
        .run_on_main_thread(move || {
            let result = overlay(&parent)
                .ok_or_else(|| UNAVAILABLE.to_string())
                .and_then(|layer| mount(&layer, app, id, grant, events));
            let _ = tx.send(result);
        })
        .map_err(|_| UNAVAILABLE)?;
    rx.await.map_err(|_| UNAVAILABLE)?
}

#[tauri::command]
pub async fn page_view(window: WebviewWindow, id: String, command: Action) -> Reply {
    if !valid(&window, &id) {
        return Err(CLOSED.into());
    }
    let (tx, rx) = tokio::sync::oneshot::channel();
    let parent = window.clone();
    window
        .run_on_main_thread(move || {
            if let Some(layer) = overlay(&parent) {
                control(&layer, id, command, tx);
            }
        })
        .map_err(|_| CLOSED)?;
    tokio::time::timeout(std::time::Duration::from_secs(8), rx)
        .await
        .map_err(|_| "Page not responding.")?
        .map_err(|_| CLOSED)?
}


