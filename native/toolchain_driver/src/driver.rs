//! Request-correlated child lifecycle. Kept separate from generated build
//! constants so hosted library tests compile the real implementation too.

use super::{events, paths, process, request, runtime};

use std::io;
use std::time::{Duration, Instant};

use request::{RequestEnvelope, SemanticLimits, ValidatedRequest};
use serde_json::Value;

struct Configuration {
    abi: String,
    backend: String,
    semantics: SemanticLimits,
    event_line: usize,
    retained_text: usize,
    actions: Vec<String>,
}

impl Configuration {
    fn load(config_json: &str) -> Option<Self> {
        let compiled_abi = if cfg!(all(target_os = "android", target_arch = "aarch64")) { "arm64-v8a" }
            else if cfg!(all(target_os = "android", target_arch = "x86_64")) { "x86_64" }
            else { return None; };
        Self::decode(config_json, compiled_abi)
    }

    fn decode(config_json: &str, compiled_abi: &str) -> Option<Self> {
        let config: Value = serde_json::from_str(config_json).ok()?;
        let fields = config.as_object()?;
        if fields.len() != 5 || config.get("sysrootRelativePath")?.as_str()? != "sysroot" { return None; }
        let abi = config.get("abi")?.as_str()?;
        if !matches!(compiled_abi, "arm64-v8a" | "x86_64") || abi != compiled_abi { return None; }
        let limits = config.get("limits")?.as_object()?;
        let ranges: [(&str, u64, u64); 10] = [
            ("assetBytes", 0, 2_147_483_648), ("assetFiles", 0, 100_000),
            ("stdinBytes", 0, 1_048_576), ("argvCount", 0, 64), ("argvBytes", 0, 16_384),
            ("timeoutMs", 1000, 120_000), ("eventLineBytes", 1024, 65_536),
            ("retainedOutputBytes", 1024, 131_072), ("artifactBytes", 0, 33_554_432), ("artifactFiles", 0, 64),
        ];
        if limits.len() != ranges.len() || ranges.iter().any(|(key, minimum, maximum)|
            !limits.get(*key).and_then(Value::as_u64).is_some_and(|value| (*minimum..=*maximum).contains(&value)))
        { return None; }
        // Core owns capability validation. These are an internal projection of
        // its admitted action records, never an independent declaration.
        let mut actions = Vec::new();
        for row in config.get("actions")?.as_array()? {
            let action = row.get("action")?.as_str()?;
            if !matches!(action, "run" | "analyze") || actions.iter().any(|value| value == action) { return None; }
            let languages = row.get("languages")?.as_array()?;
            if languages.len() != 1 || languages[0].as_str()? != "rust" { return None; }
            actions.push(action.to_owned());
        }
        Some(Self { abi: abi.to_owned(), backend: config.get("backendFile")?.as_str()?.to_owned(),
            semantics: SemanticLimits { stdin_bytes: limits["stdinBytes"].as_u64()? as usize,
                argv_count: limits["argvCount"].as_u64()? as usize, argv_bytes: limits["argvBytes"].as_u64()? as usize,
                timeout_ms: limits["timeoutMs"].as_u64()? },
            event_line: limits["eventLineBytes"].as_u64()? as usize,
            retained_text: limits["retainedOutputBytes"].as_u64()? as usize, actions })
    }
}

struct Streams {
    decoders: [events::Decoder; 5],
    offsets: [usize; 3],
    buffer: Vec<u8>,
    transport_failed: bool,
}

impl Streams {
    fn new() -> Self {
        Self { decoders: std::array::from_fn(|_| events::Decoder::default()), offsets: [0; 3],
               buffer: vec![0; 131_072], transport_failed: false }
    }

    fn decoded(&mut self, channel: usize, bytes: &[u8], eof: bool, writer: &mut events::Writer, deadline: Instant) {
        self.decoders[channel].feed(bytes, eof, |text| {
            if writer.text(channel, text, deadline).is_err() { self.transport_failed = true; }
        });
    }

    fn native(&mut self, session: &runtime::Session, writer: &mut events::Writer, deadline: Instant) -> io::Result<()> {
        for channel in 0..3 {
            let length = session.copy(channel as u32, &mut self.buffer)?;
            let offset = self.offsets[channel];
            if length < offset { return Err(io::Error::other("native output is not append-only")); }
            self.decoders[channel].feed(&self.buffer[offset..length], false, |text| {
                if writer.text(channel, text, deadline).is_err() { self.transport_failed = true; }
            });
            self.offsets[channel] = length;
        }
        Ok(())
    }

    fn captured(&mut self, capture: &mut process::Capture, writer: &mut events::Writer, deadline: Instant) -> io::Result<()> {
        capture.drain(|channel, bytes| self.decoded(channel, bytes, false, writer, deadline))
    }

    fn finish(&mut self, writer: &mut events::Writer, deadline: Instant) {
        for channel in 0..5 { self.decoded(channel, &[], true, writer, deadline); }
    }
}

