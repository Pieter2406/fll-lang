// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.net.URISyntaxException;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The contexts of this app, and the program that plays the tests of one of them */
public final class Contexts {
    /** All that is below this package belongs to the context */
    static final Map<String, String> PACKAGES = table("Accounts", "bank.accounts", "Payments", "bank.payments");
    /** Each context, with those that its spec names under `uses` */
    static final Map<String, List<String>> USES = table("Accounts", List.of(), "Payments", List.of("Accounts"));
    static final Map<String, String> FILES = table("Accounts", "../accounts.fll", "Payments", "../payments.fll");
    /** The fingerprint of the spec that the contract was made from */
    static final Map<String, String> MADE = table("Accounts", "a5c6aaeb6039cfa1c80893e0e329db47b39e4dd4f62621f934854ad613778cb8", "Payments", "8317beff09d91be5bb1d44d6fe8fdae2fb7e00b721f414044abf91a240e0205a");
    /** What plays the tests of a spec on its context */
    /** The numbers of each spec that has some */
    static final Map<String, Record> NUMBERS = table("Accounts", bank.accounts.contract.Accounts.Settings.OF_THE_SPEC, "Payments", bank.payments.contract.Payments.Settings.OF_THE_SPEC);
    static final Map<String, Player> PLAYERS = table("Accounts", new Player(bank.accounts.contract.Accounts.class, AccountsSituation.class, AccountsSpec::new), "Payments", new Player(bank.payments.contract.Payments.class, PaymentsSituation.class, PaymentsSpec::new));

    private Contexts() { }

    public static void main(String[] args) throws Exception {
        Player player = args.length == 1 ? PLAYERS.get(args[0]) : null;
        if (player == null) {
            System.err.println("Name what to play: " + String.join(", ", PLAYERS.keySet()));
            System.exit(2);
        }
        player.run();
    }

    /** The folder of the compiled tests */
    static Path home() {
        try {
            return Path.of(Contexts.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toAbsolutePath();
        } catch (URISyntaxException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Maven hands the tests their classpath in a property of its own */
    static String classpath() { return System.getProperty("surefire.test.class.path", System.getProperty("java.class.path")); }

    @SuppressWarnings("unchecked")
    private static <V> Map<String, V> table(Object... pairs) {
        Map<String, V> out = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) out.put((String) pairs[i], (V) pairs[i + 1]);
        return out;
    }
}
