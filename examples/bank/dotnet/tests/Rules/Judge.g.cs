// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Rules;
using global::System;
using global::System.Collections.Generic;
using global::System.Linq;
using global::System.Text;
using global::System.Text.Json.Nodes;

/// <summary>Is what the app did what the test of the spec says? The same as `judge` in play.py of FLL, in the same words: FLL holds the two to each other, so mend them together.
/// It knows the test and the answer and nothing of the app</summary>
public static class Judge
{
    const int Steps = 20000;                                   // so often a new thing gets a name, at most, before it is sure enough that no way fits
    static readonly JsonObject Nothing = [];
    static readonly Dictionary<string, string> NoNames = [];

    /// <summary>What the app does otherwise than the test says, or null. hidden: what this test is about and the app does not show</summary>
    public static string? Otherwise(JsonObject test, JsonObject answer, out List<string> hidden)
    {
        var (given, then) = (Part(test, "given"), Part(test, "then"));
        hidden = [];
        if (answer.ContainsKey("crashed")) return $"crashed: {(string?)answer["crashed"]}";
        if (answer.ContainsKey("wrong")) return (string?)answer["wrong"];
        var sent = answer["events"];
        if (answer.ContainsKey("refused"))
        {
            if (Refusal(then, Texts(answer["refused"])) is { } no) return no;
            var (changed, _) = Differences(given, Nothing, answer["state"] as JsonObject ?? given, NoNames);
            return changed.Count > 0 ? "refused, and yet " + changed[0] : sent is JsonArray { Count: > 0 } || Unseen(sent) ? "refused, and yet something was sent" : null;
        }
        if (then.ContainsKey("rejected")) return $"accepted, must be refused as {string.Join(" or ", Texts(then["rejected"]))}";
        string? first = null;
        var state = Part(answer, "state");
        foreach (var names in Texts(then["new"]).Count > 0 ? new Naming(given, then, state, sent as JsonArray).Ways() : [NoNames])      // things that the app names itself: try which is which
        {
            var (wrong, unshown) = Differences(given, then, state, names);
            var events = Events(then, sent, names);
            if (wrong.Count == 0 && events is null && Unseen(sent) && then["events"] is JsonArray { Count: > 0 }) unshown.Add("what is sent");
            if (!string.IsNullOrEmpty(events)) wrong.Add(events);
            if (wrong.Count == 0) { hidden = unshown; return null; }
            first ??= string.Join("; ", wrong);
        }
        return first;
    }

    static string? Refusal(JsonObject then, List<string> said)
    {
        if (said.Count == 0) return "refused without a reason";
        if (!then.ContainsKey("rejected")) return $"refused as {string.Join(", ", said)}, must be accepted";
        var sure = Texts(then["rejected"]);
        return said.Except(sure.Concat(Texts(then["or_also"]))).FirstOrDefault() is { } odd ? $"refused as {odd}, must be {string.Join(" or ", Sorted(sure))}" : null;
    }

    static (List<string> Wrong, List<string> Hidden) Differences(JsonObject given, JsonObject then, JsonObject state, Dictionary<string, string> names)
    {
        var (wrong, hidden) = (new List<string>(), new List<string>());
        var after = new Dictionary<string, Dictionary<string, JsonObject>>();
        foreach (var (kind, things) in Part(then, "after")) after[kind] = things!.AsObject().ToDictionary(x => names.GetValueOrDefault(x.Key, x.Key), x => Renamed(x.Value, names)!.AsObject());
        var free = Open(then).Select(x => $"{x.Kind} {names.GetValueOrDefault(x.Thing, x.Thing)}.{x.Field}").ToHashSet();
        foreach (var kind in Sorted(given.Select(x => x.Key).Concat(after.Keys).Concat(state.Select(x => x.Key))))
        {
            var (was, must, now) = (Part(given, kind), after.GetValueOrDefault(kind, []), Part(state, kind));
            if (Unseen(now)) { hidden.AddRange(from x in must from f in x.Value select $"{kind} {x.Key}.{f.Key}"); continue; }      // the app has no such things at all
            foreach (var i in Sorted(was.Select(x => x.Key).Concat(must.Keys).Concat(now.Select(x => x.Key))))
            {
                if (!now.ContainsKey(i)) { wrong.Add($"{kind} {i} is not there"); continue; }
                if (!was.ContainsKey(i) && !must.ContainsKey(i)) { wrong.Add($"{kind} {i} should not be made"); continue; }
                var (before, change, has) = (Part(was, i), must.GetValueOrDefault(i, Nothing), Part(now, i));
                foreach (var f in Sorted(before.Concat(change).Concat(has).Select(x => x.Key)))
                {
                    var (v, want, place) = (has[f], change.ContainsKey(f) ? change[f] : before[f], $"{kind} {i}.{f}");
                    if (Unseen(v)) { if (change.ContainsKey(f)) hidden.Add(place); }
                    else if (!free.Contains(place) && !Same(v, want)) wrong.Add($"{place} is {Told(v)}, must be {Told(want)}");
                }
            }
        }
        return (wrong, hidden);
    }

