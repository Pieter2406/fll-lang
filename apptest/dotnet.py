#!/usr/bin/env python3
"""The specs of bounded contexts as a .NET solution: a contract in C# for each, and the tests of its rules under `dotnet test`. `fll dotnet`.

  python3 apptest/dotnet.py accounts.fll payments.fll -o FOLDER [--name Bank] [--framework net10.0]
  python3 apptest/dotnet.py accounts.fll payments.fll -o FOLDER --check        is all that was made from the specs still what they say? Writes nothing

It writes, for an app that is called Bank:
  src/Accounts.Contracts/    made from the spec: the actions, the events, the reasons to refuse, a type for every id and every choice, and what another context may read
  src/Accounts/              an empty project, for the code. It knows its own contract, and those of the contexts that its spec names under `uses`
  src/Kernel/                the few types that all contexts share
  tests/Spec/                connects the code to the tests of its spec. Accounts/AccountsSpec.cs is for you to fill in; it compiles and runs at once
  tests/Rules/               `dotnet test`: does each context keep its rules, and does none of them look inside another? It needs nothing but .NET

Run it again when a spec changed. What ends in .g.cs, .g.props, and the contracts are written anew; then the compiler shows where the code no longer fits. What is yours is never
written over. Give all specs each time: a contract names the types of another one. Names and types are made, never behaviour.

Money is a decimal, and a test counts it in cents. A moment is a DateTime without a zone and a day a DateOnly. A number is a long, for a spec does not say how large it gets.
It ends with 0, with 1 when --check finds something that is no longer so or a spec is not right, and with 2 when it could not do its work.
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import kit
from core import ends
from kit import pascal, snake

MADE = 'Made from {} by `fll dotnet`. Do not change it here: change the spec, and run that again.'
WORD = {'money': 'decimal', 'date': 'DateOnly', 'moment': 'DateTime'}
# what a type of a contract may not be called: it would stand before the one that the contract itself needs
TAKEN = {'IId', 'PersonId', 'Period', 'ICommand', 'IEvent', 'Called', 'CalledAttribute', 'Refused', 'DateTime', 'DateOnly', 'Task'}
USING = 'using System;\nusing System.Collections.Generic;\nusing System.Threading.Tasks;\n'
PACKAGES = {'Microsoft.NET.Test.Sdk': '18.0.1', 'xunit': '2.9.3', 'xunit.runner.visualstudio': '3.1.5'}


def called(name, cs):
    """the label that says how the spec writes it, when the name in C# does not tell that"""
    return '' if snake(cs) == name else f'[Called("{name}")] '


def doc(text, pad=''):
    safe = ' '.join(text.split()).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return f'{pad}/// <summary>{safe}</summary>\n'