struct Terminal { code: Option<&'static str>, text: &'static str, exit: i32 }

impl Terminal {
    fn error(code: &'static str, text: &'static str, exit: i32) -> Self { Self { code: Some(code), text, exit } }
}

fn interrupted(deadline: Instant) -> Option<Terminal> {
    if process::cancelled() { Some(Terminal::error("cancelled", "Execution cancelled", 130)) }
    else if Instant::now() >= deadline { Some(Terminal::error("timeout", "Execution deadline exceeded", 124)) }
    else { None }
}

fn native_execution(request: &ValidatedRequest, configuration: &Configuration, writer: &mut events::Writer,
                    deadline: Instant, stdin: &[u8]) -> Terminal {
    let Ok(inputs) = paths::admit(request) else { return Terminal::error("bad_request", "Invalid staged input paths", 2); };
    let Ok((adapter, backend)) = paths::installed_libraries(&configuration.backend) else {
        return Terminal::error("toolchain_unavailable", "Installed native inputs are unavailable", 1);
    };
    // Native loading/create/destroy may emit process-level compiler text. Only
    // the protocol fd duplicate remains outside these continuously polled pipes.
    let Ok(mut capture) = process::Capture::start() else { return Terminal::error("internal", "Cannot capture native output", 1); };
    let mut streams = Streams::new();
    let mut native_error = false;
    let mut forced = None;
    let mut active = None;
    let result = std::thread::scope(|scope| {
        let (sender, receiver) = std::sync::mpsc::sync_channel(1);
        let (adapter, backend, inputs) = (&adapter, &backend, &inputs);
        // Loading, constructors and compiler work can all emit raw diagnostics.
        // They run on the same worker while main continuously drains both pipes.
        let worker = scope.spawn(move || -> io::Result<i32> {
            let api = runtime::Api::load(adapter, backend)?;
            if interrupted(deadline).is_some() { return Err(io::Error::other("deadline before native creation")); }
            let remaining = deadline.saturating_duration_since(Instant::now()).as_millis() as u64;
            let session = std::sync::Arc::new(api.create(request, inputs, backend, stdin, remaining)?);
            sender.send(std::sync::Arc::clone(&session)).map_err(|_| io::Error::other("session handoff failed"))?;
            Ok(session.execute())
        });
        while !worker.is_finished() {
            if active.is_none() { active = receiver.try_recv().ok(); }
            if forced.is_none() { forced = interrupted(deadline); }
            if let Some(session) = active.as_ref() {
                if streams.native(session, writer, deadline).is_err() { native_error = true; }
                if forced.is_some() || native_error || streams.transport_failed || writer.output_limit { session.cancel(); }
            }
            if streams.captured(&mut capture, writer, deadline).is_err() { native_error = true; }
            // Native queries cannot be preempted. Keep draining until return;
            // Next independently SIGKILLs/reaps an over-budget process tree.
            std::thread::sleep(Duration::from_millis(5));
        }
        if active.is_none() { active = receiver.try_recv().ok(); }
        worker.join()
    });
    let final_result = if let Some(session) = active.as_ref() {
        if streams.native(session, writer, deadline).is_err() { native_error = true; }
        match session.truncated() { Ok(true) => writer.truncated = true, Ok(false) => {}, Err(_) => native_error = true }
        session.result()
    } else { Err(io::Error::other("no native session")) };
    let mut terminal = if let Some(stop) = forced.or_else(|| interrupted(deadline)) { stop }
    else if streams.transport_failed { Terminal::error("protocol_error", "Output transport failed", 1) }
    else if writer.output_limit { Terminal::error("output_limit", "Output transport budget exceeded", 1) }
    else if matches!(result, Ok(Ok(2))) && request.action == "analyze" { Terminal::error("busy", "Compiler is busy", 1) }
    else if active.is_none() { Terminal::error("toolchain_unavailable", "Required native ABI or session is unavailable", 1) }
    else if native_error || !matches!(result, Ok(Ok(0))) { Terminal::error("internal", "Native session call failed", 1) }
    else {
        match final_result {
            Ok(record) if record.state == 2 => Terminal { code: None, text: "", exit: record.exit_code },
            Ok(record) if record.state == 3 => Terminal::error("cancelled", "Native execution cancelled", 130),
            Ok(record) if record.state == 4 => Terminal::error("run_failed", "Native resource limit reached", 124),
            _ => Terminal::error("run_failed", "Native execution failed", 1),
        }
    };
    // All worker/poll/cancel calls are finished before the final Arc drops.
    // Drain during destroy too: a native destructor must not fill a pipe while
    // the only reader is blocked waiting for that destructor to return.
    std::thread::scope(|scope| {
        let destroy = scope.spawn(move || drop(active));
        while !destroy.is_finished() {
            if streams.captured(&mut capture, writer, deadline).is_err() {
                terminal = Terminal::error("internal", "Native output drain failed", 1);
            }
            std::thread::sleep(Duration::from_millis(5));
        }
        if destroy.join().is_err() { terminal = Terminal::error("internal", "Native destruction failed", 1); }
    });
    if capture.close_writers().is_err() { terminal = Terminal::error("internal", "Cannot close native output", 1); }
    while !capture.drained() {
        if streams.captured(&mut capture, writer, deadline).is_err() { terminal = Terminal::error("internal", "Native output drain failed", 1); break; }
        if let Some(stop) = interrupted(deadline) {
            terminal = stop;
            if Instant::now() >= deadline { break; }
        }
    }
    streams.finish(writer, deadline);
    if let Some(stop) = interrupted(deadline) { terminal = stop; }
    else if streams.transport_failed { terminal = Terminal::error("protocol_error", "Output transport failed", 1); }
    else if writer.output_limit { terminal = Terminal::error("output_limit", "Output transport budget exceeded", 1); }
    terminal
}

