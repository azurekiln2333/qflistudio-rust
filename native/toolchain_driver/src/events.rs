//! Bounded, single-writer JSONL transport. Retention counts decoded UTF-8,
//! including replacement scalars, rather than native input bytes.

use std::io;
use std::os::fd::{AsRawFd, OwnedFd};
use std::time::Instant;

use crate::request::{Lease, PROTOCOL};
use serde_json::{Value, json};

use super::process;

const TRANSPORT_BYTES: usize = 1_048_576;
const EVENT_COUNT: usize = 8192;
const TERMINAL_RESERVE: usize = 1024;

pub struct Writer {
    fd: OwnedFd,
    session: String,
    seq: usize,
    transport: usize,
    retained: usize,
    line_limit: usize,
    text_limit: usize,
    terminal: bool,
    pub truncated: bool,
    pub output_limit: bool,
}

impl Writer {
    pub fn new(session: &str, line_limit: usize, text_limit: usize) -> io::Result<Self> {
        let fd = process::duplicate(1)?;
        process::nonblocking(fd.as_raw_fd())?;
        if !(1024..=65536).contains(&line_limit) || !(1024..=131072).contains(&text_limit) {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid output limits"));
        }
        Ok(Self { fd, session: session.to_owned(), seq: 0, transport: 0, retained: 0,
                  line_limit, text_limit, terminal: false, truncated: false, output_limit: false })
    }

    fn frame(&self, event: &str, fields: Value) -> Vec<u8> {
        let mut value = fields.as_object().expect("internal event fields").clone();
        value.insert("protocol".into(), json!(PROTOCOL));
        value.insert("sessionId".into(), json!(self.session));
        value.insert("seq".into(), json!(self.seq + 1));
        value.insert("event".into(), json!(event));
        let mut bytes = serde_json::to_vec(&value).expect("internal JSON event");
        bytes.push(b'\n');
        bytes
    }