class Writer:
    """the C# of one context"""
    def __init__(self, c, app, all):
        self.c, self.app, self.all, self.short = c, app, all, pascal(c.name)
        self.space = f'{app}.{c.name}.Contracts'
        self.enums = c.choices()
        self.types = {('enum', *of): pascal(of[0]) + pascal(of[1]) for of in self.enums}
        self.types |= {('id', T): T + 'Id' for T in c.things if T not in c.people} | {('reason',): self.short + 'Reason', ('settings',): self.short + 'Settings'}
        used = TAKEN | set(self.types.values()) | {n for T in c.published for n in (T + 'View', 'IRead' + T)}
        for kind, those in (('command', c.commands), ('event', c.events)):
            for n, fields in those.items():
                name = pascal(n)
                if name in used or name in map(pascal, fields) or kind == 'event' and n in c.commands:    # a part of a type may not have its name
                    name += kind.capitalize()
                while name in used:
                    name += '_'
                used.add(name)
                self.types[kind, n] = name

    def type(self, ft):
        if ft['k'] == 'ref':
            out = 'PersonId' if ft['T'] in self.c.people else ft['T'] + 'Id'
        elif ft['k'] == 'enum':
            owner = self.c.taken.get(ft['of'][0])
            out = pascal(ft['of'][0]) + pascal(ft['of'][1]) if owner or self.c.name not in self.all else self.types['enum', *ft['of']]
        else:
            out = {'bool': 'bool', 'text': 'string', 'period': 'Period'}.get(ft['k']) or WORD.get(ft.get('word'), 'long')
        return out + '?' * bool(ft.get('opt'))

    def parts(self, fields):
        return ', '.join(f'{called(f, pascal(f))}{self.type(ft)} {pascal(f)}' for f, ft in fields.items())

    def using(self):
        return ''.join(f'using {self.app}.{u}.Contracts;\n' for u in sorted(self.c.uses & set(self.all)))

    def contract(self):
        c, out = self.c, [f'// {MADE.format(os.path.basename(self.c.path))}\n#nullable enable\n{USING}using {self.app}.Kernel;\n{self.using()}namespace {self.space};\n\n']
        for T, (what, _) in c.things.items():
            if T not in c.people:
                out.append(f'{doc(what)}public readonly record struct {T}Id(string Value) : IId {{ public override string ToString() => Value; }}\n')
        for of, vals in self.enums.items():
            out.append(f'public enum {self.types["enum", *of]} {{ {self.choices(vals)} }}\n')
        every = sorted({r for why in c.reasons.values() for r in why})
        out.append(f'\n/// <summary>Why {c.name} may refuse something</summary>\npublic enum {self.short}Reason {{ {self.choices(every)} }}\n')
        if c.numbers:
            out.append(f'\n/// <summary>The numbers that {c.name} runs with, as the spec writes them: of money that is cents, of a time the minutes after midnight, and of a day such as 03-31 the number 331</summary>\n'
                       f'public sealed record {self.types["settings",]}({", ".join(called(n, pascal(n)) + "long " + pascal(n) for n in c.numbers)})\n{{\n'
                       f'    /// <summary>What the spec says now. Code that takes its numbers from here never has another one</summary>\n'
                       f'    public static readonly {self.types["settings",]} OfTheSpec = new({", ".join(str(v) for v, _ in c.numbers.values())});\n}}\n')
        for cmd, fields in c.commands.items():
            why = ', '.join(pascal(r) + f' ({", ".join(rules)})' * bool(rules) for r, rules in c.reasons[cmd].items())
            out.append('\n' + (doc('May be refused: ' + why) if why else '') + f'{self.label("command", cmd)}public sealed record {self.types["command", cmd]}({self.parts(fields)}) : ICommand;\n')
        for e, fields in c.events.items():
            out.append(f'\n{self.label("event", e)}public sealed record {self.types["event", e]}({self.parts(fields)}) : IEvent;\n')
        for T, fields in c.published.items():
            out.append(f'\n/// <summary>All that another context may know of {T}</summary>\npublic sealed record {T}View({self.parts(fields)});\n'
                       f'public interface IRead{T} {{ Task<{T}View?> Find({T}Id id); }}\n')
        return ''.join(out)

    def label(self, kind, n):
        return called(n, self.types[kind, n]).replace('] ', ']\n')

    @staticmethod
    def choices(vals):
        return ', '.join(called(v, pascal(v)) + pascal(v) for v in vals)

    # ------------------------------------------------------------ what its tests need
    def situation(self):
        s, rows = self.c.s, []
        id = lambda T: 'PersonId' if T in self.c.people else T + 'Id'
        out = [f'// {MADE.format(os.path.basename(self.c.path))}\n#nullable enable\n{USING}using {self.app}.Kernel;\nusing {self.space};\n{self.using()}namespace {self.app}.Spec;\n\n']
        for T, fields in self.c.kinds().items():
            own = '' if T in self.c.things else f', of which {self.c.name} only knows this'
            name = 'Id' if 'Id' not in map(pascal, fields) else 'NameOfIt'
            out.append(f'/// <summary>One {T}{own}</summary>\npublic sealed record {self.short}{T}Row([Called("the name of the thing")] {id(T)} {name}{", " * bool(fields)}{self.parts(fields)});\n')
            rows.append(f'    [Called("{T}")] public IReadOnlyList<{self.short}{T}Row> {T}Rows {{ get; init; }} = [];\n')
        out.append(f'\n/// <summary>What is there, in a test of {self.c.name}</summary>\npublic sealed record {self.short}Situation\n{{\n' + ''.join(rows))
        out.append('\n    /// <summary>Let the app believe that it is this time</summary>\n    [Called("now")] public DateTime Now { get; init; }\n    [Called("actor")] public PersonId Actor { get; init; }\n')
        for n in s.settings:
            what = 'in minutes after midnight' if s.settings[n].get('clock') else 'the number as the spec has it: of money that is cents'
            out.append(f'    /// <summary>A setting, {what}</summary>\n    [Called("settings {n}")] public long {pascal(n)} {{ get; init; }}\n')
        for n in sorted(s.list_settings):
            out.append(f'    /// <summary>Who is in this list</summary>\n    [Called("lists {n}")] public IReadOnlySet<PersonId> {pascal(n)} {{ get; init; }} = new HashSet<PersonId>();\n')
        return ''.join(out) + '}\n'

    def adapter(self):
        """the part to fill in"""
        functions = [n for n, f in self.c.s.funcs.items() if f['how'] == 'gives']
        asks = f'\n    // The spec leaves this to the app: {", ".join(functions)}. Let the app get Answer<…>("{functions[0]}", …) for it in a test' if functions else ''
        rows = ', '.join(f'{T}Rows = [ … ]' for T in self.c.kinds())
        runs = f'''
    protected override object? RunsWith()
    {{
        // the numbers that the app itself starts with, not those of a test: return new {self.types["settings",]}(…). A test never shows that one of them is wrong
        throw new Todo("{self.short}Spec.RunsWith");
    }}
''' if self.c.numbers else ''
        return f'''// Connects {self.c.name} to the tests of its spec. This file is yours: `fll dotnet` made the start of it and never writes over it.
// Fill in the three methods and play the tests: dotnet build, then fll play {os.path.basename(self.c.path)} -- dotnet <the folder of the build>/{self.app}.Spec.dll {self.c.name}
// What the spec says is in the types: when it changes, this no longer compiles where it no longer fits.
// Override Doors as well, with the routes of the app, and a path that no rule speaks of is named.
using System;
using System.Linq;
using System.Threading.Tasks;
using {self.app}.Kernel;
using {self.space};
{self.using()}namespace {self.app}.Spec;

public sealed class {self.short}Spec : SpecAdapter<{self.short}Situation>
{{{asks}
    protected override Task Lay({self.short}Situation s, Action<IEvent> publish)
    {{
        // a new, empty {self.c.name} for one test, with in it: {", ".join(f"s.{T}Rows" for T in self.c.kinds())}
        throw new Todo("{self.short}Spec.Lay");
    }}

    protected override Task Do(ICommand command, PersonId actor)
    {{
        // hand the command to {self.c.name}, as its front door does. When it says no: throw new Refused({self.short}Reason.…), or name your own exceptions in Reason
        throw new Todo("{self.short}Spec.Do");
    }}

    protected override Task<{self.short}Situation> Holds()
    {{
        // return new {self.short}Situation {{ {rows} }}
        throw new Todo("{self.short}Spec.Holds");
    }}
{runs}}}
'''


