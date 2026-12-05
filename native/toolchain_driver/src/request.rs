//! Structural correlation and portable Rust semantics for qfli-toolchain/1.
//!
//! This is a request parser, not Core's capability canonicalizer. Numeric tokens
//! remain lexical until semantic validation. Filesystem ownership, no-follow
//! traversal, finite input acquisition and runtime admission belong to later
//! driver stages; successful correlation alone never authorizes an action.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use serde::de::{self, MapAccess, SeqAccess, Visitor};
use serde::{Deserialize, Deserializer};
use serde_json::value::RawValue;

pub const PROTOCOL: &str = "qfli-toolchain/1";
pub const PREACCEPT_DIAGNOSTIC: &str = "qfli-toolchain: invalid request\n";
pub const REQUEST_MAX_BYTES: usize = 65_536;
pub const REQUEST_MAX_DEPTH: usize = 128;

const TOP_KEYS: &[&str] = &[
    "protocol", "sessionId", "action", "language", "projectRoot", "entry",
    "outputDir", "assetsRoot", "timeoutMs", "stdinPresent", "argv", "lease", "options",
];
const LEASE_KEYS: &[&str] = &["packageName", "longVersionCode", "abi", "manifestSha256"];

/// Every failure here requires empty stdout, the fixed diagnostic and exit 2.
/// No error variant retains caller-controlled text.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PreAcceptError {
    TooLarge,
    InvalidUtf8,
    InvalidJson,
    DuplicateKey,
    InvalidUnicode,
    TooDeep,
    UnknownEnvelopeKey,
    InvalidProtocol,
    InvalidSessionId,
    InvalidLease,
}

/// Report only after accepted first and then one correlated error terminal.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SemanticError { BadRequest, UnsupportedAction, UnsupportedLanguage }

