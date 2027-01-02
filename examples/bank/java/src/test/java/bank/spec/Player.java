// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Supplier;
import java.util.stream.Stream;
import bank.kernel.Command;

/** Plays tests on one context: it makes an adapter for each, and turns whatever happens into an answer */
final class Player {
    private final Map<String, Class<?>> commands = new LinkedHashMap<>();
    private final Class<?> situation;
    private final Supplier<SpecAdapter<?, ?, ?>> adapter;

    Player(Class<?> contract, Class<?> situation, Supplier<SpecAdapter<?, ?, ?>> adapter) {
        for (Class<?> t : contract.getClasses())
            if (t.isRecord() && Command.class.isAssignableFrom(t)) commands.put(Names.of(t), t);
        this.situation = situation;
        this.adapter = adapter;
    }

    Set<String> commands() { return commands.keySet(); }

    /** Speaks with `fll play`: a line of JSON for a line of JSON */
    void run() throws Exception {
        BufferedReader from = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        PrintStream to = new PrintStream(System.out, true, StandardCharsets.UTF_8);
        System.setOut(System.err);                             // what the app writes itself is no answer
        for (String line; (line = from.readLine()) != null; ) {
            Map<String, Object> asked = Json.object(Json.read(line));
            to.print(Json.write(asked.containsKey("hello") ? hello() : answer(Json.object(asked.get("play")))) + "\n");
            to.flush();
        }
    }

    Map<String, Object> hello() throws Exception {
        Map<String, Object> said = new LinkedHashMap<>(Map.of("commands", List.copyOf(commands.keySet()), "reasons", "one"));
        try {
            if (numbers() instanceof Record runs) {
                Map<String, Object> numbers = new LinkedHashMap<>();
                for (var c : runs.getClass().getRecordComponents()) numbers.put(Names.of(c), c.getAccessor().invoke(runs));
                said.put("settings", numbers);
            }
        } catch (Todo e) { }                                   // not filled in yet: `mvn test` says so
        try {
            if (doors() instanceof Map<String, String> doors) {
                Map<String, Object> told = new LinkedHashMap<>();
                doors.forEach((door, to) -> told.put(door, to == null || names(to).isEmpty() || why(to) instanceof String s && s.isEmpty() ? null : why(to) != null ? Map.of("apart", why(to)) : names(to)));
                said.put("doors", told);
            }
        } catch (Todo e) { }
        return said;
    }

    /** All that the app can do; null when the adapter does not tell */
    Map<String, String> doors() throws Exception { return adapter.get().doors(); }

    /** Why this door stands apart, or null when it does not */
    static String why(String to) { return to.strip().startsWith("apart:") ? to.strip().substring(6).strip() : null; }

    static List<String> names(String to) { return Stream.of(to.split(",")).map(String::strip).filter(s -> !s.isEmpty()).toList(); }

    /** What the app runs with; null when nobody can tell: `fll play` and `fll pack` say so */
    Record numbers() throws Exception {
        return adapter.get().runsWith();
    }

    Map<String, Object> answer(Map<String, Object> test) {
        try {
            return adapter.get().play(test, situation, commands.get((String) Json.object(test.get("when")).get("command")));
        } catch (Todo todo) {
            return Map.of("cannot", todo.getMessage());
        } catch (UnsupportedOperationException e) {
            return Map.of("cannot", "the app does not have this yet");
        } catch (Uneven e) {
            return Map.of("wrong", e.getMessage());
        } catch (Exception | StackOverflowError | LinkageError | AssertionError e) {
            return Map.of("crashed", e.getClass().getSimpleName() + ": " + e.getMessage());
        }
    }
}
