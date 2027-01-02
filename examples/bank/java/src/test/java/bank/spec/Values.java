// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import bank.kernel.Event;
import bank.kernel.Id;
import bank.kernel.Period;
import bank.kernel.PersonId;

/** The values of a test in the types of the contract, and back. A test counts money in cents, a moment in minutes and a day in days since 1970 */
final class Values {
    static final String ID_OF_ROW = "the name of the thing";
    private static final LocalDateTime BEGIN = LocalDate.EPOCH.atStartOfDay();

    private Values() { }

    static Object read(Object n, Type type) {
        if (type instanceof ParameterizedType p) return n == null ? Optional.empty() : Optional.of(read(n, p.getActualTypeArguments()[0]));
        Class<?> t = (Class<?>) type;
        if (n == null) return null;
        if (t == Period.class) return new Period(moment(Json.object(n).get("start")), moment(Json.object(n).get("end")));
        if (Id.class.isAssignableFrom(t)) return made(t, Json.object(n).get("ref"));
        if (t == BigDecimal.class) return BigDecimal.valueOf((Long) n, 2);
        if (t == LocalDateTime.class) return moment(n);
        if (t == LocalDate.class) return LocalDate.ofEpochDay((Long) n);
        if (t.isEnum()) return Arrays.stream(t.getEnumConstants()).filter(v -> Names.of((Enum<?>) v).equals(n)).findFirst().orElseThrow();
        if (!t.isRecord()) return n;
        Map<String, Object> parts = Json.object(n);
        return made(t, Arrays.stream(t.getRecordComponents()).map(c -> read(parts.get(Names.of(c)), c.getGenericType())).toArray());
    }

    private static LocalDateTime moment(Object n) { return BEGIN.plusMinutes((Long) n); }

    static Object tell(Object v) {
        if (v instanceof Optional<?> o) return tell(o.orElse(null));
        if (v instanceof Enum<?> e) return Names.of(e);
        if (v instanceof Id id) return Map.of("ref", id.value());
        if (v instanceof BigDecimal d) return whole(d);
        if (v instanceof LocalDate d) return d.toEpochDay();
        if (v instanceof LocalDateTime t) return minutes(t);
        if (!(v instanceof Record)) return v;
        Map<String, Object> out = new LinkedHashMap<>();
        for (RecordComponent c : v.getClass().getRecordComponents()) out.put(Names.of(c), tell(part(v, c)));
        return out;
    }

    private static long whole(BigDecimal d) {
        try {
            return d.movePointRight(2).longValueExact();
        } catch (ArithmeticException e) {
            throw new Uneven(d.toPlainString() + " is no whole number of cents");
        }
    }

    private static long minutes(LocalDateTime t) {
        if (!t.equals(t.truncatedTo(ChronoUnit.MINUTES))) throw new Uneven(t + " is no whole minute");
        return ChronoUnit.MINUTES.between(BEGIN, t);
    }

    static Map<String, Object> told(Event e) {
        Map<String, Object> out = new LinkedHashMap<>();       // in this order, for what is known of a difference is kept in words
        out.put("event", Names.of(e.getClass()));
        out.put("with", tell(e));
        return out;
    }

    private static Object made(Class<?> record, Object... parts) {
        try {
            return record.getDeclaredConstructor(Arrays.stream(record.getRecordComponents()).map(RecordComponent::getType).toArray(Class<?>[]::new)).newInstance(parts);
        } catch (InvocationTargetException e) {
            throw e.getCause() instanceof RuntimeException own ? own : new IllegalStateException(e.getCause());
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    private static Object part(Object of, RecordComponent c) {
        try {
            return c.getAccessor().invoke(of);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    static Object situation(Map<String, Object> test, Class<?> type) {
        return made(type, Arrays.stream(type.getRecordComponents()).map(c -> {
            String[] called = Names.of(c).split(" ");
            Object all = test.get(called[0]), v = called.length == 1 ? all : Json.object(all).get(called[1]);
            return switch (called[0]) {
                case "given" -> things(Json.object(v), c.getType());
                case "actor" -> new PersonId((String) v);
                case "lists" -> people(v);
                default -> v == null && c.getType() == long.class ? Long.valueOf(0) : read(v, c.getType());
            };
        }).toArray());
    }

    private static Set<PersonId> people(Object names) {
        Set<PersonId> out = new HashSet<>();
        if (names instanceof List<?> all) all.forEach(x -> out.add(new PersonId((String) x)));
        return out;
    }

    private static Class<?> row(RecordComponent list) { return (Class<?>) ((ParameterizedType) list.getGenericType()).getActualTypeArguments()[0]; }

    private static Object things(Map<String, Object> given, Class<?> type) {
        return made(type, Arrays.stream(type.getRecordComponents()).map(list -> {
            List<Object> rows = new ArrayList<>();
            Json.object(given.get(Names.of(list))).forEach((name, fields) -> {
                Map<String, Object> all = new LinkedHashMap<>(Json.object(fields));
                all.put(ID_OF_ROW, Map.of("ref", name));
                rows.add(read(all, row(list)));
            });
            return rows;
        }).toArray());
    }

    static Map<String, Object> state(Record things, Set<String> notKept) {
        Object unseen = Map.of("unseen", "the app does not keep this");
        Map<String, Object> state = new LinkedHashMap<>();
        for (RecordComponent list : things.getClass().getRecordComponents()) {
            String kind = Names.of(list);
            Map<String, Object> all = new LinkedHashMap<>();
            if (!notKept.contains(kind))
                for (Object it : (List<?>) part(things, list)) {
                    Map<String, Object> told = Json.object(tell(it));
                    for (RecordComponent c : it.getClass().getRecordComponents()) if (notKept.contains(kind + "." + c.getName())) told.put(Names.of(c), unseen);
                    String name = (String) Json.object(told.remove(ID_OF_ROW)).get("ref");
                    if (all.put(name, told) != null) throw new IllegalStateException("the app holds two of " + kind + " " + name);
                }
            state.put(kind, notKept.contains(kind) ? unseen : all);
        }
        return state;
    }
}