impl SemanticError {
    pub fn code(self) -> &'static str {
        match self {
            Self::BadRequest => "bad_request",
            Self::UnsupportedAction => "unsupported_action",
            Self::UnsupportedLanguage => "unsupported_language",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Lease {
    pub package_name: String,
    pub long_version_code: String,
    pub abi: String,
    pub manifest_sha256: String,
}

/// Private fields keep request correlation bound to the same parsed bytes.
#[derive(Debug, PartialEq, Eq)]
pub struct RequestEnvelope {
    session_id: String,
    lease: Lease,
    fields: BTreeMap<String, Node>,
}

#[derive(Debug, Clone, Copy)]
pub struct SemanticLimits {
    pub stdin_bytes: usize,
    pub argv_count: usize,
    pub argv_bytes: usize,
    pub timeout_ms: u64,
}

impl Default for SemanticLimits {
    fn default() -> Self {
        Self { stdin_bytes: 1_048_576, argv_count: 64, argv_bytes: 16_384, timeout_ms: 120_000 }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct ValidatedRequest {
    pub action: String,
    pub language: String,
    pub project_root: String,
    pub entry: String,
    pub output_dir: String,
    pub assets_root: String,
    pub timeout_ms: u64,
    pub stdin_present: bool,
    pub argv: Vec<String>,
}

impl RequestEnvelope {
    pub fn session_id(&self) -> &str { &self.session_id }
    pub fn lease(&self) -> &Lease { &self.lease }

    /// Call only after emitting accepted. This has no filesystem, process or
    /// native-library effects. admitted_actions comes from a verified profile;
    /// an empty profile cannot authorize either candidate.
    pub fn validate_semantics(
        &self,
        limits: SemanticLimits,
        stdin_len: usize,
        admitted_actions: &[&str],
    ) -> Result<ValidatedRequest, SemanticError> {
        if limits.stdin_bytes > 1_048_576 || limits.argv_count > 64
            || limits.argv_bytes > 16_384 || !(1_000..=120_000).contains(&limits.timeout_ms)
        { return Err(SemanticError::BadRequest); }
        let action = required_string(&self.fields, "action")?;
        let language = required_string(&self.fields, "language")?;
        if language != "rust" { return Err(SemanticError::UnsupportedLanguage); }
        if !matches!(action, "run" | "analyze") || !admitted_actions.contains(&action) {
            return Err(SemanticError::UnsupportedAction);
        }
        let project_root = required_string(&self.fields, "projectRoot")?;
        let output_dir = required_string(&self.fields, "outputDir")?;
        let assets_root = required_string(&self.fields, "assetsRoot")?;
        if !absolute_path(project_root) || !absolute_path(output_dir) || !absolute_path(assets_root)
            || overlaps(project_root, output_dir) || overlaps(project_root, assets_root)
            || overlaps(output_dir, assets_root)
        { return Err(SemanticError::BadRequest); }
        let entry = required_string(&self.fields, "entry")?;
        if !relative_entry(entry) { return Err(SemanticError::BadRequest); }
        let timeout_ms = match self.fields.get("timeoutMs") {
            Some(Node::Number(lexeme)) if !lexeme.contains(['.', 'e', 'E']) =>
                lexeme.parse::<u64>().map_err(|_| SemanticError::BadRequest)?,
            _ => return Err(SemanticError::BadRequest),
        };
        if !(1_000..=limits.timeout_ms).contains(&timeout_ms) { return Err(SemanticError::BadRequest); }
        let stdin_present = match self.fields.get("stdinPresent") {
            Some(Node::Bool(value)) => *value,
            _ => return Err(SemanticError::BadRequest),
        };
        if stdin_len > limits.stdin_bytes || (!stdin_present && stdin_len != 0) {
            return Err(SemanticError::BadRequest);
        }
        let arguments = match self.fields.get("argv") {
            Some(Node::Array(arguments)) if arguments.len() <= limits.argv_count => arguments,
            _ => return Err(SemanticError::BadRequest),
        };
        let mut argv = Vec::with_capacity(arguments.len());
        let mut total = 0usize;
        for argument in arguments {
            let Node::String(argument) = argument else { return Err(SemanticError::BadRequest); };
            if argument.contains('\0') || argument.len() > 4096 || argument.len() > limits.argv_bytes - total {
                return Err(SemanticError::BadRequest);
            }
            total += argument.len();
            argv.push(argument.clone());
        }
        if action == "analyze" && (stdin_present || stdin_len != 0 || !argv.is_empty()) {
            return Err(SemanticError::BadRequest);
        }
        match self.fields.get("options") {
            None => {}
            Some(Node::Object(options)) if options.is_empty() => {}
            _ => return Err(SemanticError::BadRequest),
        }
        Ok(ValidatedRequest {
            action: action.to_owned(), language: language.to_owned(),
            project_root: project_root.to_owned(), entry: entry.to_owned(),
            output_dir: output_dir.to_owned(), assets_root: assets_root.to_owned(),
            timeout_ms, stdin_present, argv,
        })
    }
}

/// Parse all JSON syntax/Unicode/duplicates before checking the closed envelope
/// and lease. RawValue never rounds numbers or rejects a valid huge exponent
/// because of a machine-number overflow.
pub fn parse_envelope(bytes: &[u8], compiled_abi: &str) -> Result<RequestEnvelope, PreAcceptError> {
    if bytes.len() > REQUEST_MAX_BYTES { return Err(PreAcceptError::TooLarge); }
    let source = std::str::from_utf8(bytes).map_err(|_| PreAcceptError::InvalidUtf8)?;
    if source.starts_with('\u{feff}') { return Err(PreAcceptError::InvalidJson); }
    let raw: &RawValue = serde_json::from_str(source).map_err(|_| PreAcceptError::InvalidJson)?;
    let Node::Object(fields) = decode_node(raw, 0)? else { return Err(PreAcceptError::InvalidJson); };
    if fields.keys().any(|key| !TOP_KEYS.contains(&key.as_str())) {
        return Err(PreAcceptError::UnknownEnvelopeKey);
    }
    if as_string(fields.get("protocol")) != Some(PROTOCOL) { return Err(PreAcceptError::InvalidProtocol); }
    let session = as_string(fields.get("sessionId")).ok_or(PreAcceptError::InvalidSessionId)?;
    if !lower_hex(session, 32) { return Err(PreAcceptError::InvalidSessionId); }
    let lease = decode_lease(fields.get("lease"), compiled_abi)?;
    Ok(RequestEnvelope { session_id: session.to_owned(), lease, fields })
}

#[derive(Debug, PartialEq, Eq)]
enum Node { Null, Bool(bool), String(String), Number(String), Array(Vec<Node>), Object(BTreeMap<String, Node>) }

fn decode_node(raw: &RawValue, containers: usize) -> Result<Node, PreAcceptError> {
    let source = raw.get();
    match source.as_bytes().first() {
        Some(b'{') => {
            if containers >= REQUEST_MAX_DEPTH { return Err(PreAcceptError::TooDeep); }
            let RawMembers(members) = serde_json::from_str(source).map_err(|error| {
                if error.to_string().contains("duplicate decoded key") { PreAcceptError::DuplicateKey }
                else if error.to_string().contains("invalid Unicode string") { PreAcceptError::InvalidUnicode }
                else { PreAcceptError::InvalidJson }
            })?;
            let mut decoded = BTreeMap::new();
            for (key, value) in members { decoded.insert(key, decode_node(value, containers + 1)?); }
            Ok(Node::Object(decoded))
        }
        Some(b'[') => {
            if containers >= REQUEST_MAX_DEPTH { return Err(PreAcceptError::TooDeep); }
            let RawElements(elements) = serde_json::from_str(source).map_err(|_| PreAcceptError::InvalidJson)?;
            Ok(Node::Array(elements.into_iter().map(|value| decode_node(value, containers + 1))
                .collect::<Result<Vec<_>, _>>()?))
        }
        Some(b'"') => serde_json::from_str::<String>(source)
            .map(Node::String).map_err(|_| PreAcceptError::InvalidUnicode),
        Some(b't') => Ok(Node::Bool(true)),
        Some(b'f') => Ok(Node::Bool(false)),
        Some(b'n') => Ok(Node::Null),
        Some(b'-' | b'0'..=b'9') => Ok(Node::Number(source.to_owned())),
        _ => Err(PreAcceptError::InvalidJson),
    }
}

// Each visitor parses one container and borrows raw child tokens. Recursing
// explicitly validates nested strings. RawValue's ignored-string scanner alone
// does not reject unpaired surrogates.
struct RawMembers<'a>(Vec<(String, &'a RawValue)>);
impl<'de> Deserialize<'de> for RawMembers<'de> {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct MembersVisitor;
        impl<'de> Visitor<'de> for MembersVisitor {
            type Value = RawMembers<'de>;
            fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result { formatter.write_str("JSON object") }
            fn visit_map<A: MapAccess<'de>>(self, mut access: A) -> Result<Self::Value, A::Error> {
                let mut members = Vec::new();
                let mut keys = BTreeSet::new();
                while let Some(key) = access.next_key::<String>()? {
                    if !keys.insert(key.clone()) { return Err(de::Error::custom("duplicate decoded key")); }
                    members.push((key, access.next_value::<&'de RawValue>()?));
                }
                Ok(RawMembers(members))
            }
        }
        deserializer.deserialize_map(MembersVisitor)
    }
}
struct RawElements<'a>(Vec<&'a RawValue>);
impl<'de> Deserialize<'de> for RawElements<'de> {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct ElementsVisitor;
        impl<'de> Visitor<'de> for ElementsVisitor {
            type Value = RawElements<'de>;
            fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result { formatter.write_str("JSON array") }
            fn visit_seq<A: SeqAccess<'de>>(self, mut access: A) -> Result<Self::Value, A::Error> {
                let mut elements = Vec::new();
                while let Some(value) = access.next_element::<&'de RawValue>()? { elements.push(value); }
                Ok(RawElements(elements))
            }
        }
        deserializer.deserialize_seq(ElementsVisitor)
    }
}

