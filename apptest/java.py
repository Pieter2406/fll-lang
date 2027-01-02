#!/usr/bin/env python3
"""The specs of bounded contexts as a Java project: a contract in Java for each, and the tests of its rules under `mvn test`. `fll java`.

  python3 apptest/java.py accounts.fll payments.fll -o FOLDER [--name com.example.bank] [--release 21]
  python3 apptest/java.py accounts.fll payments.fll -o FOLDER --check        is all that was made from the specs still what they say? Writes nothing

It writes, for an app whose package is called bank, under src/main/java/ and src/test/java/:
  bank/accounts/contract/Accounts.java    made from the spec: the actions, the events, the reasons to refuse, a type for every id and every choice, and what another context may read
  bank/accounts/                          for the code: all that is below this package belongs to this context
  bank/kernel/                            the few types that all contexts share
  bank/spec/                              (tests) connects the code to the tests of its spec. AccountsSpec.java is for you to fill in; it compiles and runs at once
  bank/spec/RulesTest.java                `mvn test`: does each context keep its rules, and does none of them look inside another? It needs nothing but Java

Run it again when a spec changed. What says at its top that it was made from the spec is written anew; then the compiler shows where the code no longer fits. What is yours is never
written over. Give all specs each time: a contract names the types of another one. Names and types are made, never behaviour.

Money is a BigDecimal, and a test counts it in cents. A moment is a LocalDateTime and a day a LocalDate. A number is a long, for a spec does not say how large it gets. What may be
empty is an Optional. It asks Java 17 or later and no library but JUnit; the pom.xml is a start, and Gradle finds the same folders.
It ends with 0, with 1 when --check finds something that is no longer so or a spec is not right, and with 2 when it could not do its work.
"""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import kit
from core import ends
from kit import pascal, snake

BY = 'by `fll java`'
MADE = f'Made from {{}} {BY}. Do not change it here: change the spec, and run that again.'
WORD = {'money': 'BigDecimal', 'date': 'LocalDate', 'moment': 'LocalDateTime'}
BOXED = {'long': 'Long', 'boolean': 'Boolean'}
IMPORTS = {'BigDecimal': 'java.math.BigDecimal', 'LocalDate': 'java.time.LocalDate', 'LocalDateTime': 'java.time.LocalDateTime', 'Optional': 'java.util.Optional', 'List': 'java.util.List', 'Set': 'java.util.Set'}
# what a type of a contract may not be called: it would stand before the one that the contract itself needs
TAKEN = {'Id', 'PersonId', 'Period', 'Command', 'Event', 'Reason', 'Called', 'Refused', 'String', 'Long', 'Boolean', 'Object', 'Override', 'Record', 'Enum', 'Settings', *IMPORTS}
# what a name in Java may not be; the second line is of records only
WORDS = set('''abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int
  interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while true false null'''.split())
OF_RECORDS = {'clone', 'finalize', 'getClass', 'hashCode', 'notify', 'notifyAll', 'toString', 'wait'}
JUNIT, SUREFIRE, COMPILER = '6.1.3', '3.6.1', '3.15.0'


def camel(s):
    p = pascal(s)
    out = p[:1].lower() + p[1:]
    return out + '_' * (out in WORDS | OF_RECORDS)


def called(name, java):
    """the label that says how the spec writes it, when the name in Java does not tell that"""
    return '' if snake(java) == name else f'@Called("{name}") '


def package(context):
    return '.'.join(p + '_' * (p in WORDS) for p in context.lower().split('.'))


def doc(text, pad='    '):
    safe = ' '.join(text.split())
    for a, b in (('&', '&amp;'), ('<', '&lt;'), ('>', '&gt;'), ('@', '&#64;'), ('\\', '&#92;'), ('*/', '*&#47;')):
        safe = safe.replace(a, b)
    return f'{pad}/** {safe} */\n'


