// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Spec;
using global::System;
using global::System.Collections;
using global::System.Collections.Generic;
using global::System.Globalization;
using global::System.IO;
using global::System.Linq;
using global::System.Reflection;
using global::System.Text;
using global::System.Text.Json.Nodes;
using global::System.Text.RegularExpressions;
using global::System.Threading.Tasks;
using global::Bank.Kernel;

/// <summary>This is not connected to the app yet: it counts as not played, never as right</summary>
public sealed class Todo(string what) : Exception($"{what} is not filled in yet");

/// <summary>Connects one bounded context to the tests of its spec. Each test gets a new one. What it holds and how it is asked differs per app: that is what you fill in</summary>
public abstract class SpecAdapter<TSituation> where TSituation : class
{
    JsonObject? functions;

    /// <summary>Put in the app what is there before, and nothing else. What the app sends goes to `publish`</summary>
    protected abstract Task Lay(TSituation situation, Action<IEvent> publish);

    /// <summary>Let the app's own code do it. Never compute an answer here: then you test this file and not the app</summary>
    protected abstract Task Do(ICommand command, PersonId actor);

    /// <summary>All that the app holds now, in the same form</summary>
    protected abstract Task<TSituation> Holds();

    /// <summary>The reason of the spec behind an exception of the app; null when this is no refusal but a crash. Name your own exceptions here</summary>
    protected virtual string? Reason(Exception e) => e switch { Refused no => Names.Of(no.Reason), UnauthorizedAccessException => "forbidden", _ => null };

    /// <summary>What the app does not keep: "Entry" for a kind of thing, "Account.Overdraft" for a field. A test does not count as proof of it then</summary>
    protected virtual IEnumerable<string> NotKept => [];

    /// <summary>The numbers that the app itself starts with, as the settings of the contract. A test gives the app numbers of its own, so only this shows that one of them is wrong.
    /// null when nobody can tell</summary>
    protected virtual object? RunsWith() => null;
    internal object? Numbers() => RunsWith();

    /// <summary>All that the app can do, by its own name, such as "POST /claims/{id}/pay", and which action or query of the spec that is: "pay", or "pay, claim" when it is more than one.
    /// "apart: why" for what has no rule on purpose, null for what nobody knows. Take the names from the app itself, such as its routes: then a new one is seen. null: the adapter does not tell</summary>
    protected virtual IReadOnlyDictionary<string, string?>? Doors() => null;
    internal IReadOnlyDictionary<string, string?>? AllDoors() => Doors();

    /// <summary>What a function that the spec leaves to the app gives in this test</summary>
    protected T Answer<T>(string function, params object?[] about)
    {
        var said = functions?[function] ?? throw new Todo($"the function {function}");
        if (said is JsonObject o && o.ContainsKey("else"))
        {
            var asked = new JsonArray([.. about.Select(Values.Tell)]);
            said = (o["answers"] as JsonArray)?.FirstOrDefault(row => JsonNode.DeepEquals(row![0], asked))?[1] ?? o["else"];
        }
        return (T)Values.Read(said, typeof(T))!;
    }

    internal async Task<JsonObject> Play(JsonObject test, Type command)
    {
        functions = test["functions"] as JsonObject;
        var events = new JsonArray();
        await Lay((TSituation)Values.Situation(test, typeof(TSituation)), e => events.Add(Values.Told(e)));
        events.Clear();                                        // what laying things down sent is not what the action sends
        var answer = new JsonObject();
        try { await Do((ICommand)Values.Read(test["when"]!["inputs"], command)!, new((string)test["actor"]!)); }
        catch (Exception e) when (e is not Todo and not NotImplementedException && Reason(e) is not null) { answer["refused"] = new JsonArray(Reason(e)); }
        answer["state"] = Values.State(await Holds(), typeof(TSituation), [.. NotKept]);
        answer["events"] = events;
        return answer;
    }
}

/// <summary>Plays tests on one context: it makes an adapter for each, and turns whatever happens into an answer</summary>
public abstract class Player
{
    public abstract IReadOnlyCollection<string> Commands { get; }
    public abstract Task<JsonObject> Answer(JsonObject test);

    /// <summary>The settings that the app runs with; null when the adapter does not tell</summary>
    public abstract object? Numbers();