fn decode_lease(value: Option<&Node>, compiled_abi: &str) -> Result<Lease, PreAcceptError> {
    let Some(Node::Object(fields)) = value else { return Err(PreAcceptError::InvalidLease); };
    if fields.len() != LEASE_KEYS.len() || fields.keys().any(|key| !LEASE_KEYS.contains(&key.as_str())) {
        return Err(PreAcceptError::InvalidLease);
    }
    let package = as_string(fields.get("packageName")).ok_or(PreAcceptError::InvalidLease)?;
    let version = as_string(fields.get("longVersionCode")).ok_or(PreAcceptError::InvalidLease)?;
    let abi = as_string(fields.get("abi")).ok_or(PreAcceptError::InvalidLease)?;
    let digest = as_string(fields.get("manifestSha256")).ok_or(PreAcceptError::InvalidLease)?;
    if !package_name(package) || !positive_int64(version) || !lower_hex(digest, 64)
        || !matches!(compiled_abi, "arm64-v8a" | "x86_64") || abi != compiled_abi
    { return Err(PreAcceptError::InvalidLease); }
    Ok(Lease { package_name: package.to_owned(), long_version_code: version.to_owned(),
               abi: abi.to_owned(), manifest_sha256: digest.to_owned() })
}
fn as_string(value: Option<&Node>) -> Option<&str> {
    match value { Some(Node::String(value)) => Some(value), _ => None }
}
fn required_string<'a>(fields: &'a BTreeMap<String, Node>, name: &str) -> Result<&'a str, SemanticError> {
    as_string(fields.get(name)).ok_or(SemanticError::BadRequest)
}
fn lower_hex(value: &str, length: usize) -> bool {
    value.len() == length && value.bytes().all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}