class Writer:
    """the Java of one context"""
    def __init__(self, c, app, all):
        self.c, self.app, self.all, self.short, self.package = c, app, all, pascal(c.name), f'{app}.{package(c.name)}'
        self.enums = c.choices()
        self.types = {('enum', *of): pascal(of[0]) + pascal(of[1]) for of in self.enums} | {('id', T): T + 'Id' for T in c.things if T not in c.people}
        used = TAKEN | set(self.types.values()) | {n for T in c.published for n in (T + 'View', 'Read' + T)} | {self.short} | {pascal(u) for u in c.uses}
        for kind, those in (('command', c.commands), ('event', c.events)):
            for n in those:
                name = pascal(n)
                if name in used or kind == 'event' and n in c.commands:
                    name += kind.capitalize()
                while name in used:
                    name += '_'
                used.add(name)
                self.types[kind, n] = name

    def home(self, T):
        """the context whose contract has the types of this kind of thing"""
        if T in self.c.things:
            return self.c.name
        return self.c.taken[T][0] if T in self.c.taken else next((u for u in sorted(self.c.uses & set(self.all)) if T in self.all[u].things), self.c.name)

    def type(self, ft, outside):
        """outside: in another file than the contract itself"""
        if ft['k'] == 'ref' and ft['T'] in self.c.people:
            out = 'PersonId'
        elif ft['k'] in ('ref', 'enum'):
            T = ft['T'] if ft['k'] == 'ref' else ft['of'][0]
            home = self.c.name if ft['k'] == 'enum' and tuple(ft['of']) in self.enums else self.home(T)
            out = f'{pascal(home)}.' * (outside or home != self.c.name) + (T + 'Id' if ft['k'] == 'ref' else pascal(T) + pascal(ft['of'][1]))
        else:
            out = {'bool': 'boolean', 'text': 'String', 'period': 'Period'}.get(ft['k']) or WORD.get(ft.get('word'), 'long')
        return f'Optional<{BOXED.get(out, out)}>' if ft.get('opt') else out

    def parts(self, fields, outside=False):
        return ', '.join(f'{called(f, camel(f))}{self.type(ft, outside)} {camel(f)}' for f, ft in fields.items())

    def label(self, kind, n):
        return ('    ' + called(n, self.types[kind, n]).strip() + '\n') * bool(called(n, self.types[kind, n]))

    def contract(self):
        c, out = self.c, []
        for T, (what, _) in c.things.items():
            if T not in c.people:
                out.append(f'{doc(what)}    public record {T}Id(String value) implements Id {{ @Override public String toString() {{ return value; }} }}\n')
        for of, vals in self.enums.items():
            out.append(f'    public enum {self.types["enum", *of]} {{ {choices(vals)} }}\n')
        k = f'{self.app}.kernel.'
        every = sorted({r for why in c.reasons.values() for r in why})
        out.append(f'\n    /** Why {c.name} may refuse something */\n    public enum Reason implements {k}Reason {{ {choices(every)} }}\n')
        if c.numbers:
            out.append(f'\n    /** The numbers that {c.name} runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331 */\n'
                       f'    public record Settings({", ".join(called(n, camel(n)) + "long " + camel(n) for n in c.numbers)}) {{\n'
                       f'        /** What the spec says now. Code that takes its numbers from here never has another one */\n'
                       f'        public static final Settings OF_THE_SPEC = new Settings({", ".join(f"{v}L" for v, _ in c.numbers.values())});\n    }}\n')
        for kind, those, what in (('Command', c.commands, 'All that can be asked'), ('Event', c.events, 'All that can happen')):
            out.append(f'\n    /** {what}{" of" if kind == "Command" else " in"} {c.name}. A switch over it needs no default: a new one in the spec does not compile until the code knows it */\n'
                       f'    public {"sealed " * bool(those)}interface {kind} extends {k}{kind} {{ }}\n')
        for cmd, fields in c.commands.items():
            why = ', '.join(constant(r) + f' ({", ".join(rules)})' * bool(rules) for r, rules in c.reasons[cmd].items())
            out.append('\n' + (doc('May be refused: ' + why) if why else '') + f'{self.label("command", cmd)}    public record {self.types["command", cmd]}({self.parts(fields)}) implements Command {{ }}\n')
        for e, fields in c.events.items():
            out.append(f'\n{self.label("event", e)}    public record {self.types["event", e]}({self.parts(fields)}) implements Event {{ }}\n')
        for T, fields in c.published.items():
            out.append(f'\n    /** All that another context may know of {T} */\n    public record {T}View({self.parts(fields)}) {{ }}\n'
                       f'\n    public interface Read{T} {{ Optional<{T}View> find({T}Id id); }}\n')
        text = f'/** What {c.name} says to who uses it: names and types, no behaviour */\npublic final class {self.short} {{\n    private {self.short}() {{ }}\n\n{"".join(out)}}}\n'
        return f'// {MADE.format(os.path.basename(c.path))}\npackage {self.package}.contract;\n\n{self.imports(text, c.uses)}{text}'

    def imports(self, text, contexts):
        """only what this text names"""
        kernel = {n: f'{self.app}.kernel.{n}' for n in ('Called', 'Id', 'Period', 'PersonId')}
        those = {**IMPORTS, **kernel, **{pascal(u): f'{self.app}.{package(u)}.contract.{pascal(u)}' for u in set(contexts) & set(self.all)}}
        return ''.join(f'import {p};\n' for n, p in sorted(those.items(), key=lambda x: x[1]) if re.search(rf'(?<![\w.]){n}\b', re.sub(r'/\*\*.*?\*/|"[^"]*"', '', text))) + '\n'

    # ------------------------------------------------------------ what its tests need
    def situation(self):
        s, rows, lists = self.c.s, [], []
        for T, fields in self.c.kinds().items():
            own = '' if T in self.c.things else f', of which {self.c.name} only knows this'
            name = 'id' if 'id' not in map(camel, fields) else 'nameOfIt'
            id = self.type({'k': 'ref', 'T': T}, True)
            rows.append(f'    /** One {T}{own} */\n    public record {T}Row(@Called("the name of the thing") {id} {name}{", " * bool(fields)}{self.parts(fields, True)}) {{ }}\n\n')
            lists.append(f'@Called("{T}") List<{T}Row> {camel(T)}Rows')
        more = ['        /** Let the app believe that it is this time */\n        @Called("now") LocalDateTime now', '        @Called("actor") PersonId actor']
        for n in s.settings:
            what = 'in minutes after midnight' if s.settings[n].get('clock') else 'the number as the spec has it: of money that is cents'
            more.append(f'        /** A setting, {what} */\n        @Called("settings {n}") long {self.setting(n)}')
        more += [f'        /** Who is in this list */\n        @Called("lists {n}") Set<PersonId> {self.setting(n)}' for n in sorted(s.list_settings)]
        text = (f'/** What is there, in a test of {self.c.name} */\npublic record {self.short}Situation(\n        @Called("given") {self.short}Situation.Things there,\n' + ',\n'.join(more) + ') {\n\n'
                + ''.join(rows) + f'    /** All that {self.c.name} holds */\n    public record Things({", ".join(lists)}) {{ }}\n}}\n')
        return f'// {MADE.format(os.path.basename(self.c.path))}\npackage {self.app}.spec;\n\n{self.imports(text, [*self.c.uses, self.c.name])}{text}'

    @staticmethod
    def setting(n):
        return camel(n) + '_' * (camel(n) in ('there', 'now', 'actor'))

    def adapter(self):
        """the part to fill in"""
        functions = [n for n, f in self.c.s.funcs.items() if f['how'] == 'gives']
        asks = f'\n    // The spec leaves this to the app: {", ".join(functions)}. Let the app get answer(….class, "{functions[0]}", …) for it in a test' if functions else ''
        rows = [f'{camel(T)}Rows' for T in self.c.kinds()]
        short = self.short
        runs = f'''
    @Override
    protected Record runsWith() {{
        // the numbers that the app itself starts with, not those of a test: return new {short}.Settings(…). A test never shows that one of them is wrong
        throw new Todo("{short}Spec.runsWith");
    }}
''' if self.c.numbers else ''
        return f'''// Connects {self.c.name} to the tests of its spec. This file is yours: `fll java` made the start of it and never writes over it.
// Fill in the three methods and run mvn test: it says how to play the tests, and how to keep them.
// What the spec says is in the types: when it changes, this no longer compiles where it no longer fits.
// Override doors as well, with the routes of the app, and a path that no rule speaks of is named.
package {self.app}.spec;

import java.util.function.Consumer;
import {self.package}.contract.{short};
import {self.app}.kernel.Event;
import {self.app}.kernel.PersonId;

public final class {short}Spec extends SpecAdapter<{short}Situation, {short}Situation.Things, {short}.Command> {{{asks}
    @Override
    protected void lay({short}Situation s, Consumer<Event> publish) {{
        // a new, empty {self.c.name} for one test, with in it: {", ".join(f"s.there().{r}()" for r in rows)}
        throw new Todo("{short}Spec.lay");
    }}

    @Override
    protected void act({short}.Command command, PersonId actor) {{
        // hand the command to {self.c.name}, as its front door does. When it says no: throw new Refused({short}.Reason.…), or name your own exceptions in reason
        throw new Todo("{short}Spec.act");
    }}

    @Override
    protected {short}Situation.Things holds() {{
        // return new {short}Situation.Things({", ".join(rows)});
        throw new Todo("{short}Spec.holds");
    }}
{runs}}}
'''