def project(framework, refs=(), more='', packages=(), extra=''):
    items = ''.join(f'    <ProjectReference Include="{r}" />\n' for r in refs) + ''.join(f'    <PackageReference Include="{p}" Version="{v}" />\n' for p, v in packages) + extra
    return f'''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>{framework}</TargetFramework>
    <Nullable>enable</Nullable>
    <LangVersion>latest</LangVersion>
{more}  </PropertyGroup>
''' + (f'  <ItemGroup>\n{items}  </ItemGroup>\n' if items else '') + '</Project>\n'


def template(name, app):
    with open(os.path.join(HERE, 'dotnet', name), encoding='utf-8') as f:
        return f'// {MADE.format("the specs")}\n#nullable enable\n' + f.read().replace('@APP@', app)


def inside(text):
    """its `using` lines behind its namespace: a name of them then goes before one that the app has itself, such as a class Refused"""
    using = re.compile(r'(?m)^using (?!global::)([\w.]+);\n')
    lines = ''.join(f'using global::{name};\n' for name in using.findall(text))
    return re.sub(r'(?m)^(namespace [\w.]+;\n)', lambda m: m[1] + lines, using.sub('', text), count=1)


def files(contracts, app, framework, folder):
    """({path: text} that is made anew each time, {path: text} that is only there as a start)"""
    all = {c.name: c for c in contracts}
    at = lambda *p: os.path.join(folder, *p)
    made = {at('src', 'Kernel', 'Kernel.g.cs'): template('Kernel.cs', app), at('tests', 'Spec', 'SpecAdapter.g.cs'): template('SpecAdapter.cs', app), at('tests', 'Rules', 'RulesTests.g.cs'): template('RulesTests.cs', app),
            **{at('tests', 'Rules', f'{n}.g.cs'): template(f'{n}.cs', app) for n in ('Judge', 'Pack')}}
    own = {at('src', 'Kernel', f'{app}.Kernel.csproj'): project(framework)}
    for c in contracts:
        w = Writer(c, app, all)
        made[at('src', f'{c.name}.Contracts', 'Contract.g.cs')] = w.contract()
        made[at('src', f'{c.name}.Contracts', 'Uses.g.props')] = props([f'../{u}.Contracts/{app}.{u}.Contracts.csproj' for u in sorted(c.uses & set(all))])
        made[at('tests', 'Spec', c.name, 'Situation.g.cs')] = w.situation()
        own[at('src', f'{c.name}.Contracts', f'{app}.{c.name}.Contracts.csproj')] = importing(project(framework, [f'../Kernel/{app}.Kernel.csproj']), 'Uses.g.props')
        own[at('src', c.name, f'{app}.{c.name}.csproj')] = project(framework, [f'../{c.name}.Contracts/{app}.{c.name}.Contracts.csproj'], '    <ImplicitUsings>enable</ImplicitUsings>\n')
        own[at('tests', 'Spec', c.name, f'{w.short}Spec.cs')] = w.adapter()
    made[at('tests', 'Spec', 'Contexts.g.props')] = props([f'../../src/{c}/{app}.{c}.csproj' for c in all])
    made[at('tests', 'Spec', 'Contexts.g.cs')] = contexts(contracts, app, folder)
    own[at('tests', 'Spec', f'{app}.Spec.csproj')] = importing(project(framework, more='    <OutputType>Exe</OutputType>\n'), 'Contexts.g.props')
    own[at('tests', 'Rules', f'{app}.Rules.csproj')] = project(framework, [f'../Spec/{app}.Spec.csproj'], '    <IsPackable>false</IsPackable>\n', PACKAGES.items(),
                                                                '    <None Update="packs/**" CopyToOutputDirectory="PreserveNewest" />\n')
    own[at(f'{app}.slnx')] = '<Solution>\n' + ''.join(f'  <Project Path="{os.path.relpath(p, folder).replace(os.sep, "/")}" />\n' for p in sorted(own) if p.endswith('.csproj')) + '</Solution>\n'
    own[at('.gitignore')] = 'bin/\nobj/\n'
    return ({p: inside(t) if p.endswith('.cs') else t for p, t in some.items()} for some in (made, own))