// Amendment 5: fullmatch [A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+
// after JSON decoding. String::len counts UTF-8 bytes. This named grammar is
// separate from amendment 4's opaque visible-ASCII IDs.
fn package_name(value: &str) -> bool {
    if !(3..=223).contains(&value.len()) { return false; }
    let parts = value.split('.').collect::<Vec<_>>();
    parts.len() >= 2 && parts.iter().all(|part| {
        let mut bytes = part.bytes();
        bytes.next().is_some_and(|byte| byte.is_ascii_alphabetic())
            && bytes.all(|byte| byte.is_ascii_alphanumeric() || byte == b'_')
    })
}
fn positive_int64(value: &str) -> bool {
    !value.is_empty() && value.len() <= 19 && !value.starts_with('0')
        && value.bytes().all(|byte| byte.is_ascii_digit())
        && value.parse::<u64>().is_ok_and(|number| number <= i64::MAX as u64)
}
fn absolute_path(value: &str) -> bool {
    value.starts_with('/') && value.len() <= 4096 && !value.contains('\0')
        && (value == "/" || value[1..].split('/').all(|part| !part.is_empty() && part != "." && part != ".."))
}
fn overlaps(left: &str, right: &str) -> bool {
    left == right || left == "/" || right == "/"
        || left.strip_prefix(right).is_some_and(|tail| tail.starts_with('/'))
        || right.strip_prefix(left).is_some_and(|tail| tail.starts_with('/'))
}
fn relative_entry(value: &str) -> bool {
    if value.is_empty() || value.len() > 240 || value.contains(['\\', ':'])
        || value.chars().any(|character| character <= '\u{1f}' || character == '\u{7f}')
    { return false; }
    let parts = value.split('/').collect::<Vec<_>>();
    parts.len() <= 64 && parts.iter().all(|part| !part.is_empty() && *part != "." && *part != "..")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn request(action: &str, timeout: &str, extra: &str) -> String {
        format!(r#"{{"protocol":"qfli-toolchain/1","sessionId":"0123456789abcdef0123456789abcdef","action":"{action}","language":"rust","projectRoot":"/data/user/0/next/files/project","entry":"src/main.rs","outputDir":"/data/user/0/next/cache/session/output","assetsRoot":"/data/user/0/next/files/assets","timeoutMs":{timeout},"stdinPresent":true,"argv":[],"lease":{{"packageName":"com.azurekiln.qfli.rust.toolchain","longVersionCode":"1","abi":"arm64-v8a","manifestSha256":"{}"}},"options":{{}}{extra}}}"#, "a".repeat(64))
    }

    #[test]
    fn preserves_valid_extreme_number_lexemes_until_semantic_validation() {
        for token in ["1000.0", "1e3", "1E+3", "1e999999999999999999999", "18446744073709551616"] {
            let bytes = request("run", token, "");
            let envelope = parse_envelope(bytes.as_bytes(), "arm64-v8a");
            assert!(envelope.is_ok(), "syntax parser rejected valid token {token}");
            assert_eq!(envelope.unwrap().validate_semantics(SemanticLimits::default(), 0, &["run"]),
                       Err(SemanticError::BadRequest), "semantic boundary accepted {token}");
        }
        let integral = request("run", "1000", "");
        let envelope = parse_envelope(integral.as_bytes(), "arm64-v8a").unwrap();
        assert_eq!(envelope.validate_semantics(SemanticLimits::default(), 0, &["run"])
                   .unwrap().timeout_ms, 1000);
    }

    #[test]
    fn rejects_decoded_duplicate_keys_at_every_depth_before_correlation() {
        let top = request("run", "1000", r#", "protocol": "qfli-toolchain/1""#);
        assert_eq!(parse_envelope(top.as_bytes(), "arm64-v8a"), Err(PreAcceptError::DuplicateKey));
        for nested in [r#"{"x":{"a":1,"\u0061":2}}"#, r#"{"x":[{"a":1,"\u0061":2}]}"#] {
            let source = request("run", "1000", "").replace(r#""options":{}"#, &format!(r#""options":{nested}"#));
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"), Err(PreAcceptError::DuplicateKey));
        }
    }

    #[test]
    fn correlation_rejects_closed_envelope_lease_and_compiled_abi_mismatch() {
        assert_eq!(parse_envelope(request("run", "1000", r#", "unknown": true"#).as_bytes(), "arm64-v8a"),
                   Err(PreAcceptError::UnknownEnvelopeKey));
        assert_eq!(parse_envelope(request("run", "1000", "").as_bytes(), "x86_64"),
                   Err(PreAcceptError::InvalidLease));
        for value in ["0", "01", "+1", "1.0", "9223372036854775808"] {
            let source = request("run", "1000", "").replace(r#""longVersionCode":"1""#,
                                                               &format!(r#""longVersionCode":"{value}""#));
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"), Err(PreAcceptError::InvalidLease));
        }
    }

    #[test]
    fn rejects_invalid_unicode_and_duplicate_escaped_lease_keys_preaccept() {
        let invalid = request("run", "1000", "").replace("src/main.rs", r"src/\ud800.rs");
        assert_eq!(parse_envelope(invalid.as_bytes(), "arm64-v8a"), Err(PreAcceptError::InvalidUnicode));
        let duplicate = request("run", "1000", "").replace(r#""longVersionCode":"#,
            r#""\u0070ackageName":"com.azurekiln.qfli.rust.toolchain","longVersionCode":"#);
        assert_eq!(parse_envelope(duplicate.as_bytes(), "arm64-v8a"), Err(PreAcceptError::DuplicateKey));
    }

    #[test]
    fn semantic_errors_remain_correlated_and_do_not_imply_action_support() {
        let unsupported = parse_envelope(request("run", "1000", "").as_bytes(), "arm64-v8a").unwrap();
        assert_eq!(unsupported.validate_semantics(SemanticLimits::default(), 0, &[]),
                   Err(SemanticError::UnsupportedAction));
        let invalid_language = request("run", "1000", "").replace("\"language\":\"rust\"", "\"language\":\"c\"");
        assert_eq!(parse_envelope(invalid_language.as_bytes(), "arm64-v8a").unwrap()
                   .validate_semantics(SemanticLimits::default(), 0, &["run"]),
                   Err(SemanticError::UnsupportedLanguage));
        for (needle, replacement) in [
            ("src/main.rs", r"src/\u0000.rs"),
            ("\"argv\":[]", r#""argv":["a\u0000b"]"#),
        ] {
            let source = request("run", "1000", "").replace(needle, replacement);
            let envelope = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap();
            assert_eq!(envelope.validate_semantics(SemanticLimits::default(), 0, &["run"]),
                       Err(SemanticError::BadRequest));
        }
    }

    #[test]
    fn malformed_syntax_utf8_trailing_bytes_and_bom_never_correlate() {
        for token in ["NaN", "Infinity", "01", "+1", ".1", "1.", "1e", "-", "--1"] {
            assert!(parse_envelope(request("run", token, "").as_bytes(), "arm64-v8a").is_err());
        }
        let source = request("run", "1000", "");
        for suffix in ["{}", "null", "x", "\0"] {
            assert!(parse_envelope(format!("{source}{suffix}").as_bytes(), "arm64-v8a").is_err());
        }
        assert!(parse_envelope(format!("\u{feff}{source}").as_bytes(), "arm64-v8a").is_err());
        let mut invalid_utf8 = source.into_bytes();
        invalid_utf8[0] = 0xff;
        assert_eq!(parse_envelope(&invalid_utf8, "arm64-v8a"), Err(PreAcceptError::InvalidUtf8));
        assert!(PREACCEPT_DIAGNOSTIC.ends_with('\n') && PREACCEPT_DIAGNOSTIC.len() <= 4096);
    }

    #[test]
    fn missing_semantics_and_unicode_options_are_checked_in_the_correct_phase() {
        for (member, value) in [("action", "\"run\""), ("entry", "\"src/main.rs\""),
                                ("timeoutMs", "1000"), ("argv", "[]"), ("stdinPresent", "true")] {
            let source = request("run", "1000", "").replace(&format!("\"{member}\":{value},"), "");
            let envelope = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap();
            assert_eq!(envelope.validate_semantics(SemanticLimits::default(), 0, &["run"]), Err(SemanticError::BadRequest));
        }
        let invalid_options = request("run", "1000", "").replace(r#""options":{}"#,
            r#""options":{"unknown":["\ud800"]}"#);
        assert!(parse_envelope(invalid_options.as_bytes(), "arm64-v8a").is_err());
        let semantic_options = request("run", "1000", "").replace(r#""options":{}"#,
            r#""options":{"unknown":["\u0000",1e9999]}"#);
        assert_eq!(parse_envelope(semantic_options.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["run"]), Err(SemanticError::BadRequest));
    }

    #[test]
    fn entry_uses_utf8_bytes_and_keeps_frozen_unicode_grammar() {
        for entry in ["", "../x.rs", "/x.rs", "C:/x.rs", "a//x.rs", "a/./x.rs", "a\\\\x.rs", "a:x.rs", "a\u{7f}.rs"] {
            let source = request("run", "1000", "").replace("src/main.rs", &entry.replace('\\', "\\\\"));
            let envelope = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap();
            assert_eq!(envelope.validate_semantics(SemanticLimits::default(), 0, &["run"]), Err(SemanticError::BadRequest));
        }
        // No pending ASCII-only amendment is adopted. Spaces and valid scalars
        // are allowed; the path is still bounded by encoded bytes/components.
        for count in [79, 80] {
            let entry = format!("{}.rs", "界".repeat(count));
            let source = request("run", "1000", "").replace("src/main.rs", &entry);
            let result = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap()
                .validate_semantics(SemanticLimits::default(), 0, &["run"]);
            assert_eq!(result.is_ok(), count == 79);
        }
        let source = request("run", "1000", "").replace("src/main.rs", "目录/🌍 file.rs");
        assert!(parse_envelope(source.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["run"]).is_ok());
    }

    #[test]
    fn bounds_apply_before_work_and_to_nested_syntax() {
        let source = request("run", "1000", "");
        let mut exact = source.clone();
        exact.push_str(&" ".repeat(REQUEST_MAX_BYTES - exact.len()));
        assert!(parse_envelope(exact.as_bytes(), "arm64-v8a").is_ok());
        exact.push(' ');
        assert_eq!(parse_envelope(exact.as_bytes(), "arm64-v8a"), Err(PreAcceptError::TooLarge));
        for arrays in [127, 128] {
            let nested = format!("{}null{}", "[".repeat(arrays), "]".repeat(arrays));
            let source = source.replace(r#""options":{}"#, &format!(r#""options":{nested}"#));
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a").is_ok(), arrays == 127);
        }
        let arguments = serde_json::to_string(&vec!["x".repeat(4096); 4]).unwrap();
        let source = request("run", "1000", "").replace("\"argv\":[]", &format!("\"argv\":{arguments}"));
        assert!(parse_envelope(source.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["run"]).is_ok());
        let limits = SemanticLimits { argv_bytes: 16383, ..SemanticLimits::default() };
        assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(limits, 0, &["run"]), Err(SemanticError::BadRequest));
    }

    #[test]
    fn semantic_limits_enforce_present_empty_stdin_and_analyze_none_policy() {
        let empty = request("run", "1000", "");
        assert!(parse_envelope(empty.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["run"]).is_ok());
        let false_stdin = empty.replace("\"stdinPresent\":true", "\"stdinPresent\":false");
        assert_eq!(parse_envelope(false_stdin.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 1, &["run"]), Err(SemanticError::BadRequest));
        assert_eq!(parse_envelope(empty.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 1_048_577, &["run"]), Err(SemanticError::BadRequest));
        let analyze = request("analyze", "1000", "");
        assert_eq!(parse_envelope(analyze.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["analyze"]), Err(SemanticError::BadRequest),
            "analysis must omit request stdin; use false even for zero bytes");
        let analyze = analyze.replace("\"stdinPresent\":true", "\"stdinPresent\":false");
        assert!(parse_envelope(analyze.as_bytes(), "arm64-v8a").unwrap()
            .validate_semantics(SemanticLimits::default(), 0, &["analyze"]).is_ok());
    }

    fn request_with_package_json(token: &str) -> String {
        request("run", "1000", "").replace(
            r#""packageName":"com.azurekiln.qfli.rust.toolchain""#,
            &format!(r#""packageName":{token}"#),
        )
    }

    fn request_with_package(package: &str) -> String {
        request_with_package_json(&serde_json::to_string(package).unwrap())
    }

    #[test]
    fn a46_accepts_minimum_segments_and_all_frozen_extension_ids() {
        for package in [
            "a.b", "A.B0_", "com.Example_tool.V2", "a.class", "a.true",
            "com.azurekiln.qfli.cpp.toolchain", "com.azurekiln.qfli.dart.toolchain",
            "com.azurekiln.qfli.go.toolchain", "com.azurekiln.qfli.java.toolchain",
            "com.azurekiln.qfli.json.toolchain", "com.azurekiln.qfli.script.toolchain",
            "com.azurekiln.qfli.note.toolchain", "com.azurekiln.qfli.pyflow.toolchain",
            "com.azurekiln.qfli.rust.toolchain", "com.azurekiln.qfli.sql.toolchain",
            "com.azurekiln.qfli.web.toolchain",
        ] {
            let source = request_with_package(package);
            let envelope = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap();
            assert_eq!(envelope.lease().package_name, package);
            assert!(envelope.validate_semantics(SemanticLimits::default(), 0, &["run"]).is_ok());
        }
    }

    #[test]
    fn a46_bounds_decoded_bytes_without_dns_segment_or_release_record_caps() {
        for length in [3, 200, 201, 222, 223, 224, 256] {
            // Either segment may exceed a DNS label's limit. Only the complete
            // decoded name has a byte ceiling, distinct from release records.
            for package in [format!("a.{}", "a".repeat(length - 2)),
                            format!("{}.b", "a".repeat(length - 2))] {
                assert_eq!(package.len(), length);
                let source = request_with_package(&package);
                let result = parse_envelope(source.as_bytes(), "arm64-v8a");
                if length <= 223 {
                    assert_eq!(result.unwrap().lease().package_name, package);
                } else {
                    assert_eq!(result, Err(PreAcceptError::InvalidLease), "decoded length {length}");
                }
            }
        }
        let many_segments = vec!["a"; 112].join(".");
        assert_eq!(many_segments.len(), 223);
        let source = request_with_package(&many_segments);
        assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a").unwrap().lease().package_name,
                   many_segments);
    }

    #[test]
    fn a46_decodes_escapes_before_matching_counting_and_preserving_identity() {
        for (token, package) in [
            (r#""a.b""#, "a.b"),
            (r#""\u0061\u002eb""#, "a.b"),
            (r#""\u0041\u002eB0\u005f""#, "A.B0_"),
        ] {
            let escaped = request_with_package_json(token);
            let literal = request_with_package(package);
            let envelope = parse_envelope(escaped.as_bytes(), "arm64-v8a").unwrap();
            assert_eq!(envelope.lease().package_name, package);
            assert_eq!(envelope, parse_envelope(literal.as_bytes(), "arm64-v8a").unwrap());
        }
        for length in [222, 223, 224] {
            let package = format!("a.{}", "a".repeat(length - 2));
            let token = format!("\"{}\"", package.bytes()
                .map(|byte| format!(r"\u{byte:04x}")).collect::<String>());
            assert_eq!(token.len(), 2 + 6 * length);
            let escaped = request_with_package_json(&token);
            let result = parse_envelope(escaped.as_bytes(), "arm64-v8a");
            if length <= 223 {
                let literal = request_with_package(&package);
                let envelope = result.unwrap();
                assert_eq!(envelope.lease().package_name, package);
                assert_eq!(envelope, parse_envelope(literal.as_bytes(), "arm64-v8a").unwrap());
            } else {
                assert_eq!(result, Err(PreAcceptError::InvalidLease));
            }
        }
    }

    #[test]
    fn a46_rejects_invalid_segments_and_nonpackage_opaque_punctuation() {
        for package in [
            "", "a", "ab", "android", ".", "..", ".a", ".a.b", "a.", "a.b.", "a..b", "a...b",
            "1a.b", "_a.b", "$a.b", "a.1b", "a._b", "a.$b", "a.b.1c", "a.b._c",
            "a.b-c", "a.b+c", "a.b$c", "a/b", "a\\b", "a:b", "a.\"b", "a.b!", "a.b~",
            "a%2eb", "a.%62", "a.b/c", "a.b\\c", "a.b:c", "a.b\"c",
        ] {
            let source = request_with_package(package);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                       Err(PreAcceptError::InvalidLease), "package {package:?}");
        }
    }

    #[test]
    fn a46_rejects_controls_spaces_and_unicode_over_the_complete_decoded_name() {
        for byte in (0u8..=b' ').chain(std::iter::once(0x7f)) {
            let character = char::from(byte);
            for package in [format!("{character}a.b"), format!("a.{character}b"), format!("a.b{character}")] {
                let source = request_with_package(&package);
                assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                           Err(PreAcceptError::InvalidLease), "package {package:?}");
            }
        }
        for package in [
            "a.b\r\n", "é.b", "a.中", "Ａ.b", "a.Ｂ", "a．b", "e\u{301}.b",
            "a.\u{2028}b", "a.b\u{2029}", "a.🌍", "a.b\u{a0}", "a.b\u{feff}",
        ] {
            let source = request_with_package(package);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                       Err(PreAcceptError::InvalidLease), "package {package:?}");
        }
    }

    #[test]
    fn a46_rejects_escaped_invalid_characters_and_surrogates_in_the_correct_phase() {
        for token in [
            r#""a.b\u0000""#, r#""a.b\u0020""#, r#""a.b\t""#, r#""a.b\r""#,
            r#""a.b\n""#, r#""a.b\r\n""#, r#""a\u002fb""#, r#""a\/b""#,
            r#""a\u005cb""#, r#""a\\b""#, r#""a\u003ab""#, r#""a.\u0022b""#,
            r#""a.b\u007f""#, r#""\u00e9.b""#, r#""a.\u4e2d""#, r#""\uff21.b""#,
            r#""a\uff0eb""#, r#""a.b\u2028""#, r#""a.b\u2029""#, r#""a.\ud83c\udf0d""#,
        ] {
            let source = request_with_package_json(token);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                       Err(PreAcceptError::InvalidLease), "JSON token {token}");
        }
        for token in [r#""a.\ud800""#, r#""a.\udc00""#, r#""a.\ud800b""#] {
            let source = request_with_package_json(token);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                       Err(PreAcceptError::InvalidUnicode), "JSON token {token}");
        }
    }

    #[test]
    fn a46_rejects_missing_wrong_type_and_duplicate_package_members_preaccept() {
        for token in ["null", "1", "true", "false", "[]", "{}", r#"["a.b"]"#, r#"{"value":"a.b"}"#] {
            let source = request_with_package_json(token);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"),
                       Err(PreAcceptError::InvalidLease), "JSON token {token}");
        }
        let missing = request_with_package("a.b").replace(r#""packageName":"a.b","#, "");
        assert_eq!(parse_envelope(missing.as_bytes(), "arm64-v8a"), Err(PreAcceptError::InvalidLease));
        for members in [
            r#""packageName":"a.b","packageName":"a.B""#,
            r#""packageName":"a.b","\u0070ackageName":"a.B""#,
            r#""packageName":"a.b","package\u004eame":"a.b""#,
        ] {
            let source = request_with_package("a.b").replace(r#""packageName":"a.b""#, members);
            assert_eq!(parse_envelope(source.as_bytes(), "arm64-v8a"), Err(PreAcceptError::DuplicateKey));
        }
    }

    #[test]
    fn a46_keeps_different_valid_leases_and_later_semantic_failures_correlatable() {
        for package in ["a.B", "a.b", "org.example.NotCatalogued", "com.azurekiln.qfli.sql.toolchain"] {
            let source = request_with_package(package);
            let envelope = parse_envelope(source.as_bytes(), "arm64-v8a").unwrap();
            let expected = Lease { package_name: package.into(), long_version_code: "1".into(),
                abi: "arm64-v8a".into(), manifest_sha256: "a".repeat(64) };
            // This is the unchanged lease consumed by the accepted writer, not
            // a lookup of Next's installed identity or an action authorization.
            assert_eq!(envelope.lease(), &expected);
            assert_eq!(envelope.session_id(), "0123456789abcdef0123456789abcdef");
            assert_eq!(envelope.validate_semantics(SemanticLimits::default(), 0, &[]),
                       Err(SemanticError::UnsupportedAction));
            for invalid in [source.replace(r#""timeoutMs":1000"#, r#""timeoutMs":1e3"#),
                            source.replace("src/main.rs", r"src/\u0000.rs")] {
                let correlated = parse_envelope(invalid.as_bytes(), "arm64-v8a").unwrap();
                assert_eq!(correlated.lease(), &expected);
                assert_eq!(correlated.session_id(), envelope.session_id());
                assert_eq!(correlated.validate_semantics(SemanticLimits::default(), 0, &["run"]),
                           Err(SemanticError::BadRequest));
            }
        }
        let upper = parse_envelope(request_with_package("a.B").as_bytes(), "arm64-v8a").unwrap();
        let lower = parse_envelope(request_with_package("a.b").as_bytes(), "arm64-v8a").unwrap();
        assert_ne!(upper.lease(), lower.lease());
        let invalid_lease = request_with_package("a._b").replace(r#""action":"run""#, r#""action":"compile""#);
        assert_eq!(parse_envelope(invalid_lease.as_bytes(), "arm64-v8a"), Err(PreAcceptError::InvalidLease));
    }
}
