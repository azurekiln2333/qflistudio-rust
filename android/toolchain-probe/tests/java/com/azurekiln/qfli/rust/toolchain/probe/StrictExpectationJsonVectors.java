package com.azurekiln.qfli.rust.toolchain.probe;

import java.nio.file.Files;
import java.nio.file.Path;

/** Dependency-free hosted regression entry point for the production syntax fence. */
public final class StrictExpectationJsonVectors {
    private static int accepted;
    private static int rejected;

    public static void main(String[] arguments) throws Exception {
        String temporary = System.getenv("RUNNER_TEMP");
        if (!"true".equals(System.getenv("GITHUB_ACTIONS"))
                || !"github-hosted".equals(System.getenv("RUNNER_ENVIRONMENT"))
                || temporary == null || !Path.of(temporary).isAbsolute()
                || !Files.isDirectory(Path.of(temporary))) {
            throw new IllegalStateException("Strict JSON regressions run only on GitHub-hosted runners");
        }
        if (arguments.length != 0) {
            throw new IllegalArgumentException("No test filters or replacement vector inputs are accepted");
        }

        // These are syntax fixtures, not valid package expectations or PM evidence.
        accept("empty-object", "{}");
        accept("whitespace", " \t\r\n{\"schema\":1}\r\n");
        accept("nested-objects", "{\"schema\":1,\"metadata\":{\"actions\":\"[]\",\"commands\":\"{}\"}}");
        accept("all-tokens", "{\"a\":[true,false,null,0,-0,17,-42,1.2,0.1,1e3,2E-2,3e+4,{},[]]}");
        accept("legal-escapes", "{\"a\":\"\\\"\\\\\\/\\b\\f\\n\\r\\t\\u0001\\u001f\"}");
        accept("literal-punctuation", "{\"a\":\"semi; equals= slash/ hash# and : comma,\"}");
        accept("escaped-name", "{\"\\u0061\":\"ok\"}");
        accept("escaped-supplementary", "{\"a\":\"\\ud83d\\ude00\"}");
        accept("literal-supplementary", "{\"a\":\"" + new String(Character.toChars(0x1f600)) + "\"}");
        accept("literal-del-and-line-separators", "{\"a\":\"" + (char) 127 + (char) 0x2028 + (char) 0x2029 + "\"}");

        reject("semicolon-root", "{\"schema\":1;\"caseId\":\"probe\"}");
        reject("semicolon-metadata", "{\"metadata\":{\"a\":\"x\";\"b\":\"y\"}}");
        reject("semicolon-array", "{\"a\":[1;2]}");
        reject("unknown-escape-value", "{\"a\":\"\\q\"}");
        reject("unknown-escape-name", "{\"\\q\":\"x\"}");
        reject("escaped-single-quote", "{\"a\":\"\\'\"}");
        reject("hex-escape", "{\"a\":\"\\x41\"}");
        reject("vertical-tab-escape", "{\"a\":\"\\v\"}");
        for (int control = 0; control < 32; control++) {
            String raw = Character.toString((char) control);
            reject("raw-control-value-" + control, "{\"a\":\"x" + raw + "y\"}");
            reject("raw-control-name-" + control, "{\"x" + raw + "y\":1}");
            reject("escaped-raw-control-" + control, "{\"a\":\"x\\" + raw + "y\"}");
            if (control != 9 && control != 10 && control != 13) {
                reject("non-json-whitespace-" + control, "{" + raw + "\"a\":1}");
            }
        }

        reject("decoded-duplicate-name", "{\"schema\":1,\"sch\\u0065ma\":1}");
        reject("decoded-duplicate-metadata", "{\"metadata\":{\"a\":\"x\",\"\\u0061\":\"x\"}}");
        reject("duplicate-supplementary", "{\"" + new String(Character.toChars(0x1f600))
            + "\":1,\"\\ud83d\\ude00\":2}");
        reject("unpaired-high-escape", "{\"a\":\"\\ud800\"}");
        reject("unpaired-low-escape", "{\"a\":\"\\udc00\"}");
        reject("high-then-nonsurrogate", "{\"a\":\"\\ud800\\u0041\"}");
        reject("two-high-surrogates", "{\"a\":\"\\ud800\\ud800\"}");
        reject("raw-unpaired-high", "{\"a\":\"" + (char) 0xd800 + "\"}");
        reject("raw-unpaired-low", "{\"a\":\"" + (char) 0xdc00 + "\"}");
        reject("decoded-nul", "{\"a\":\"\\u0000\"}");
        reject("short-unicode-escape", "{\"a\":\"\\u123\"}");
        reject("nonhex-unicode-escape", "{\"a\":\"\\u00gg\"}");
        reject("nonascii-hex-digit", "{\"a\":\"\\u00" + (char) 0xff11 + "1\"}");
        reject("bom", Character.toString((char) 0xfeff) + "{}");

        for (String number : new String[] {"01", "-01", "+1", "-", ".1", "1.", "1e", "1e+",
                "1E-", "--1", "NaN", "Infinity", "0x1", "1_0", "1 2"}) {
            reject("bad-number-" + number, "{\"a\":" + number + "}");
        }
        reject("single-quotes", "{'schema':1}");
        reject("unquoted-name", "{schema:1}");
        reject("equals-name-separator", "{\"schema\"=1}");
        reject("arrow-name-separator", "{\"schema\"=>1}");
        reject("missing-colon", "{\"schema\" 1}");
        reject("missing-comma", "{\"a\":1 \"b\":2}");
        reject("trailing-object-comma", "{\"schema\":1,}");
        reject("trailing-array-comma", "{\"a\":[1,]}");
        reject("missing-array-value", "{\"a\":[,1]}");
        reject("slash-comment", "{\"schema\":/*comment*/1}");
        reject("line-comment", "{\"schema\":1//comment\n}");
        reject("hash-comment", "{\"schema\":1#comment\n}");
        reject("trailing-document", "{}{}");
        reject("trailing-token", "{}true");
        reject("root-array", "[]");
        reject("root-null", "null");
        reject("truncated-object", "{\"a\":1");
        reject("truncated-string", "{\"a\":\"x");
        reject("truncated-backslash", "{\"a\":\"x\\");
        reject("empty-document", "");
        reject("null-document", null);
        reject("deep-array", "{\"a\":" + "[".repeat(40) + "0" + "]".repeat(40) + "}");
        reject("oversized-document", "{\"a\":\"" + "x".repeat(65536) + "\"}");

        System.out.println("Strict expectation JSON vectors: " + accepted + " accepted, "
            + rejected + " rejected; production fence only, PackageManager execution unrun");
    }

    private static void accept(String name, String input) {
        try {
            StrictExpectationJson.validate(input);
        } catch (IllegalArgumentException failure) {
            throw new AssertionError("Valid strict JSON rejected: " + name, failure);
        }
        accepted++;
    }

    private static void reject(String name, String input) {
        try {
            StrictExpectationJson.validate(input);
        } catch (IllegalArgumentException expected) {
            rejected++;
            return;
        }
        throw new AssertionError("Invalid strict JSON accepted: " + name);
    }
}
