// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

/**
 * Is what the app did what the test of the spec says? The same as `judge` in play.py of FLL, in the same words: FLL holds the two to each other, so mend them together.
 * It knows the test and the answer and nothing of the app. said: what the app does otherwise, or null; hidden: what this test is about and the app does not show
 */
record Judge(String said, List<String> hidden) {
    private static final int STEPS = 20000;                    // so often a new thing gets a name, at most, before it is sure enough that no way fits

    private record Found(List<String> wrong, List<String> hidden) { }

    private record Free(String kind, String thing, String field) { }

    static Judge of(Map<String, Object> test, Map<String, Object> answer) {
        Map<String, Object> given = part(test, "given"), then = part(test, "then");
        Object sent = answer.get("events");
        if (answer.containsKey("crashed")) return said("crashed: " + answer.get("crashed"));
        if (answer.containsKey("wrong")) return said((String) answer.get("wrong"));
        if (answer.containsKey("refused")) {
            String no = refusal(then, texts(answer.get("refused")));
            if (no != null) return said(no);
            List<String> changed = differences(given, Map.of(), answer.containsKey("state") ? part(answer, "state") : given, Map.of()).wrong;
            return said(!changed.isEmpty() ? "refused, and yet " + changed.get(0) : !list(sent).isEmpty() || unseen(sent) ? "refused, and yet something was sent" : null);
        }
        if (then.containsKey("rejected")) return said("accepted, must be refused as " + String.join(" or ", texts(then.get("rejected"))));
        Map<String, Object> state = part(answer, "state");
        List<Judge> tried = new ArrayList<>();                 // the first way, and then the one that fits
        Predicate<Map<String, String>> fits = names -> {
            Judge now = with(given, then, state, sent, names);
            if (tried.isEmpty() || now.said == null) tried.add(now);
            return now.said == null;
        };
        if (texts(then.get("new")).isEmpty()) fits.test(Map.of());
        else new Naming(given, then, state, sent).ways(fits);  // things that the app names itself: try which is which
        Judge last = tried.get(tried.size() - 1);
        return last.said == null ? last : said(last.said);
    }

    private static Judge said(String said) { return new Judge(said, List.of()); }

    private static Judge with(Map<String, Object> given, Map<String, Object> then, Map<String, Object> state, Object sent, Map<String, String> names) {
        Found found = differences(given, then, state, names);
        String events = events(then, sent, names);
        if (found.wrong.isEmpty() && events == null && unseen(sent) && !list(then.get("events")).isEmpty()) found.hidden.add("what is sent");
        if (events != null) found.wrong.add(events);
        return new Judge(found.wrong.isEmpty() ? null : String.join("; ", found.wrong), found.hidden);
    }

    private static String refusal(Map<String, Object> then, List<String> said) {
        if (said.isEmpty()) return "refused without a reason";
        if (!then.containsKey("rejected")) return "refused as " + String.join(", ", said) + ", must be accepted";
        List<String> sure = texts(then.get("rejected")), may = texts(then.get("or_also"));
        return said.stream().filter(r -> !sure.contains(r) && !may.contains(r)).findFirst().map(r -> "refused as " + r + ", must be " + String.join(" or ", new TreeSet<>(sure))).orElse(null);
    }

    private static Found differences(Map<String, Object> given, Map<String, Object> then, Map<String, Object> state, Map<String, String> names) {
        Found out = new Found(new ArrayList<>(), new ArrayList<>());
        Map<String, Map<String, Object>> after = new HashMap<>();
        part(then, "after").forEach((kind, things) -> {
            Map<String, Object> all = new LinkedHashMap<>();
            part(things).forEach((i, rec) -> all.put(names.getOrDefault(i, i), renamed(rec, names)));
            after.put(kind, all);
        });
        Set<String> free = open(then).map(x -> x.kind + " " + names.getOrDefault(x.thing, x.thing) + "." + x.field).collect(Collectors.toSet());
        for (String kind : sorted(given, after, state)) {
            Map<String, Object> was = part(given, kind), must = after.getOrDefault(kind, Map.of()), now = part(state, kind);
            if (unseen(now)) {                                 // the app has no such things at all
                must.forEach((i, rec) -> part(rec).keySet().forEach(f -> out.hidden.add(kind + " " + i + "." + f)));
                continue;
            }
            for (String i : sorted(was, must, now)) {
                if (!now.containsKey(i)) out.wrong.add(kind + " " + i + " is not there");
                else if (!was.containsKey(i) && !must.containsKey(i)) out.wrong.add(kind + " " + i + " should not be made");
                else fields(kind + " " + i + ".", part(was, i), part(must, i), part(now, i), free, out);
            }
        }
        return out;
    }