    fn send(&mut self, bytes: &[u8], terminal: bool, deadline: Instant) -> io::Result<()> {
        if self.terminal || bytes.len() > self.line_limit || self.seq >= EVENT_COUNT
            || self.transport + bytes.len() > TRANSPORT_BYTES
        { return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid event budget")); }
        process::write(self.fd.as_raw_fd(), bytes, deadline, terminal)?;
        self.seq += 1;
        self.transport += bytes.len();
        self.terminal = terminal;
        Ok(())
    }

    pub fn accepted(&mut self, lease: &Lease, deadline: Instant) -> io::Result<()> {
        let bytes = self.frame("accepted", json!({"lease": {
            "packageName": lease.package_name, "longVersionCode": lease.long_version_code,
            "abi": lease.abi, "manifestSha256": lease.manifest_sha256,
        }}));
        self.send(&bytes, false, deadline)
    }

    pub fn text(&mut self, channel: usize, text: &str, deadline: Instant) -> io::Result<()> {
        if text.is_empty() { return Ok(()); }
        if self.truncated || self.output_limit || process::cancelled() || Instant::now() >= deadline {
            self.truncated = true;
            return Ok(());
        }
        let mut end = text.len().min(self.text_limit - self.retained);
        while !text.is_char_boundary(end) { end -= 1; }
        if end < text.len() { self.truncated = true; }
        let mut remaining = &text[..end];
        while !remaining.is_empty() {
            let mut count = remaining.len().min(4096);
            while !remaining.is_char_boundary(count) { count -= 1; }
            let event = if channel == 0 { "stdout" } else { "stderr" };
            let mut bytes = self.frame(event, json!({"text": &remaining[..count]}));
            while bytes.len() > self.line_limit && count > 0 {
                count /= 2;
                while !remaining.is_char_boundary(count) { count -= 1; }
                bytes = self.frame(event, json!({"text": &remaining[..count]}));
            }
            if count == 0 || self.seq + 1 >= EVENT_COUNT
                || self.transport + bytes.len() + TERMINAL_RESERVE > TRANSPORT_BYTES
            {
                self.output_limit = true;
                self.truncated = true;
                return Ok(());
            }
            if let Err(error) = self.send(&bytes, false, deadline) {
                // A stop between framing and the first write drops this text.
                // The caller must keep draining without inventing a transport
                // failure that replaces the cancellation/deadline terminal.
                if matches!(error.kind(), io::ErrorKind::Interrupted | io::ErrorKind::TimedOut)
                    && (process::cancelled() || Instant::now() >= deadline)
                {
                    self.truncated = true;
                    return Ok(());
                }
                return Err(error);
            }
            self.retained += count;
            remaining = &remaining[count..];
        }
        Ok(())
    }

    pub fn finish(&mut self, code: Option<&str>, text: &str, exit: i32, deadline: Instant) -> io::Result<()> {
        if !(0..=255).contains(&exit) || code.is_some() && exit == 0 { return Err(io::Error::other("invalid terminal exit")); }
        let bytes = if let Some(code) = code {
            self.frame("error", json!({"code": code, "text": text, "exitCode": exit, "outputTruncated": self.truncated}))
        } else {
            self.frame("done", json!({"exitCode": exit, "outputTruncated": self.truncated}))
        };
        self.send(&bytes, true, deadline)
    }
}

/// There are five independent byte streams: native stdout/stderr/diagnostics
/// and process fd1/fd2 capture. Never join a partial scalar across streams.
#[derive(Default)]
pub struct Decoder { pending: Vec<u8> }

impl Decoder {
    pub fn feed(&mut self, bytes: &[u8], eof: bool, mut text: impl FnMut(&str)) {
        self.pending.extend_from_slice(bytes);
        let mut consumed = 0;
        loop {
            match std::str::from_utf8(&self.pending[consumed..]) {
                Ok(valid) => { text(valid); consumed = self.pending.len(); break; }
                Err(error) => {
                    let valid = error.valid_up_to();
                    if valid > 0 {
                        text(std::str::from_utf8(&self.pending[consumed..consumed + valid]).expect("validated prefix"));
                        consumed += valid;
                    }
                    if let Some(length) = error.error_len() {
                        text("\u{fffd}");
                        consumed += length;
                    } else {
                        if eof { text("\u{fffd}"); consumed = self.pending.len(); }
                        break;
                    }
                }
            }
        }
        self.pending.drain(..consumed);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs::{self, File};
    use std::os::unix::fs::PermissionsExt;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::time::Duration;

    static NEXT: AtomicUsize = AtomicUsize::new(0);
    struct OutputFile { path: std::path::PathBuf }
    impl OutputFile {
        fn create() -> (Self, Writer) {
            assert_eq!(std::env::var("GITHUB_ACTIONS").as_deref(), Ok("true"));
            assert_eq!(std::env::var("RUNNER_ENVIRONMENT").as_deref(), Ok("github-hosted"));
            let root = std::path::PathBuf::from(std::env::var_os("RUNNER_TEMP").expect("hosted scratch"));
            let path = root.join(format!("qfli-driver-events-{}-{}.jsonl", std::process::id(), NEXT.fetch_add(1, Ordering::Relaxed)));
            let file = File::options().write(true).create_new(true).open(&path).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
            let writer = Writer { fd: file.into(), session: "0123456789abcdef0123456789abcdef".into(),
                seq: 0, transport: 0, retained: 0, line_limit: 1024, text_limit: 1024,
                terminal: false, truncated: false, output_limit: false };
            (Self { path }, writer)
        }
        fn frames(&self) -> Vec<Value> {
            fs::read_to_string(&self.path).unwrap().lines().map(|line| serde_json::from_str(line).unwrap()).collect()
        }
    }
    impl Drop for OutputFile { fn drop(&mut self) { fs::remove_file(&self.path).unwrap(); } }

    fn lease() -> Lease { Lease { package_name: "com.azurekiln.qfli.rust.toolchain".into(), long_version_code: "1".into(),
        abi: "x86_64".into(), manifest_sha256: "a".repeat(64) } }

    #[test]
    fn decoded_scalar_budget_is_shared_and_terminal_reports_actual_drop() {
        let (output, mut writer) = OutputFile::create();
        let deadline = Instant::now() + Duration::from_secs(5);
        writer.accepted(&lease(), deadline).unwrap();
        writer.text(0, &"界".repeat(400), deadline).unwrap();
        writer.text(1, "must be drained but not retained", deadline).unwrap();
        writer.finish(None, "", 7, deadline).unwrap();
        let frames = output.frames();
        let text: String = frames.iter().filter_map(|frame| frame.get("text").and_then(Value::as_str)).collect();
        assert_eq!(text, "界".repeat(341));
        assert_eq!(writer.retained, 1023);
        assert!(writer.truncated);
        assert_eq!(frames[0]["lease"]["longVersionCode"], "1");
        assert_eq!(frames.last().unwrap()["exitCode"], 7);
        assert_eq!(frames.last().unwrap()["outputTruncated"], true);
        for (index, frame) in frames.iter().enumerate() { assert_eq!(frame["seq"], index + 1); }
        assert!(fs::read(&output.path).unwrap().split_inclusive(|byte| *byte == b'\n').all(|line| line.len() <= 1024));
        assert!(writer.finish(None, "", 0, deadline).is_err());
    }

    #[test]
    fn escaping_is_measured_after_json_serialization_without_changing_text() {
        let (output, mut writer) = OutputFile::create();
        let deadline = Instant::now() + Duration::from_secs(5);
        writer.text_limit = 131_072;
        writer.accepted(&lease(), deadline).unwrap();
        let text = "\0\n\"\\".repeat(600);
        writer.text(2, &text, deadline).unwrap();
        writer.finish(None, "", 0, deadline).unwrap();
        let frames = output.frames();
        let received: String = frames.iter().filter(|frame| frame["event"] == "stderr")
            .map(|frame| frame["text"].as_str().unwrap()).collect();
        assert_eq!(received, text);
        assert!(!writer.truncated);
        assert!(frames.iter().filter_map(|frame| frame["text"].as_str()).all(|text| text.len() <= 4096));
        assert!(fs::read(&output.path).unwrap().split_inclusive(|byte| *byte == b'\n').all(|line| line.len() <= 1024));
    }

    #[test]
    fn transport_excess_reserves_one_error_terminal_instead_of_silent_success() {
        for events_exhausted in [false, true] {
            let (output, mut writer) = OutputFile::create();
            let deadline = Instant::now() + Duration::from_secs(5);
            writer.accepted(&lease(), deadline).unwrap();
            if events_exhausted { writer.seq = EVENT_COUNT - 1; }
            else { writer.transport = TRANSPORT_BYTES - TERMINAL_RESERVE; }
            writer.text(0, "beyond transport reserve", deadline).unwrap();
            assert!(writer.output_limit && writer.truncated);
            writer.finish(Some("output_limit"), "Output transport budget exceeded", 1, deadline).unwrap();
            let frames = output.frames();
            assert_eq!(frames.len(), 2);
            assert_eq!(frames[1]["code"], "output_limit");
            assert_eq!(frames[1]["outputTruncated"], true);
        }
    }

    #[test]
    fn decoder_preserves_split_scalars_and_counts_replacement_text() {
        let mut decoder = Decoder::default();
        let mut output = String::new();
        decoder.feed(&[0xe7, 0x95], false, |text| output.push_str(text));
        assert!(output.is_empty());
        decoder.feed(&[0x8c, 0xff, b'x', 0xf0], false, |text| output.push_str(text));
        decoder.feed(&[], true, |text| output.push_str(text));
        assert_eq!(output, "界\u{fffd}x\u{fffd}");
        assert_eq!(output.len(), 10);
    }

    #[test]
    fn cancelled_output_and_partial_utf8_drop_without_losing_terminal() {
        // A signal latch is process-global. Run this case alone so concurrent
        // library tests keep their ordinary transport policy.
        if std::env::var_os("QFLI_DRIVER_CANCEL_TEST_CHILD").is_none() {
            let status = std::process::Command::new(std::env::current_exe().unwrap())
                .args(["--exact", "events::tests::cancelled_output_and_partial_utf8_drop_without_losing_terminal"])
                .env("QFLI_DRIVER_CANCEL_TEST_CHILD", "1").status().unwrap();
            assert!(status.success());
            return;
        }
        let (output, mut writer) = OutputFile::create();
        let deadline = Instant::now() + Duration::from_secs(5);
        writer.accepted(&lease(), deadline).unwrap();
        let mut decoders: [Decoder; 5] = std::array::from_fn(|_| Decoder::default());
        for (channel, decoder) in decoders.iter_mut().enumerate() {
            decoder.feed(&[0xe7, 0x95], false, |text| writer.text(channel, text, deadline).unwrap());
        }
        process::install_signals().unwrap();
        assert_eq!(unsafe { libc::raise(libc::SIGTERM) }, 0);
        assert!(process::cancelled());
        for (channel, decoder) in decoders.iter_mut().enumerate() {
            writer.text(channel, "pending native or captured text", deadline).unwrap();
            decoder.feed(&[], true, |text| writer.text(channel, text, deadline).unwrap());
        }
        assert!(writer.truncated);
        assert!(!writer.output_limit);
        writer.finish(Some("cancelled"), "Execution cancelled", 130, deadline).unwrap();
        let frames = output.frames();
        assert_eq!(frames.len(), 2);
        assert_eq!(frames[0]["event"], "accepted");
        assert_eq!(frames[1]["seq"], 2);
        assert_eq!(frames[1]["code"], "cancelled");
        assert_eq!(frames[1]["exitCode"], 130);
        assert_eq!(frames[1]["outputTruncated"], true);
    }

    #[test]
    fn expired_text_is_dropped_and_terminal_keeps_the_same_deadline() {
        let (output, mut writer) = OutputFile::create();
        writer.accepted(&lease(), Instant::now() + Duration::from_secs(5)).unwrap();
        let deadline = Instant::now() - Duration::from_millis(1);
        for channel in 0..5 { writer.text(channel, "expired output", deadline).unwrap(); }
        assert!(writer.truncated);
        assert!(!writer.output_limit);
        assert_eq!(writer.retained, 0);
        let error = writer.finish(Some("timeout"), "Execution deadline exceeded", 124, deadline).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::TimedOut);
        assert_eq!(output.frames().len(), 1);
    }
}
