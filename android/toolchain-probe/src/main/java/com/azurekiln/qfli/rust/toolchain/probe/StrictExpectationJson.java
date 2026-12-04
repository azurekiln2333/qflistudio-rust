package com.azurekiln.qfli.rust.toolchain.probe;

import java.util.HashSet;
import java.util.Set;

/** Strict syntax fence, not a schema decoder or a capability canonicalizer. */
final class StrictExpectationJson {
    private static final int MAX_CHARS = 65536;
    private static final int MAX_DEPTH = 32;
    private final String input;
    private int cursor;

    private StrictExpectationJson(String input) {
        this.input = input;
    }

    static void validate(String input) {
        if (input == null || input.isEmpty() || input.length() > MAX_CHARS) {
            throw invalid();
        }
        StrictExpectationJson parser = new StrictExpectationJson(input);
        parser.whitespace();
        if (!parser.at('{')) {
            throw invalid();
        }
        parser.value(0);
        parser.whitespace();
        if (parser.cursor != input.length()) {
            throw invalid();
        }
    }

    private static IllegalArgumentException invalid() {
        // Do not echo a caller-controlled token, offset, value or source text.
        return new IllegalArgumentException("Invalid strict expectation JSON");
    }

    private void value(int depth) {
        if (depth > MAX_DEPTH) {
            throw invalid();
        }
        whitespace();
        if (at('{')) {
            object(depth);
        } else if (at('[')) {
            array(depth);
        } else if (at('"')) {
            string();
        } else if (at('t')) {
            literal("true");
        } else if (at('f')) {
            literal("false");
        } else if (at('n')) {
            literal("null");
        } else {
            number();
        }
    }

    private void object(int depth) {
        take('{');
        whitespace();
        if (consume('}')) {
            return;
        }
        Set<String> keys = new HashSet<>();
        while (true) {
            whitespace();
            String key = string();
            if (!keys.add(key)) {
                throw invalid();
            }
            whitespace();
            take(':');
            value(depth + 1);
            whitespace();
            if (consume('}')) {
                return;
            }
            // Semicolons, missing commas and trailing commas are not JSON.
            take(',');
        }
    }

    private void array(int depth) {
        take('[');
        whitespace();
        if (consume(']')) {
            return;
        }
        while (true) {
            value(depth + 1);
            whitespace();
            if (consume(']')) {
                return;
            }
            take(',');
        }
    }

    private String string() {
        take('"');
        StringBuilder decoded = new StringBuilder();
        while (!at('"')) {
            char unit = stringUnit();
            if (Character.isHighSurrogate(unit)) {
                char low = stringUnit();
                if (!Character.isLowSurrogate(low)) {
                    throw invalid();
                }
                decoded.append(unit).append(low);
            } else if (Character.isLowSurrogate(unit)) {
                throw invalid();
            } else {
                decoded.append(unit);
            }
        }
        take('"');
        return decoded.toString();
    }

    private char stringUnit() {
        if (cursor >= input.length()) {
            throw invalid();
        }
        char unit = input.charAt(cursor++);
        if (unit == '"' || unit < 0x20) {
            throw invalid();
        }
        if (unit != '\\') {
            return unit;
        }
        if (cursor >= input.length()) {
            throw invalid();
        }
        char escaped = input.charAt(cursor++);
        switch (escaped) {
            case '"': return '"';
            case '\\': return '\\';
            case '/': return '/';
            case 'b': return '\b';
            case 'f': return '\f';
            case 'n': return '\n';
            case 'r': return '\r';
            case 't': return '\t';
            case 'u':
                int code = 0;
                for (int index = 0; index < 4; index++) {
                    if (cursor >= input.length()) {
                        throw invalid();
                    }
                    char digit = input.charAt(cursor++);
                    int nibble;
                    if (digit >= '0' && digit <= '9') {
                        nibble = digit - '0';
                    } else if (digit >= 'a' && digit <= 'f') {
                        nibble = digit - 'a' + 10;
                    } else if (digit >= 'A' && digit <= 'F') {
                        nibble = digit - 'A' + 10;
                    } else {
                        throw invalid();
                    }
                    code = (code << 4) | nibble;
                }
                // The caller contract additionally forbids decoded NUL.
                if (code == 0) {
                    throw invalid();
                }
                return (char) code;
            default:
                // Android JsonReader accepts unknown escapes even in strict mode.
                throw invalid();
        }
    }

    private void number() {
        consume('-');
        if (!consume('0')) {
            if (cursor >= input.length() || input.charAt(cursor) < '1' || input.charAt(cursor) > '9') {
                throw invalid();
            }
            cursor++;
            digits();
        }
        if (consume('.')) {
            requiredDigits();
        }
        if (consume('e') || consume('E')) {
            if (!consume('+')) {
                consume('-');
            }
            requiredDigits();
        }
    }

    private void requiredDigits() {
        int start = cursor;
        digits();
        if (start == cursor) {
            throw invalid();
        }
    }

    private void digits() {
        while (cursor < input.length() && input.charAt(cursor) >= '0' && input.charAt(cursor) <= '9') {
            cursor++;
        }
    }

    private void literal(String literal) {
        if (!input.startsWith(literal, cursor)) {
            throw invalid();
        }
        cursor += literal.length();
    }

    private void whitespace() {
        while (cursor < input.length()) {
            char unit = input.charAt(cursor);
            if (unit != ' ' && unit != '\t' && unit != '\r' && unit != '\n') {
                return;
            }
            cursor++;
        }
    }

    private boolean at(char unit) {
        return cursor < input.length() && input.charAt(cursor) == unit;
    }

    private boolean consume(char unit) {
        if (!at(unit)) {
            return false;
        }
        cursor++;
        return true;
    }

    private void take(char unit) {
        if (!consume(unit)) {
            throw invalid();
        }
    }
}