    /// <summary>null when what was sent is what must be sent; an empty text when that cannot be seen</summary>
    static string? Events(JsonObject then, JsonNode? sent, Dictionary<string, string> names)
    {
        if (!then.ContainsKey("events")) return null;
        var left = then["events"]!.AsArray().Select(e => Renamed(e, names)!.AsObject()).ToList();
        if (Unseen(sent)) return left.Count > 0 ? null : "";
        foreach (var e in (sent as JsonArray ?? []).Select(e => e!.AsObject()))
        {
            var k = left.FindIndex(m => Same(m["event"], e["event"]) && Part(m, "with").All(x => Same(Part(e, "with")[x.Key], x.Value)));
            if (k < 0) return $"sent {Told(e)}";
            left.RemoveAt(k);
        }
        return left.Count > 0 ? $"did not send {Told(left[0])}" : null;
    }

    static IEnumerable<(string Kind, string Thing, string Field)> Open(JsonObject then) =>
        from x in Texts(then["open"]) let a = x.Split(' ', 2) let b = a[1].Split('.', 2) select (a[0], b[0], b[1]);

    // ------------------------------------------------------------ JSON, as Python has it
    static JsonObject Part(JsonObject of, string name) => of[name] as JsonObject ?? Nothing;
    static List<string> Texts(JsonNode? list) => list is JsonArray all ? [.. all.Select(x => (string)x!)] : [];
    static IEnumerable<string> Sorted(IEnumerable<string> all) => all.Distinct().Order(StringComparer.Ordinal);
    static bool Unseen(JsonNode? v) => v is JsonObject { Count: 1 } o && o.ContainsKey("unseen");
    /// <summary>yes is not 1, and a field that is left out is empty</summary>
    static bool Same(JsonNode? a, JsonNode? b) => Told(a, true) == Told(b, true);

    static JsonNode? Renamed(JsonNode? v, Dictionary<string, string> names) => v switch
    {
        JsonObject o => new JsonObject(o.Select(x => KeyValuePair.Create(x.Key, x.Key == "ref" && Name(x.Value) is { } n ? names.GetValueOrDefault(n, n) : Renamed(x.Value, names)))),
        JsonArray a => new JsonArray([.. a.Select(x => Renamed(x, names))]),
        _ => v?.DeepClone(),
    };

    static string? Name(JsonNode? v) => v is JsonValue x && x.TryGetValue<string>(out var s) ? s : null;

    static string Told(JsonNode? v, bool sorted = false) => v switch
    {
        null => "null",
        JsonObject o => "{" + string.Join(", ", (sorted ? o.OrderBy(x => x.Key, StringComparer.Ordinal) : o.AsEnumerable()).Select(x => $"{Quoted(x.Key)}: {Told(x.Value, sorted)}")) + "}",
        JsonArray a => "[" + string.Join(", ", a.Select(x => Told(x, sorted))) + "]",
        _ => Name(v) is { } s ? Quoted(s) : v.ToJsonString(),
    };

    static string Quoted(string s)
    {
        var out_ = new StringBuilder("\"");
        foreach (var c in s)
            out_.Append(c switch { '"' => "\\\"", '\\' => "\\\\", '\n' => "\\n", '\r' => "\\r", '\t' => "\\t", '\b' => "\\b", '\f' => "\\f", < ' ' => $"\\u{(int)c:x4}", _ => c.ToString() });
        return out_.Append('"').ToString();
    }

    /// <summary>What the app may have called the things that it names itself, one way after the other. A thing can only be one of its kind that says the same, and of which the same is
    /// sent. First those that fit wholly; when nothing does, one way that is as near as it gets, to tell what is otherwise</summary>
    sealed class Naming
    {
        readonly JsonObject after, state;
        readonly Dictionary<string, string?> kind = [];
        readonly List<string> made;
        readonly Dictionary<string, List<string>> own;
        readonly HashSet<(string, string)> free;
        readonly JsonArray sent;
        readonly List<(JsonObject Must, HashSet<string> About)> tells;
        readonly HashSet<string> named;
        int steps;