    /// <summary>All that the app can do; null when the adapter does not tell</summary>
    public abstract IReadOnlyDictionary<string, string?>? Doors();
    static JsonNode? Told(string? to) => (to ?? "").Trim(' ', ',') switch
    {
        "" => null,
        var s when s.StartsWith("apart:") => s[6..].Trim() is { Length: > 0 } why ? new JsonObject { ["apart"] = why } : null,
        var s => new JsonArray([.. s.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).Select(n => (JsonNode)n)]),
    };
    static JsonObject? Told(object? numbers) => numbers is null ? null : new(numbers.GetType().GetConstructors()[0].GetParameters().Select(p => KeyValuePair.Create(Names.Of(p), (JsonNode?)(long)numbers.GetType().GetProperty(p.Name!)!.GetValue(numbers)!)));

    JsonObject Hello()
    {
        var said = new JsonObject { ["commands"] = new JsonArray([.. Commands.Select(k => (JsonNode)k)]), ["reasons"] = "one" };
        try { if (Told(Numbers()) is { } numbers) said["settings"] = numbers; } catch (Todo) { }      // not filled in yet: `dotnet test` says so
        try { if (Doors() is { } doors) said["doors"] = new JsonObject(doors.Select(d => KeyValuePair.Create(d.Key, Told(d.Value)))); } catch (Todo) { }
        return said;
    }

    /// <summary>Speaks with `fll play`: a line of JSON for a line of JSON</summary>
    public async Task Run()
    {
        var (from, to) = (new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false)), new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true });
        Console.SetOut(Console.Error);                         // what the app writes itself is no answer
        while (await from.ReadLineAsync() is { } line)
        {
            var asked = JsonNode.Parse(line)!.AsObject();
            var answer = asked.ContainsKey("hello") ? Hello() : await Answer(asked["play"]!.AsObject());
            await to.WriteLineAsync(answer.ToJsonString());
        }
    }
}

public sealed class Player<TSituation>(Assembly contract, Func<SpecAdapter<TSituation>> adapter) : Player where TSituation : class
{
    readonly Dictionary<string, Type> commands = contract.GetTypes().Where(t => t.IsClass && typeof(ICommand).IsAssignableFrom(t)).ToDictionary(t => Names.Of(t));
    public override IReadOnlyCollection<string> Commands => commands.Keys;
    public override object? Numbers() => adapter().Numbers();
    public override IReadOnlyDictionary<string, string?>? Doors() => adapter().AllDoors();

    public override async Task<JsonObject> Answer(JsonObject test)
    {
        try { return await adapter().Play(test, commands[(string)test["when"]!["command"]!]); }
        catch (Todo todo) { return new() { ["cannot"] = todo.Message }; }
        catch (NotImplementedException) { return new() { ["cannot"] = "the app does not have this yet" }; }
        catch (Uneven e) { return new() { ["wrong"] = e.Message }; }
        catch (Exception e) { return new() { ["crashed"] = $"{e.GetType().Name}: {e.Message}" }; }
    }
}

/// <summary>A value that the spec has no number for</summary>
sealed class Uneven(string what) : Exception(what);

static class Names
{
    public static string Snake(string s) => Regex.Replace(s, "(?<=[a-z0-9])[A-Z]", "_$0").ToLowerInvariant();
    public static string Of(Type t) => t.GetCustomAttribute<CalledAttribute>()?.Name ?? Snake(t.Name);
    public static string Of(ParameterInfo p) => p.GetCustomAttribute<CalledAttribute>()?.Name ?? Snake(p.Name!);
    public static string Of(Enum v) => v.GetType().GetField(v.ToString())?.GetCustomAttribute<CalledAttribute>()?.Name ?? Snake(v.ToString());
}

/// <summary>The values of a test in the types of the contract, and back. A test counts money in cents, a moment in minutes and a day in days since 1970</summary>
static class Values
{
    static readonly DateTime Begin = new(1970, 1, 1);

    public static object? Read(JsonNode? n, Type type)
    {
        if (n is null) return null;
        type = Nullable.GetUnderlyingType(type) ?? type;
        if (type == typeof(Period)) return new Period(Begin.AddMinutes((long)n["start"]!), Begin.AddMinutes((long)n["end"]!));
        if (typeof(IId).IsAssignableFrom(type)) return Activator.CreateInstance(type, (string)n["ref"]!);
        if (type == typeof(decimal)) return (decimal)(long)n / 100;
        if (type == typeof(DateTime)) return Begin.AddMinutes((long)n);
        if (type == typeof(DateOnly)) return DateOnly.FromDateTime(Begin).AddDays((int)n);
        if (type.IsEnum) return Enum.GetValues(type).Cast<Enum>().Single(v => Names.Of(v) == (string)n!);
        if (type == typeof(string)) return (string)n!;
        if (type == typeof(bool)) return (bool)n;
        if (type == typeof(long)) return (long)n;
        return Made(type).Invoke([.. Made(type).GetParameters().Select(p => Read(n[Names.Of(p)], p.ParameterType))]);
    }

    public static JsonNode? Tell(object? v) => v switch
    {
        null => null, string s => s, bool b => b, long i => i, Enum e => Names.Of(e), IId id => new JsonObject { ["ref"] = id.Value },
        decimal d => Whole(d * 100, $"{d} is no whole number of cents"), DateOnly d => d.DayNumber - DateOnly.FromDateTime(Begin).DayNumber,
        DateTime t => Whole((decimal)(t - Begin).Ticks / TimeSpan.TicksPerMinute, $"{t:O} is no whole minute"),
        Period p => new JsonObject { ["start"] = Tell(p.Start), ["end"] = Tell(p.End) },
        _ => new JsonObject(Made(v.GetType()).GetParameters().Select(p => KeyValuePair.Create(Names.Of(p), Tell(v.GetType().GetProperty(p.Name!)!.GetValue(v))))),
    };