def props(refs):
    return f'<Project>\n  <!-- {MADE.format("the specs")} -->\n  <ItemGroup>\n' + ''.join(f'    <ProjectReference Include="$(MSBuildThisFileDirectory){r}" />\n' for r in refs) + '  </ItemGroup>\n</Project>\n'


def importing(text, name):
    return text.replace('</Project>', f'  <Import Project="{name}" />\n</Project>')


def contexts(contracts, app, folder):
    """which contexts there are: the program of the adapters, and what its checks look at"""
    names = {c.name for c in contracts}
    table = lambda of, how: ''.join(f'        ["{c.name}"] = {how(c)},\n' for c in contracts)
    rel = lambda c: os.path.relpath(c.path, folder).replace(os.sep, '/')
    return f'''// {MADE.format("the specs")}
#nullable enable
{USING}namespace {app}.Spec;

public static class Contexts
{{
    /// <summary>Each context, with those that its spec names under `uses`</summary>
    public static readonly IReadOnlyDictionary<string, string[]> Uses = new Dictionary<string, string[]>
    {{
{table(0, lambda c: '[' + ', '.join(f'"{u}"' for u in sorted(c.uses & names)) + ']')}    }};
    public static readonly IReadOnlyDictionary<string, string> Files = new Dictionary<string, string>
    {{
{table(0, lambda c: f'"{rel(c)}"')}    }};
    /// <summary>The fingerprint of the spec that the contract was made from</summary>
    public static readonly IReadOnlyDictionary<string, string> Made = new Dictionary<string, string>
    {{
{table(0, lambda c: f'"{c.mark}"')}    }};
    /// <summary>The numbers of each spec; null when it has none</summary>
    public static readonly IReadOnlyDictionary<string, object?> Numbers = new Dictionary<string, object?>
    {{
{table(0, lambda c: f'global::{app}.{c.name}.Contracts.{pascal(c.name)}Settings.OfTheSpec' if c.numbers else 'null')}    }};
    /// <summary>What plays the tests of a spec on its context</summary>
    public static readonly IReadOnlyDictionary<string, Player> Players = new Dictionary<string, Player>
    {{
{table(0, lambda c: f'new Player<{pascal(c.name)}Situation>(typeof(global::{app}.{c.name}.Contracts.{pascal(c.name)}Reason).Assembly, () => new {pascal(c.name)}Spec())')}    }};

    public static async Task<int> Main(string[] args)
    {{
        if (args.Length == 1 && Players.TryGetValue(args[0], out var player)) {{ await player.Run(); return 0; }}
        switch (args.Length == 1 ? args[0] : "")
        {{
            case "boundaries":
                var wrong = Boundaries.Broken("{app}", Uses);
                foreach (var w in wrong) Console.WriteLine("✗ " + w);
                if (wrong.Count == 0) Console.WriteLine("✓ no context looks inside another");
                return wrong.Count == 0 ? 0 : 1;
            default:
                Console.Error.WriteLine("Name what to play: {", ".join(c.name for c in contracts)} or boundaries");
                return 2;
        }}
    }}
}}
'''


