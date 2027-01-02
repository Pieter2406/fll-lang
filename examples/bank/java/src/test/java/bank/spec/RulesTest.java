// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;
import static org.junit.jupiter.api.DynamicTest.dynamicTest;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;

/** The rules of the specs, held to the code. The tests of each context stand in src/test/packs, made by `fll pack`; each of them is a test here. Nothing but Java is needed */
class RulesTest {
    private static final Map<String, Pack> PACKS = new LinkedHashMap<>();
    private static Path start;

    /** How to start the adapters from a command line: java @that-file Accounts. All that the code needs is in it */
    @BeforeAll
    static void read() throws IOException {
        start = Contexts.home().resolveSibling("spec.args");
        Files.writeString(start, "-cp\n\"" + Contexts.classpath().replace("\\", "\\\\") + "\"\n" + Contexts.class.getName() + "\n");
        for (String context : Contexts.PACKAGES.keySet()) PACKS.put(context, new Pack(folder(context), Contexts.PLAYERS.get(context)));
    }

    private static Path folder(String context) { return Path.of("src", "test", "packs", context); }

    /** One test for each test of a spec. When it fails the spec leads: mend the app. Is the rule itself to change, then first in the spec */
    @TestFactory
    Stream<DynamicTest> isKept() {
        return PACKS.entrySet().stream().flatMap(p -> p.getValue().names().stream().map(name -> dynamicTest(p.getKey() + " " + name, () -> {
            String wrong = p.getValue().wrong(name);
            if (wrong != null) fail(p.getKey() + " " + name + "\n" + wrong);
        })));
    }

    @TestFactory
    Stream<DynamicTest> hasTestsOfThisVersionOfTheSpec() {
        return PACKS.entrySet().stream().map(p -> dynamicTest(p.getKey(), () -> {
            String context = p.getKey(), spec = Contexts.FILES.get(context), how = spec + " -- java @" + start + " " + context;
            assertFalse(p.getValue().names().isEmpty(), () -> "There are no tests of " + context + " yet. Fill in its adapter, and see what it does with: fll play " + how
                + "\nThen keep them: fll pack " + how.replace(" -- ", " " + folder(context) + " -- "));
            assertEquals(Contexts.MADE.get(context), p.getValue().made(), () -> "The contract of " + context + " and its tests are made from two versions of " + spec + ". Make both again: fll java, then fll pack");
            assertTrue(p.getValue().saysSomething(), () -> "Not one test of " + context + " could be played, so they say nothing about the app");
        }));
    }

    /** The tests give the app numbers of their own, so this looks at the ones it really starts with */
    @TestFactory
    Stream<DynamicTest> runsWithTheNumbersOfTheSpec() {
        return Contexts.NUMBERS.entrySet().stream().map(n -> dynamicTest(n.getKey(), () -> {
            Record runs = Contexts.PLAYERS.get(n.getKey()).numbers();
            if (runs != null) assertEquals(n.getValue(), runs);
        }));
    }

    /** A path of the app that no rule speaks of: write a story for it, or say in doors of the spec class why it stands apart */
    @TestFactory
    Stream<DynamicTest> doesNothingThatTheSpecDoesNotSpeakOf() {
        return PACKS.entrySet().stream().map(p -> dynamicTest(p.getKey(), () -> assertEquals(List.of(), p.getValue().unspoken())));
    }

    @Test
    void noContextLooksInsideAnother() throws IOException {
        assertEquals(List.of(), Boundaries.broken("bank", Contexts.PACKAGES, Contexts.USES));
    }
}
