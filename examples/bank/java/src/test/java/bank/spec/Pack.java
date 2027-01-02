// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Stream;
import java.util.zip.GZIPInputStream;

/** The kept tests of one context, with what is known of them: the same as gate.py of FLL says of them */
final class Pack {
    private static final int PATIENCE = 60;                    // seconds for one answer
    private static final String BUG = "bugs/";
    private final Player player;
    private final Map<String, Map<String, Object>> tests = new LinkedHashMap<>();
    private final Map<String, Object> known = new LinkedHashMap<>();
    private final Set<Object> cannot = new HashSet<>(), knows = new HashSet<>();
    private String made;

    Pack(Path folder, Player player) throws IOException {
        this.player = player;
        if (!Files.exists(folder.resolve("kept.json.gz"))) return;
        try (GZIPInputStream file = new GZIPInputStream(Files.newInputStream(folder.resolve("kept.json.gz")))) {
            Map<String, Object> kept = Json.object(Json.read(new String(file.readAllBytes(), StandardCharsets.UTF_8)));
            made = (String) kept.get("file");
            if (kept.get("cannot") instanceof List<?> those) cannot.addAll(those);
            if (kept.get("knows") instanceof List<?> those) knows.addAll(those);
            for (Object t : (List<?>) kept.get("tests")) tests.put(Json.object(t).get("id") + ": " + Json.object(t).get("about"), Json.object(t));
        }
        if (Files.exists(folder.resolve("known.json"))) known.putAll(Json.object(Json.object(Json.read(Files.readString(folder.resolve("known.json")))).get("differences")));
        if (!Files.isDirectory(folder.resolve("bugs"))) return;
        try (Stream<Path> bugs = Files.list(folder.resolve("bugs"))) {
            for (Path p : bugs.filter(p -> p.toString().endsWith(".json")).sorted().toList())
                for (Object t : (List<?>) Json.read(Files.readString(p))) tests.put(BUG + p.getFileName() + " " + tests.size() + ": " + Json.object(t).get("about"), Json.object(t));
        }
    }

    /** The fingerprint of the spec that they were made from */
    String made() { return made; }

    Set<String> names() { return tests.keySet(); }

    /** Why this may not go live, or null */
    String wrong(String name) throws InterruptedException {
        Map<String, Object> test = tests.get(name);
        String command = command(test), why = name.startsWith(BUG) ? "a bug that was mended is back. " : "";
        if (!player.commands().contains(command)) return command + ": the adapter does not know this command any more, so nothing shows that its rules hold";
        Map<String, Object> answer = answer(test);
        if (answer.containsKey("cannot"))
            return why.isEmpty() && cannot.contains(test.get("id")) ? null : command + ": this was tested and cannot be played any more (" + answer.get("cannot") + ")";
        String said = Judge.of(test, answer).said();
        if (said == null || why.isEmpty() && known.containsKey(command + ": " + said)) return null;
        return why + command + ": " + said + "\n  there is: " + Json.write(test.get("given")) + "\n  asked by " + test.get("actor") + ": " + Json.write(test.get("when"));
    }

    /** What the app can do and no rule speaks of, when the adapter tells its doors */
    List<String> unspoken() throws Exception {
        List<String> out = new ArrayList<>();
        Map<String, String> doors = player.doors();
        for (Map.Entry<String, String> d : new TreeMap<>(doors == null ? Map.of() : doors).entrySet()) {
            String to = d.getValue() == null ? "" : d.getValue(), why = Player.why(to);
            List<String> odd = why != null ? List.of() : Player.names(to).stream().filter(n -> !knows.contains(n)).toList();
            if (why == null ? Player.names(to).isEmpty() : why.isEmpty()) out.add(d.getKey() + ": the app can do this, and the spec does not speak of it");
            else if (!odd.isEmpty()) out.add(d.getKey() + ": the adapter says that this is " + String.join(" and ", odd) + ", and the spec has no such command or query");
        }
        return out;
    }

    /** Could at least one test be played? */
    boolean saysSomething() throws InterruptedException {
        for (Map.Entry<String, Map<String, Object>> t : tests.entrySet())
            if (!t.getKey().startsWith(BUG) && player.commands().contains(command(t.getValue())) && !answer(t.getValue()).containsKey("cannot")) return true;
        return false;
    }

    private static String command(Map<String, Object> test) { return (String) Json.object(test.get("when")).get("command"); }

    /** The app never sees what must come out */
    private Map<String, Object> answer(Map<String, Object> test) throws InterruptedException {
        Map<String, Object> shown = new LinkedHashMap<>(test), out = new LinkedHashMap<>();
        shown.keySet().removeAll(Set.of("then", "about", "id", "place"));
        Thread asked = new Thread(() -> {
            Map<String, Object> got = player.answer(shown);
            synchronized (out) { out.putAll(got); }
        }, "a test of the spec");
        asked.setDaemon(true);
        asked.start();
        asked.join(PATIENCE * 1000L);
        synchronized (out) {
            return out.isEmpty() ? Map.of("crashed", "no answer after " + PATIENCE + " seconds") : out;
        }
    }
}