def constant(v):
    out = re.sub(r'\W+', '_', v).upper()
    return '_' * (out[:1].isdigit() or not out.strip('_')) + out


def choices(vals):
    return ', '.join(('' if constant(v).lower() == v else f'@Called("{v}") ') + constant(v) for v in vals)


def pom(app, release):
    *group, name = app.split('.')
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>{".".join(group) or name}</groupId>
  <artifactId>{name}</artifactId>
  <version>0.1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>{release}</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>{JUNIT}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>{COMPILER}</version>
      </plugin>
      <plugin>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>{SUREFIRE}</version>
      </plugin>
    </plugins>
  </build>
</project>
'''


def templates(part, app):
    """{name: text} of the Java that is the same for every app"""
    out = {}
    for p in sorted(glob.glob(os.path.join(HERE, 'java', part, '*.java'))):
        with open(p, encoding='utf-8') as f:
            out[os.path.basename(p)] = f'// {MADE.format("the specs")}\n' + f.read().replace('@APP@', app)
    return out


def files(contracts, app, release, folder):
    """({path: text} that is made anew each time, {path: text} that is only there as a start)"""
    all = {c.name: c for c in contracts}
    at = lambda *p: os.path.join(folder, 'src', *p)
    main, test = at('main', 'java', *app.split('.')), at('test', 'java', *app.split('.'), 'spec')
    made = {os.path.join(main, 'kernel', n): t for n, t in templates('kernel', app).items()} | {os.path.join(test, n): t for n, t in templates('spec', app).items()}
    made[os.path.join(test, 'Contexts.java')] = contexts(contracts, app, folder)
    own = {os.path.join(folder, 'pom.xml'): pom(app, release)}
    for c in contracts:
        w = Writer(c, app, all)
        made[os.path.join(main, *package(c.name).split('.'), 'contract', f'{w.short}.java')] = w.contract()
        made[os.path.join(test, f'{w.short}Situation.java')] = w.situation()
        own[os.path.join(test, f'{w.short}Spec.java')] = w.adapter()
    own[os.path.join(folder, '.gitignore')] = 'target/\n'
    return made, own


def contexts(contracts, app, folder):
    """which contexts there are: the program of the adapters, and what its checks look at"""
    names = {c.name for c in contracts}
    table = lambda how, of=contracts: 'table(' + ', '.join(f'"{c.name}", {how(c)}' for c in of) + ')'
    rel = lambda c: os.path.relpath(c.path, folder).replace(os.sep, '/')
    return f'''// {MADE.format("the specs")}
