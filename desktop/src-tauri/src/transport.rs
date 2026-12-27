use reqwest::{redirect::Policy, Client};
use serde_json::Value;
use std::time::{Duration, Instant};

use crate::wire::{ValidatedResponse, RESPONSE_BYTES};

pub async fn exchange(port: u16, token: &str, request: &Value) -> Result<Value, String> {
    let request_id = request
        .get("request_id")
        .and_then(Value::as_str)
        .ok_or_else(|| "invalid native request identity".to_string())?;
    // The operation has passed wire validation. Keep logs free of arguments,
    // tokens, response bodies, endpoint details and raw reqwest errors.
    let operation = request["operation"].as_str().ok_or("operation missing")?;
    let started = Instant::now();
    let failure = |stage: &str, error: reqwest::Error| {
        let cause = if error.is_timeout() {
            "timeout"
        } else if error.is_connect() {
            "connect"
        } else {
            "transport"
        };
        eprintln!(
            "Native request failed operation={operation} stage={stage} cause={cause} elapsed_ms={}",
            started.elapsed().as_millis()
        );
        if stage == "body" {
            "native response unavailable".to_string()
        } else {
            "native transport unavailable".to_string()
        }
    };
    let client = Client::builder()
        .redirect(Policy::none())
        .no_proxy()
        .timeout(Duration::from_secs(match request["operation"].as_str() {
            Some("models.key" | "pictures.key") => 45, // Desktop keyring may request an unlock.
            Some("skills.import") => 40,               // Import IO is bounded to 35 seconds.
            // A package may download a pinned program within its 240-second allowance.
            Some("shelf.install") | Some("shelf.update") => 300,
            Some("shelf.repair") if request["arguments"]["reinstall"] == true => 300,
            Some("shelf.describe") => 15, // Reading a package folder is bounded to 10 seconds.
            // Each package's data folder is measured for at most three seconds.
            Some("shelf.data") | Some("shelf.data_choice") | Some("shelf.restored_seen") => 60,
            // Inspection may hash an installed program tree of up to 1 GiB.
            Some("shelf.repair") | Some("shelf.remove") => 60,
            Some("mcp.inspect") => 35, // SDK discovery has a 30-second bound.
            // Saving or deleting connection keys may request a keyring unlock.
            Some("mcp.import") | Some("mcp.update") => 30,
            Some("models.chatgpt") => 45, // Bounded discovery and session revocation.
            Some("models.check")
                if request
                    .pointer("/arguments/profile/provider")
                    .and_then(serde_json::Value::as_str)
                    == Some("chatgpt") =>
            {
                75
            }
            Some("models.check") => 8, // Metadata adapter has a five-second bound.
            // Whole-note removal checks the active archive for up to 16 seconds.
            Some("note.removal.preview") | Some("note.remove") => 20,
            _ => 5,
        }))
        .build()
        .map_err(|error| failure("build", error))?;
    let mut response = client
        .post(format!("http://127.0.0.1:{port}/native/v1"))
        .header("Authorization", format!("Bearer {token}"))
        .header("Content-Type", "application/json")
        .json(request)
        .send()
        .await
        .map_err(|error| failure("headers", error))?;
    if response
        .content_length()
        .is_some_and(|size| size > RESPONSE_BYTES as u64)
    {
        return Err("native response exceeded its byte bound".into());
    }
    let mut body = Vec::new();
    while let Some(chunk) = response
        .chunk()
        .await
        .map_err(|error| failure("body", error))?
    {
        if body.len() + chunk.len() > RESPONSE_BYTES {
            return Err("native response exceeded its byte bound".into());
        }
        body.extend_from_slice(&chunk);
    }
    let value: Value =
        serde_json::from_slice(&body).map_err(|_| "native response was malformed".to_string())?;
    if value.get("request_id").and_then(Value::as_str) != Some(request_id) {
        return Err("native response identity was incompatible".into());
    }
    ValidatedResponse::parse(operation, value).map(ValidatedResponse::into_value)
}
