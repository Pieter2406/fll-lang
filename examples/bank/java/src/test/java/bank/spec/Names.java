// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.lang.reflect.RecordComponent;
import java.util.Locale;
import java.util.Optional;
import bank.kernel.Called;

/** What the spec calls it */
final class Names {
    private Names() { }

    static String snake(String s) { return s.replaceAll("(?<=[a-z0-9])(?=[A-Z])", "_").toLowerCase(Locale.ROOT); }

    static String of(Class<?> t) { return said(t.getAnnotation(Called.class), t.getSimpleName()); }

    static String of(RecordComponent c) { return said(c.getAnnotation(Called.class), c.getName()); }

    static String of(Enum<?> v) {
        try {
            return Optional.ofNullable(v.getDeclaringClass().getField(v.name()).getAnnotation(Called.class)).map(Called::value).orElse(v.name().toLowerCase(Locale.ROOT));
        } catch (NoSuchFieldException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String said(Called called, String name) { return called == null ? snake(name) : called.value(); }
}