package {app}.spec;

import java.net.URISyntaxException;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The contexts of this app, and the program that plays the tests of one of them */
public final class Contexts {{
    /** All that is below this package belongs to the context */
    static final Map<String, String> PACKAGES = {table(lambda c: f'"{app}.{package(c.name)}"')};
    /** Each context, with those that its spec names under `uses` */
    static final Map<String, List<String>> USES = {table(lambda c: 'List.of(' + ', '.join(f'"{u}"' for u in sorted(c.uses & names)) + ')')};
    static final Map<String, String> FILES = {table(lambda c: f'"{rel(c)}"')};
    /** The fingerprint of the spec that the contract was made from */
    static final Map<String, String> MADE = {table(lambda c: f'"{c.mark}"')};
    /** What plays the tests of a spec on its context */
    /** The numbers of each spec that has some */
    static final Map<String, Record> NUMBERS = {table(lambda c: f'{app}.{package(c.name)}.contract.{pascal(c.name)}.Settings.OF_THE_SPEC', [c for c in contracts if c.numbers])};
    static final Map<String, Player> PLAYERS = {table(lambda c: f'new Player({app}.{package(c.name)}.contract.{pascal(c.name)}.class, {pascal(c.name)}Situation.class, {pascal(c.name)}Spec::new)')};

