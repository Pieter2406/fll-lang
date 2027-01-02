// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/** The little JSON that `fll play` speaks, so that these tests ask no library of you: numbers are whole */
final class Json {
    private final String text;
    private int at;

    private Json(String text) { this.text = text; }

    static Object read(String text) { return new Json(text).value(); }

    /** nothing there is an empty one */
    @SuppressWarnings("unchecked")
    static Map<String, Object> object(Object o) { return o == null ? Map.of() : (Map<String, Object>) o; }

    static String write(Object o) {
        if (o instanceof Map<?, ?> m) return m.entrySet().stream().map(e -> quoted((String) e.getKey()) + ":" + write(e.getValue())).collect(Collectors.joining(",", "{", "}"));
        if (o instanceof List<?> l) return l.stream().map(Json::write).collect(Collectors.joining(",", "[", "]"));
        return o instanceof String s ? quoted(s) : String.valueOf(o);
    }

    private static String quoted(String s) {
        StringBuilder out = new StringBuilder("\"");
        s.chars().forEach(c -> out.append(c == '"' || c == '\\' ? "\\" + (char) c : c < ' ' || c > '~' ? String.format("\\u%04x", c) : String.valueOf((char) c)));
        return out.append('"').toString();
    }

    private char next() {
        while (Character.isWhitespace(text.charAt(at))) at++;
        return text.charAt(at);
    }

    private Object value() {
        switch (next()) {
            case '{': return map();
            case '[': return list();
            case '"': return string();
            default:
                int from = at;
                while (at < text.length() && ",]} \t\r\n".indexOf(text.charAt(at)) < 0) at++;
                String word = text.substring(from, at);
                return switch (word) { case "null" -> null; case "true" -> true; case "false" -> false; default -> Long.valueOf(word); };
        }
    }

    private Map<String, Object> map() {
        Map<String, Object> out = new LinkedHashMap<>();
        at++;
        while (next() != '}') {
            if (text.charAt(at) == ',') { at++; next(); }
            String name = string();
            next();
            at++;                                              // the colon
            out.put(name, value());
        }
        at++;
        return out;
    }

    private List<Object> list() {
        List<Object> out = new ArrayList<>();
        at++;
        while (next() != ']') {
            if (text.charAt(at) == ',') at++;
            out.add(value());
        }
        at++;
        return out;
    }

    private String string() {
        StringBuilder out = new StringBuilder();
        for (at++; text.charAt(at) != '"'; at++) {
            char c = text.charAt(at);
            if (c != '\\') { out.append(c); continue; }
            c = text.charAt(++at);
            if (c == 'u') { out.append((char) Integer.parseInt(text.substring(at + 1, at + 5), 16)); at += 4; }
            else out.append("bfnrt".indexOf(c) < 0 ? c : "\b\f\n\r\t".charAt("bfnrt".indexOf(c)));
        }
        at++;
        return out.toString();
    }
}