    private static void fields(String thing, Map<String, Object> was, Map<String, Object> must, Map<String, Object> now, Set<String> free, Found out) {
        for (String f : sorted(was, must, now)) {
            Object v = now.get(f), want = must.containsKey(f) ? must.get(f) : was.get(f);
            if (unseen(v)) {
                if (must.containsKey(f)) out.hidden.add(thing + f);
            } else if (!free.contains(thing + f) && !same(v, want)) {
                out.wrong.add(thing + f + " is " + told(v) + ", must be " + told(want));
            }
        }
    }

    /** null when what was sent is what must be sent, or when nobody can see that */
    private static String events(Map<String, Object> then, Object sent, Map<String, String> names) {
        if (!then.containsKey("events") || unseen(sent)) return null;
        List<Map<String, Object>> left = new ArrayList<>(list(then.get("events")).stream().map(e -> part(renamed(e, names))).toList());
        for (Object e : list(sent)) {
            Map<String, Object> with = part(part(e), "with");
            int k = IntStream.range(0, left.size()).filter(n -> same(left.get(n).get("event"), part(e).get("event"))
                && part(left.get(n), "with").entrySet().stream().allMatch(x -> same(with.get(x.getKey()), x.getValue()))).findFirst().orElse(-1);
            if (k < 0) return "sent " + told(e);
            left.remove(k);
        }
        return left.isEmpty() ? null : "did not send " + told(left.get(0));
    }

    private static Stream<Free> open(Map<String, Object> then) {
        return texts(then.get("open")).stream().map(x -> {
            String[] kind = x.split(" ", 2), thing = kind[1].split("\\.", 2);
            return new Free(kind[0], thing[0], thing[1]);
        });
    }

    // ------------------------------------------------------------ JSON, as Python has it
    @SuppressWarnings("unchecked")
    private static Map<String, Object> part(Object o) { return o instanceof Map<?, ?> ? (Map<String, Object>) o : Map.of(); }

    private static Map<String, Object> part(Map<String, Object> of, String name) { return part(of.get(name)); }

    private static List<?> list(Object o) { return o instanceof List<?> all ? all : List.of(); }

    private static List<String> texts(Object o) { return list(o).stream().map(String.class::cast).toList(); }

    private static Set<String> sorted(Map<?, ?>... those) {
        Set<String> out = new TreeSet<>();
        for (Map<?, ?> m : those) m.keySet().forEach(k -> out.add((String) k));
        return out;
    }

    private static boolean unseen(Object v) { return v instanceof Map<?, ?> m && m.size() == 1 && m.containsKey("unseen"); }

    /** yes is not 1, and a field that is left out is empty */
    private static boolean same(Object a, Object b) { return Objects.equals(a, b); }

    private static Object renamed(Object v, Map<String, String> names) {
        if (v instanceof List<?> l) return l.stream().map(x -> renamed(x, names)).collect(Collectors.toCollection(ArrayList::new));
        if (!(v instanceof Map<?, ?>)) return v;
        Map<String, Object> out = new LinkedHashMap<>();
        part(v).forEach((k, x) -> out.put(k, k.equals("ref") && x instanceof String n ? names.getOrDefault(n, n) : renamed(x, names)));
        return out;
    }

    private static String told(Object v) {
        if (v instanceof Map<?, ?>) return part(v).entrySet().stream().map(e -> quoted(e.getKey()) + ": " + told(e.getValue())).collect(Collectors.joining(", ", "{", "}"));
        if (v instanceof List<?> l) return l.stream().map(x -> told(x)).collect(Collectors.joining(", ", "[", "]"));
        return v instanceof String s ? quoted(s) : String.valueOf(v);
    }

