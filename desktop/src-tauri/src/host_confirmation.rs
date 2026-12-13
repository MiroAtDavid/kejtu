//! Bind foreground shell consent to the backend's chat, folder and grant revision.
use crate::Session;
use serde_json::{json, Value};
use tokio::sync::Mutex;

static ASKING: Mutex<()> = Mutex::const_new(());

pub async fn enable(
    window: tauri::WebviewWindow,
    session: &Session,
    request: Value,
) -> Result<Value, String> {
    let _asking = ASKING
        .try_lock()
        .map_err(|_| "A host command confirmation is already open.")?;
    let chat = request["arguments"]["conversation_id"]
        .as_str()
        .ok_or("Missing chat identity.")?;
    let mut read = request.clone();
    read["arguments"] = json!({"action": "read", "conversation_id": chat});
    let status = send(session, read.clone()).await?;
    if status["kind"] != "result" {
        return Ok(status);
    }
    let Some(folder) = consent_folder(&status["data"], &request["arguments"]["expected_revision"])?
    else {
        return Ok(status);
    };
    // Release the backend lock while the human decides. The backend checks the
    // original revision again on enable; a cancellation only reads current state.
    let allowed = confirm(window, chat.to_owned(), folder.to_owned()).await?;
    send(session, if allowed { request } else { read }).await
}

fn consent_folder<'a>(data: &'a Value, revision: &Value) -> Result<Option<&'a str>, String> {
    if !revision.is_string() || data["revision"] != *revision {
        return Err("Host session changed. Read the current status.".into());
    }
    match (data["enabled"].as_bool(), data["folder"].as_str()) {
        (Some(true), _) => Ok(None),
        (Some(false), Some(folder)) if !folder.is_empty() => Ok(Some(folder)),
        _ => Err("Invalid host command session status.".into()),
    }
}

async fn send(session: &Session, request: Value) -> Result<Value, String> {
    crate::admission_open()?;
    let mut backend = session.lock().await;
    crate::admission_open()?;
    backend
        .as_mut()
        .map_err(|error| error.clone())?
        .request(request)
        .await
}

#[cfg(target_os = "linux")]
async fn confirm(
    window: tauri::WebviewWindow,
    chat: String,
    folder: String,
) -> Result<bool, String> {
    let (sender, receiver) = tokio::sync::oneshot::channel();
    let parent = window.clone();
    window
        .run_on_main_thread(move || {
            let Ok(parent) = parent.gtk_window() else {
                return;
            };
            open_dialog(&parent, &chat, &folder, sender);
        })
        .map_err(|_| "Could not open the confirmation.")?;
    receiver
        .await
        .map_err(|_| "Host command confirmation closed.".into())
}

#[cfg(target_os = "linux")]
fn open_dialog(
    parent: &gtk::ApplicationWindow,
    chat: &str,
    folder: &str,
    sender: tokio::sync::oneshot::Sender<bool>,
) -> gtk::glib::WeakRef<gtk::MessageDialog> {
    use gtk::prelude::*;
    let dialog = gtk::MessageDialog::new(
        Some(parent),
        gtk::DialogFlags::MODAL | gtk::DialogFlags::DESTROY_WITH_PARENT,
        gtk::MessageType::Question,
        gtk::ButtonsType::None,
        "Allow host commands in this Kejtu chat?",
    );
    dialog.set_secondary_text(Some(&format!(
            "Chat {chat}\nStarting folder {folder}\n\nCommands run with your desktop account's file and network access."
        )));
    dialog.add_button("Cancel", gtk::ResponseType::Cancel);
    dialog.add_button("Allow host commands", gtk::ResponseType::Accept);
    dialog.set_default_response(gtk::ResponseType::Cancel);
    if let Some(cancel) = dialog.widget_for_response(gtk::ResponseType::Cancel) {
        cancel.grab_focus();
    }
    let sender = std::cell::RefCell::new(Some(sender));
    dialog.connect_response(move |dialog, response| {
        let pending = sender.borrow_mut().take();
        if let Some(sender) = pending {
            let _ = sender.send(response == gtk::ResponseType::Accept);
            dialog.close();
        }
    });
    dialog.show_all();
    dialog.downgrade()
}

#[cfg(not(target_os = "linux"))]
async fn confirm(_: tauri::WebviewWindow, _: String, _: String) -> Result<bool, String> {
    Err("Host Development requires Linux.".into())
}