    private Contexts() {{ }}

    public static void main(String[] args) throws Exception {{
        Player player = args.length == 1 ? PLAYERS.get(args[0]) : null;
        if (player == null) {{
            System.err.println("Name what to play: " + String.join(", ", PLAYERS.keySet()));
            System.exit(2);
        }}
        player.run();
    }}

    /** The folder of the compiled tests */
    static Path home() {{
        try {{
            return Path.of(Contexts.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toAbsolutePath();
        }} catch (URISyntaxException e) {{
            throw new IllegalStateException(e);
        }}
    }}

    /** Maven hands the tests their classpath in a property of its own */
    static String classpath() {{ return System.getProperty("surefire.test.class.path", System.getProperty("java.class.path")); }}

    @SuppressWarnings("unchecked")
    private static <V> Map<String, V> table(Object... pairs) {{
        Map<String, V> out = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) out.put((String) pairs[i], (V) pairs[i + 1]);
        return out;
    }}
}}
'''


def name_of(folder, given):
    """the package of the app: as said, as it was before, or as its folder"""
    there = []
    for p in glob.glob(os.path.join(folder, 'src', 'main', 'java', '**', 'kernel', 'Called.java'), recursive=True):
        if BY in (text := kit.read(p))[:300]:
            there.append(re.search(r'(?m)^package (\S+)\.kernel;', text)[1])
    if given and there and given not in there:
        ends.cannot(f'{folder} holds {there[0]} already, and not {given}')
    name = given or (there[0] if there else re.sub(r'\W+', '', os.path.basename(os.path.abspath(folder)).lower()))
    if not re.fullmatch(r'[a-z_]\w*(\.[a-z_]\w*)*', name, re.A) or WORDS & set(name.split('.')):
        ends.cannot(f'--name {name}: that is no package in Java, such as com.example.bank')
    return name


def main(args):
    take = lambda o: kit.take(args, o)
    folder, name, release = take('-o'), take('--name'), take('--release') or '21'
    specs, check = kit.asked(args, folder, __doc__)
    if not release.isdigit() or int(release) < 17:
        ends.cannot(f'--release {release}: it asks Java 17 or later')
    contracts = kit.contracts(specs, 'contexts that use each other in a round cannot change or be released one by one')
    if ours := [c for c in contracts if package(c.name).split('.')[0] in ('kernel', 'spec')]:
        ends.cannot(f'{ours[0].path}: a context named {ours[0].name} would stand where the types that all share or the tests stand')
    app = name_of(folder, name)
    made, own = files(contracts, app, release, folder)
    if check:
        return kit.check(made, f'fll java {" ".join(specs)} -o {folder}', BY)
    told(contracts, app, folder, *kit.write(made, own, BY), own)
    return 0


def told(contracts, app, folder, new, start, own):
    kit.said(contracts, app, folder, new, start, own)
    pom = os.path.join(folder, 'pom.xml')
    if todo := [p for p in start if p.endswith('Spec.java')]:
        print(f'\nIt builds already. Write the code of {contracts[0].name} in {os.path.join(folder, "src", "main", "java", *app.split("."), *package(contracts[0].name).split("."))}, and connect it to its tests in:\n'
              + '\n'.join(f'  {p}' for p in todo) + f'\n\n  mvn -f {pom} test        says how to play the tests and how to keep them')
    elif new:
        print(f'\nNow build: where the code no longer fits the specs, the compiler says so. mvn -f {pom} test says which tests to make again')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