    private static String quoted(String s) {
        StringBuilder out = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            int k = "\"\\\n\r\t\b\f".indexOf(c);
            out.append(k >= 0 ? "\\" + "\"\\nrtbf".charAt(k) : c < ' ' ? String.format("\\u%04x", (int) c) : String.valueOf(c));
        }
        return out.append('"').toString();
    }

    /**
     * What the app may have called the things that it names itself, one way after the other. A thing can only be one of its kind that says the same, and of which the same is
     * sent. First those that fit wholly; when nothing does, one way that is as near as it gets, to tell what is otherwise
     */
    private static final class Naming {
        private record Must(Map<String, Object> event, Set<String> about) { }

        private final Map<String, Object> after;
        private final Map<String, Object> state;
        private final Map<String, String> kind = new LinkedHashMap<>();
        private final List<String> made = new ArrayList<>();
        private final Map<String, List<String>> own = new HashMap<>();
        private final Set<List<String>> free;
        private final List<?> sent;
        private final List<Must> tells = new ArrayList<>();
        private final Set<String> named = new HashSet<>();
        private int steps;

        Naming(Map<String, Object> given, Map<String, Object> then, Map<String, Object> state, Object sent) {
            this.after = part(then, "after");
            this.state = state;
            this.sent = list(sent);
            for (String i : texts(then.get("new"))) kind.put(i, after.keySet().stream().filter(T -> part(after, T).containsKey(i)).findFirst().orElse(null));
            kind.forEach((i, T) -> { if (T == null || !unseen(state.get(T))) made.add(i); });                  // of a kind the app does not keep there is nothing to find
            state.forEach((T, things) -> {
                if (!unseen(things)) own.put(T, part(things).keySet().stream().filter(i -> !part(given, T).containsKey(i) && !part(after, T).containsKey(i)).toList());
            });
            this.free = open(then).map(x -> List.of(x.thing, x.field)).collect(Collectors.toSet());
            if (sent instanceof List<?> || sent == null) for (Object m : list(then.get("events"))) tells.add(new Must(part(m), about(m).filter(made::contains).collect(Collectors.toSet())));
            tells.forEach(t -> named.addAll(t.about));
        }

        private static Stream<String> about(Object v) {
            if (v instanceof List<?> l) return l.stream().flatMap(Naming::about);
            return part(v).entrySet().stream().flatMap(e -> e.getKey().equals("ref") && e.getValue() instanceof String n ? Stream.of(n) : about(e.getValue()));
        }

        private List<String> own(String i) { return own.getOrDefault(kind.get(i), List.of()); }

        /** can the app's o be the test's i, when each other new thing can be one of `may`? */
        private boolean fits(String i, String o, Map<String, List<String>> may) {
            Map<String, Object> want = part(part(after, kind.get(i)), i), rec = part(part(state, kind.get(i)), o);
            return sorted(want, rec).stream().allMatch(f -> free.contains(List.of(i, f)) || unseen(rec.get(f)) || like(want.get(f), rec.get(f), may));
        }

        private static boolean like(Object want, Object has, Map<String, List<String>> may) {
            if (part(want).get("ref") instanceof String n && may.containsKey(n)) return part(want).size() == 1 && part(has).size() == 1 && part(has).get("ref") instanceof String m && may.get(n).contains(m);
            if (want instanceof List<?> a && has instanceof List<?> b) return a.size() == b.size() && IntStream.range(0, a.size()).allMatch(k -> like(a.get(k), b.get(k), may));
            return same(want, has);
        }

        /** is what must be sent of the things in `whole` among what is sent, and as often? */
        private boolean toldOf(Map<String, List<String>> may, Collection<String> whole) {
            List<List<?>> asked = new ArrayList<>();
            for (Must m : tells)
                if (whole.containsAll(m.about))
                    asked.add(sent.stream().filter(e -> same(part(e).get("event"), m.event.get("event"))
                        && part(m.event, "with").entrySet().stream().allMatch(x -> like(x.getValue(), part(part(e), "with").get(x.getKey()), may))).toList());
            return asked.stream().allMatch(there -> there.size() >= Collections.frequency(asked, there));
        }

        /** gives one way after the other, until `done` says that it fits */
        void ways(Predicate<Map<String, String>> done) {
            Map<String, List<String>> may = new HashMap<>();
            made.forEach(i -> may.put(i, own(i)));
            for (boolean again = true; again; ) {              // what one thing can be says what the things that point to it can be
                Map<String, List<String>> less = new HashMap<>();
                made.forEach(i -> less.put(i, may.get(i).stream().filter(o -> fits(i, o, may)).toList()));
                again = !less.equals(may);
                may.putAll(less);
            }
            boolean[] found = {false};
            steps = STEPS;
            if (ways(made, Map.of(), may, true, names -> { found[0] = true; return done.test(names); })) return;
            steps = STEPS;
            if (ways(made, Map.of(), may, false, names -> { found[0] = true; done.test(names); return true; })) return;
            if (!found[0]) done.test(near(may));
        }

        private Map<String, String> near(Map<String, List<String>> may) {
            Map<String, String> got = new LinkedHashMap<>();
            made.stream().sorted(Comparator.comparingInt(i -> may.get(i).isEmpty() ? made.size() + 1 : may.get(i).size())).forEach(i ->       // those that fit somewhere first
                Stream.concat(may.get(i).stream(), own(i).stream()).filter(o -> !got.containsValue(o)).findFirst().ifPresent(o -> got.put(i, o)));
            return got;
        }

        /** true when one of them was it */
        private boolean ways(List<String> left, Map<String, String> got, Map<String, List<String>> may, boolean events, Predicate<Map<String, String>> done) {
            if (left.isEmpty()) return done.test(got);
            String i = Collections.min(left, Comparator.comparing((String x) -> !named.contains(x)).thenComparing(x -> may.get(x).size()));
            for (String o : may.get(i)) {
                if (got.containsValue(o)) continue;
                if (steps-- <= 0) return false;
                Map<String, String> more = new LinkedHashMap<>(got);
                more.put(i, o);
                Map<String, List<String>> now = new HashMap<>(may);
                more.forEach((k, v) -> now.put(k, List.of(v)));
                if (more.entrySet().stream().allMatch(x -> fits(x.getKey(), x.getValue(), now)) && (!events || !named.contains(i) || toldOf(now, more.keySet()))
                    && ways(left.stream().filter(j -> !j.equals(i)).toList(), more, may, events, done)) return true;
            }
            return false;
        }
    }
}