        public Naming(JsonObject given, JsonObject then, JsonObject state, JsonArray? sent)
        {
            (after, this.state, this.sent) = (Part(then, "after"), state, sent ?? []);
            foreach (var i in Texts(then["new"])) kind[i] = after.FirstOrDefault(x => x.Value!.AsObject().ContainsKey(i)).Key;
            made = [.. kind.Keys.Where(i => kind[i] is not { } k || !Unseen(state[k]))];     // of a kind the app does not keep there is nothing to find
            own = state.Where(x => !Unseen(x.Value)).ToDictionary(x => x.Key, x => x.Value!.AsObject().Select(y => y.Key).Where(i => !Part(given, x.Key).ContainsKey(i) && !Part(after, x.Key).ContainsKey(i)).ToList());
            free = [.. Open(then).Select(x => (x.Thing, x.Field))];
            tells = sent is null ? [] : [.. (then["events"] as JsonArray ?? []).Select(m => (m!.AsObject(), About(m).Where(made.Contains).ToHashSet()))];
            named = [.. tells.SelectMany(t => t.About)];
        }

        static IEnumerable<string> About(JsonNode? v) => v switch
        {
            JsonObject o => o.SelectMany(x => x.Key == "ref" && Name(x.Value) is { } n ? [n] : About(x.Value)),
            JsonArray a => a.SelectMany(About),
            _ => [],
        };

        JsonObject Fields(string i) => kind[i] is { } k ? Part(Part(after, k), i) : Nothing;
        List<string> Own(string i) => kind[i] is { } k ? own.GetValueOrDefault(k, []) : [];

        /// <summary>can the app's o be the test's i, when each other new thing can be one of `may`?</summary>
        bool Fits(string i, string o, Dictionary<string, List<string>> may)
        {
            var rec = Part(Part(state, kind[i]!), o);
            return Fields(i).Concat(rec).Select(x => x.Key).Distinct().All(f => free.Contains((i, f)) || Unseen(rec[f]) || Like(Fields(i)[f], rec[f], may));
        }

        static bool Like(JsonNode? want, JsonNode? has, Dictionary<string, List<string>> may)
        {
            if (want is JsonObject w && Name(w["ref"]) is { } n && may.TryGetValue(n, out var those)) return has is JsonObject { Count: 1 } h && w.Count == 1 && Name(h["ref"]) is { } m && those.Contains(m);
            if (want is JsonArray a && has is JsonArray b) return a.Count == b.Count && a.Zip(b).All(x => Like(x.First, x.Second, may));
            return Same(want, has);
        }

        /// <summary>is what must be sent of the things in `whole` among what is sent, and as often?</summary>
        bool ToldOf(Dictionary<string, List<string>> may, HashSet<string> whole)
        {
            var asked = tells.Where(t => t.About.IsSubsetOf(whole)).Select(t => Enumerable.Range(0, sent.Count).Where(k => Same(sent[k]!["event"], t.Must["event"])
                && Part(t.Must, "with").All(x => Like(x.Value, Part(sent[k]!.AsObject(), "with")[x.Key], may))).ToList()).ToList();
            var alike = asked.Select(there => string.Join(", ", there.Select(k => Told(sent[k], true)))).ToList();
            return asked.Zip(alike).All(x => x.First.Count >= alike.Count(y => y == x.Second));
        }

        public IEnumerable<Dictionary<string, string>> Ways()
        {
            var may = made.ToDictionary(i => i, i => Own(i).ToList());
            while (true)                                       // what one thing can be says what the things that point to it can be
            {
                var less = made.ToDictionary(i => i, i => may[i].Where(o => Fits(i, o, may)).ToList());
                var done = made.All(i => less[i].Count == may[i].Count);
                may = less;
                if (done) break;
            }
            var found = false;
            steps = Steps;
            foreach (var names in Ways(made, [], may, true)) { found = true; yield return names; }
            steps = Steps;
            foreach (var names in Ways(made, [], may, false).Take(1)) { found = true; yield return names; }
            if (found) yield break;
            var got = new Dictionary<string, string>();
            foreach (var i in made.OrderBy(i => may[i].Count > 0 ? may[i].Count : made.Count + 1))                // those that fit somewhere first
            {
                var left = Own(i).Where(o => !got.ContainsValue(o)).ToList();
                if (may[i].Where(left.Contains).Concat(left).FirstOrDefault() is { } best) got[i] = best;
            }
            yield return got;
        }

        IEnumerable<Dictionary<string, string>> Ways(List<string> left, Dictionary<string, string> got, Dictionary<string, List<string>> may, bool events)
        {
            if (left.Count == 0) { yield return got; yield break; }
            var i = left.MinBy(i => (!named.Contains(i), may[i].Count))!;
            foreach (var o in may[i].Where(o => !got.ContainsValue(o)))
            {
                if (steps-- <= 0) yield break;
                var more = new Dictionary<string, string>(got) { [i] = o };
                var now = new Dictionary<string, List<string>>(may);
                foreach (var (k, v) in more) now[k] = [v];
                if (more.All(x => Fits(x.Key, x.Value, now)) && (!events || !named.Contains(i) || ToldOf(now, [.. more.Keys])))
                    foreach (var way in Ways([.. left.Where(j => j != i)], more, may, events)) yield return way;
            }
        }
    }
}
