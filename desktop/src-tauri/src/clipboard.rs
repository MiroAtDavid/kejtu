//! The chat's Copy controls write plain text through GTK, not through a WebView permission.

const UNAVAILABLE: &str = "The desktop clipboard is unavailable.";

// Registered only for the trusted main UI, not the backend or the model.
#[tauri::command]
pub async fn write_clipboard_text(
    window: tauri::WebviewWindow,
    text: String,
) -> Result<(), String> {
    // GTK accepts a signed length and NUL is not portable in clipboard text.
    if i32::try_from(text.len()).is_err() || text.as_bytes().contains(&0) {
        return Err("The text cannot be copied to the desktop clipboard.".into());
    }

    let (sender, receiver) = tokio::sync::oneshot::channel();
    window
        .run_on_main_thread(move || {
            let result = (|| {
                let display = gtk::gdk::Display::default().ok_or(UNAVAILABLE)?;
                let clipboard = gtk::Clipboard::default(&display).ok_or(UNAVAILABLE)?;
                clipboard.set_text(&text);
                Ok(())
            })();
            let _ = sender.send(result);
        })
        .map_err(|_| UNAVAILABLE.to_string())?;
    receiver
        .await
        .map_err(|_| UNAVAILABLE.to_string())?
        .map_err(str::to_string)
}
