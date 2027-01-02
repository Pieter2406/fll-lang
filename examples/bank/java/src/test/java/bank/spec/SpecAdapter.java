// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.function.Consumer;
import bank.kernel.Command;
import bank.kernel.Event;
import bank.kernel.PersonId;
import bank.kernel.Refused;

/**
 * Connects one bounded context to the tests of its spec. Each test gets a new one. What the app holds and how it is asked differs per app: that is what you fill in.
 * S is what is there before, T the things in it, C the actions of this context
 */
public abstract class SpecAdapter<S extends Record, T extends Record, C extends Command> {
    private Map<String, Object> functions = Map.of();

    /** Put in the app what is there before, and nothing else. What the app sends goes to publish */
    protected abstract void lay(S situation, Consumer<Event> publish) throws Exception;

    /** Let the app's own code do it. Never compute an answer here: then you test this file and not the app */
    protected abstract void act(C command, PersonId actor) throws Exception;

    /** All that the app holds now, in the same form */
    protected abstract T holds() throws Exception;

    /** The reason of the spec behind an exception of the app; empty when this is no refusal but a crash. Name your own exceptions here */
    protected Optional<String> reason(Exception e) {
        if (e instanceof Refused no) return Optional.of(Names.of((Enum<?>) no.reason()));
        return e instanceof SecurityException ? Optional.of("forbidden") : Optional.empty();
    }

    /** What the app does not keep: "Entry" for a kind of thing, "Account.overdraft" for a field. A test does not count as proof of it then */
    protected Set<String> notKept() { return Set.of(); }

    /**
     * The numbers that the app itself starts with, as the Settings of the contract. A test gives the app numbers of its own, so only this shows that one of them is wrong.
     * null when nobody can tell
     */
    protected Record runsWith() throws Exception { return null; }

    /**
     * All that the app can do, by its own name, such as "POST /claims/{id}/pay", and which action or query of the spec that is: "pay", or "pay, claim" when it is more than one.
     * "apart: why" for what has no rule on purpose, "" for what nobody knows. Take the names from the app itself, such as its routes: then a new one is seen. null: the adapter does not tell
     */
    protected Map<String, String> doors() throws Exception { return null; }

    /** What a function that the spec leaves to the app gives in this test */
    protected <A> A answer(Class<A> type, String function, Object... about) {
        if (!functions.containsKey(function)) throw new Todo("the function " + function);
        Object said = functions.get(function);
        if (said instanceof Map<?, ?> o && o.containsKey("else")) {
            List<Object> asked = Arrays.stream(about).map(Values::tell).toList();
            said = o.get("else");
            if (o.get("answers") instanceof List<?> rows)
                for (Object row : rows)
                    if (((List<?>) row).get(0).equals(asked)) said = ((List<?>) row).get(1);
        }
        return type.cast(Values.read(said, type));
    }

    /** Ready for one test: what it holds and sends stays with this adapter */
    Map<String, Object> play(Map<String, Object> test, Class<?> situation, Type command) throws Exception {
        functions = Json.object(test.get("functions"));
        List<Object> events = new ArrayList<>();
        @SuppressWarnings("unchecked") S before = (S) Values.situation(test, situation);
        lay(before, e -> events.add(Values.told(e)));
        events.clear();                                        // what laying things down sent is not what the action sends
        Map<String, Object> answer = new LinkedHashMap<>();
        @SuppressWarnings("unchecked") C asked = (C) Values.read(Json.object(test.get("when")).get("inputs"), command);
        try {
            act(asked, new PersonId((String) test.get("actor")));
        } catch (Todo | UnsupportedOperationException e) {
            throw e;
        } catch (Exception e) {
            answer.put("refused", List.of(reason(e).orElseThrow(() -> e)));
        }
        answer.put("state", Values.state(holds(), notKept()));
        answer.put("events", events);
        return answer;
    }
}
