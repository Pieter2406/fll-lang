// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

import java.io.File;
import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.jar.JarFile;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.spi.ToolProvider;

/**
 * Each bounded context is a package, with all that is below it. It may use its own code, the kernel, and the contracts of the contexts that its spec names under `uses`.
 * The jdeps of the JDK reads that from the compiled code, so it does not matter whether the contexts stand in one module or in several
 */
final class Boundaries {
    private static final Pattern USE = Pattern.compile("(?m)^\\s+(\\S+)\\s+-> (\\S+)");

    private Boundaries() { }

    /** What does not keep to it, in words. packages: each context with its package; uses: with those that its spec names */
    static List<String> broken(String app, Map<String, String> packages, Map<String, List<String>> uses) throws IOException {
        Set<String> wrong = new TreeSet<>(), found = new HashSet<>();
        Matcher m = USE.matcher(jdeps(app));
        while (m.find()) {
            String from = outer(m.group(1)), to = outer(m.group(2)), context = whose(from, packages), other = whose(to, packages);
            if (context == null || in(from, packages.get(context) + ".contract")) continue;
            found.add(context);
            if (other == null || other.equals(context)) continue;
            String contract = packages.get(other) + ".contract";
            if (!in(to, contract)) wrong.add(from + " uses " + to + ": of another context it may only use the contract, " + contract);
            else if (!uses.get(context).contains(other)) wrong.add(from + " uses " + to + ", and the spec of " + context + " does not say that it uses " + other);
        }
        List<String> out = new ArrayList<>(wrong);
        packages.forEach((context, p) -> { if (!found.contains(context)) out.add("there is no code in " + p + ", so nothing is known of " + context); });
        return out;
    }

    private static String outer(String name) { return name.replaceAll("\\$.*", ""); }

    private static boolean in(String name, String of) { return name.startsWith(of + "."); }

    private static String whose(String name, Map<String, String> packages) {
        return packages.entrySet().stream().filter(p -> in(name, p.getValue())).max(Comparator.comparingInt(p -> p.getValue().length())).map(Map.Entry::getKey).orElse(null);
    }

    /** every class of the app with every class that it uses; the tests are not looked at */
    private static String jdeps(String app) throws IOException {
        String folder = app.replace('.', '/') + "/";
        List<String> asked = new ArrayList<>(List.of("-v", "-filter:none", "--multi-release", "base", "--ignore-missing-deps"));
        int options = asked.size();
        for (String entry : Contexts.classpath().split(File.pathSeparator)) {
            Path p = Path.of(entry);
            if (Files.isDirectory(p) ? Files.isDirectory(p.resolve(folder)) && !p.toAbsolutePath().equals(Contexts.home()) : entry.endsWith(".jar") && holds(p, folder)) asked.add(entry);
        }
        if (asked.size() == options) return "";
        StringWriter out = new StringWriter(), err = new StringWriter();
        ToolProvider tool = ToolProvider.findFirst("jdeps").orElseThrow(() -> new IllegalStateException("The boundaries are read with jdeps, which a JDK has and a JRE has not"));
        if (tool.run(new PrintWriter(out), new PrintWriter(err), asked.toArray(String[]::new)) != 0) throw new IllegalStateException("jdeps: " + out + err);
        return out.toString();
    }

    private static boolean holds(Path jar, String folder) throws IOException {
        if (!Files.exists(jar)) return false;
        try (JarFile f = new JarFile(jar.toFile())) {
            return f.stream().anyMatch(e -> e.getName().startsWith(folder));
        }
    }
}