fn admitted(envelope: &RequestEnvelope, configuration: &Configuration, writer: &mut events::Writer,
            started: Instant) -> io::Result<i32> {
    let initial_deadline = started + Duration::from_millis(configuration.semantics.timeout_ms);
    writer.accepted(envelope.lease(), initial_deadline)?;
    let actions: Vec<_> = configuration.actions.iter().map(String::as_str).collect();
    let request = match envelope.validate_semantics(configuration.semantics, 0, &actions) {
        Ok(request) => request,
        Err(error) => {
            writer.finish(Some(error.code()), "Request semantics are not supported", 2, initial_deadline)?;
            return Ok(2);
        }
    };
    let deadline = started + Duration::from_millis(request.timeout_ms);
    let terminal = if let Some(stop) = interrupted(deadline) { stop }
    else {
        match paths::finite_stdin(configuration.semantics.stdin_bytes, deadline) {
            Ok(stdin) => {
                match envelope.validate_semantics(configuration.semantics, stdin.len(), &actions) {
                    Ok(_) => native_execution(&request, configuration, writer, deadline, &stdin),
                    Err(_) => Terminal::error("bad_request", "Invalid finite stdin", 2),
                }
            }
            Err(_) => interrupted(deadline).unwrap_or_else(|| Terminal::error("bad_request", "Invalid finite stdin", 2)),
        }
    };
    // No unbounded post-deadline transport grace is invented. If it cannot be
    // delivered, Next reports failure only after confirmed process/stream exit.
    writer.finish(terminal.code, terminal.text, terminal.exit, deadline)?;
    Ok(terminal.exit)
}

pub fn execute(config_json: &str) -> Result<i32, ()> {
    let started = Instant::now();
    process::install_signals().map_err(|_| ())?;
    let configuration = Configuration::load(config_json).ok_or(())?;
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 3 || args[1] != "--qfli-request" { return Err(()); }
    let path = args[2].to_str().ok_or(())?;
    let bytes = paths::request(path).map_err(|_| ())?;
    let envelope = request::parse_envelope(&bytes, &configuration.abi).map_err(|_| ())?;
    let mut writer = events::Writer::new(envelope.session_id(), configuration.event_line, configuration.retained_text).map_err(|_| ())?;
    // Errors after this point are correlated or transport failures, never a
    // second raw pre-accept diagnostic that echoes attacker-controlled input.
    Ok(admitted(&envelope, &configuration, &mut writer, started).unwrap_or(1))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn config() -> Value {
        json!({"abi": "x86_64", "backendFile": "librustc_codegen_cranelift.so", "sysrootRelativePath": "sysroot",
            "actions": [], "limits": {"assetBytes": 2147483648u64, "assetFiles": 100000,
                "stdinBytes": 1048576, "argvCount": 64, "argvBytes": 16384, "timeoutMs": 120000,
                "eventLineBytes": 65536, "retainedOutputBytes": 131072, "artifactBytes": 33554432, "artifactFiles": 64}})
    }

    #[test]
    fn compiled_configuration_preserves_empty_profile_and_effective_limits() {
        let value = Configuration::decode(&config().to_string(), "x86_64").unwrap();
        assert!(value.actions.is_empty());
        assert_eq!(value.semantics.stdin_bytes, 1048576);
        assert_eq!(value.semantics.timeout_ms, 120000);
        assert_eq!(value.backend, "librustc_codegen_cranelift.so");
        assert!(Configuration::decode(&config().to_string(), "arm64-v8a").is_none());
        assert!(Configuration::load(&config().to_string()).is_none(), "host library tests cannot enable Android availability");
    }

    #[test]
    fn compiled_limits_reject_types_ranges_and_open_inventory() {
        for (key, value) in [("stdinBytes", json!(true)), ("timeoutMs", json!(999)),
                             ("eventLineBytes", json!(65537)), ("argvBytes", json!("16384"))] {
            let mut source = config();
            source["limits"][key] = value;
            assert!(Configuration::decode(&source.to_string(), "x86_64").is_none());
        }
        let mut source = config();
        source["limits"]["unexpected"] = json!(1);
        assert!(Configuration::decode(&source.to_string(), "x86_64").is_none());
    }
}