    static JsonNode Whole(decimal d, string no) => d == decimal.Truncate(d) ? (long)d : throw new Uneven(no);

    public static JsonObject Told(IEvent e) => new() { ["event"] = Names.Of(e.GetType()), ["with"] = Tell(e) };

    /// <summary>the constructor that the record was written with, not the one that copies it</summary>
    static ConstructorInfo Made(Type type) => type.GetConstructors().Single(c => c.GetParameters() is var p && !(p.Length == 1 && p[0].ParameterType == type));

    /// <summary>The lists of rows in a situation: (the property, the kind in the spec, its row)</summary>
    static IEnumerable<(PropertyInfo List, string Kind, Type Row)> Rows(Type situation) =>
        from p in situation.GetProperties() where p.Name.EndsWith("Rows") select (p, p.GetCustomAttribute<CalledAttribute>()!.Name, p.PropertyType.GetGenericArguments()[0]);

    public static object Situation(JsonObject test, Type type)
    {
        var s = Activator.CreateInstance(type)!;
        foreach (var (list, kind, row) in Rows(type))
        {
            var rows = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(row))!;
            foreach (var (name, fields) in test["given"]![kind] as JsonObject ?? [])
            {
                var all = fields!.DeepClone().AsObject();
                all[IdOfRow] = new JsonObject { ["ref"] = name };
                rows.Add(Read(all, row));
            }
            list.SetValue(s, rows);
        }
        foreach (var p in type.GetProperties().Where(p => !p.Name.EndsWith("Rows")))
        {
            var called = p.GetCustomAttribute<CalledAttribute>()!.Name.Split(' ');
            var v = called.Length == 1 ? test[called[0]] : test[called[0]]?[called[1]];
            if (called[0] == "actor") p.SetValue(s, new PersonId((string)v!));
            else if (called[0] == "lists") p.SetValue(s, (v as JsonArray ?? []).Select(x => new PersonId((string)x!)).ToHashSet());
            else if (v is not null) p.SetValue(s, Read(v, p.PropertyType));
        }
        return s;
    }

    public const string IdOfRow = "the name of the thing";

    public static JsonObject State(object situation, Type type, string[] notKept)
    {
        JsonObject unseen() => new() { ["unseen"] = "the app does not keep this" };
        var state = new JsonObject();
        foreach (var (list, kind, row) in Rows(type))
        {
            if (notKept.Contains(row.Name[..^3])) { state[kind] = unseen(); continue; }
            var things = new JsonObject();
            foreach (var it in (IEnumerable)list.GetValue(situation)!)
            {
                var told = Tell(it)!.AsObject();
                foreach (var p in Made(row).GetParameters().Where(p => notKept.Contains($"{row.Name[..^3]}.{p.Name}"))) told[Names.Of(p)] = unseen();
                var name = (string)told[IdOfRow]!["ref"]!;
                told.Remove(IdOfRow);
                if (!things.TryAdd(name, told)) throw new InvalidOperationException($"the app holds two of {kind} {name}");
            }
            state[kind] = things;
        }
        return state;
    }
}

/// <summary>Each bounded context is an assembly with its name, or a few that begin with it. It may use its own, the kernel, and the contracts of the contexts that its spec names under `uses`</summary>
public static class Boundaries
{
    /// <summary>What does not keep to it, in words. contexts: each with the contexts that its spec uses</summary>
    public static IReadOnlyList<string> Broken(string app, IReadOnlyDictionary<string, string[]> contexts)
    {
        var wrong = new List<string>();
        var found = new HashSet<string>();
        string? whose(string name) => contexts.Keys.Where(c => name == $"{app}.{c}" || name.StartsWith($"{app}.{c}.")).MaxBy(c => c.Length);
        foreach (var file in Directory.GetFiles(AppContext.BaseDirectory, $"{app}.*.dll"))
        {
            var name = Path.GetFileNameWithoutExtension(file);
            if (whose(name) is not { } context || name == $"{app}.{context}.Contracts") continue;
            found.Add(context);
            foreach (var used in Assembly.LoadFrom(file).GetReferencedAssemblies().Select(a => a.Name!).Where(a => a.StartsWith(app + ".") && a != $"{app}.Kernel"))
                if (whose(used) is { } other && other != context && !(contexts[context].Contains(other) && used == $"{app}.{other}.Contracts"))
                    wrong.Add(used != $"{app}.{other}.Contracts" ? $"{name} uses {used}: of another context it may only use the contract, {app}.{other}.Contracts"
                        : $"{name} uses {used}, and the spec of {context} does not say that it uses {other}");
        }
        wrong.AddRange(contexts.Keys.Where(c => !found.Contains(c)).Select(c => $"there is no assembly {app}.{c}, so nothing is known of {c}"));
        return wrong;
    }
}