def name_of(folder, given):
    """what the app is called: as said, as it was called before, or as its folder"""
    there = [f[:-len('.Kernel.csproj')] for f in os.listdir(os.path.join(folder, 'src', 'Kernel')) if f.endswith('.Kernel.csproj')] if os.path.isdir(os.path.join(folder, 'src', 'Kernel')) else []
    if given and there and given != there[0]:
        ends.cannot(f'{folder} holds {there[0]} already, and not {given}')
    name = given or (there[0] if there else pascal(os.path.basename(os.path.abspath(folder))))
    if not re.fullmatch(r'[A-Z]\w*', name):
        ends.cannot(f'--name {name}: that is no name in C#. It begins with a capital letter')
    return name


def main(args):
    take = lambda o: kit.take(args, o)
    folder, name, framework = take('-o'), take('--name'), take('--framework') or 'net10.0'
    specs, check = kit.asked(args, folder, __doc__)
    contracts = kit.contracts(specs, '.NET projects cannot use each other in a round')
    app = name_of(folder, name)
    made, own = files(contracts, app, framework, folder)
    if check:
        return kit.check(made, f'fll dotnet {" ".join(specs)} -o {folder}', 'by `fll dotnet`')
    told(contracts, app, folder, *kit.write(made, own, 'by `fll dotnet`'), own)
    return 0


def told(contracts, app, folder, new, start, own):
    kit.said(contracts, app, folder, new, start, own)
    solution = os.path.join(folder, f'{app}.slnx')
    if solution not in start and (left := [p for p in start if p.endswith('.csproj') and os.path.basename(p) not in kit.read(solution)]):
        print('\nAdd to your solution: ' + ', '.join(left))
    todo = [p for p in start if p.endswith('Spec.cs')]
    c, out = contracts[0], os.path.join(folder, 'tests', 'Spec')
    if todo:
        print(f'\nIt builds already. Write the code in {os.path.join(folder, "src")}, and connect it to its tests in:\n' + '\n'.join(f'  {p}' for p in todo))
        print(f'\n  dotnet build {out} -o {os.path.join(folder, "bin")}\n  fll play {c.path} -- dotnet {os.path.join(folder, "bin", app + ".Spec.dll")} {c.name}')
    elif new:
        print(f'\nNow build: where the code no longer fits the specs, the compiler says so. Then make the tests again: fll pack {c.path} {os.path.join(folder, "tests", "Rules", "packs", c.name)} -- …')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
