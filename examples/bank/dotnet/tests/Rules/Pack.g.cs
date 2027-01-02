// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Rules;
using global::System;
using global::System.Collections.Generic;
using global::System.IO;
using global::System.IO.Compression;
using global::System.Linq;
using global::System.Text.Json.Nodes;
using global::System.Threading.Tasks;

/// <summary>The kept tests of one context, with what is known of them: the same as gate.py of FLL says of them</summary>
sealed class Pack
{
    static readonly TimeSpan Patience = TimeSpan.FromSeconds(60);
    readonly Spec.Player player;
    readonly JsonObject known = [];
    readonly HashSet<string> cannot = [], knows = [];
    public string? Made { get; }
    public Dictionary<string, JsonObject> Tests { get; } = [];

    public Pack(string context)
    {
        player = Spec.Contexts.Players[context];
        var folder = Path.Combine(AppContext.BaseDirectory, "packs", context);
        if (!File.Exists(Path.Combine(folder, "kept.json.gz"))) return;
        using var file = new GZipStream(File.OpenRead(Path.Combine(folder, "kept.json.gz")), CompressionMode.Decompress);
        var kept = JsonNode.Parse(file)!.AsObject();
        Made = (string?)kept["file"];
        cannot = [.. (kept["cannot"] as JsonArray ?? []).Select(x => (string)x!)];
        knows = [.. (kept["knows"] as JsonArray ?? []).Select(x => (string)x!)];
        if (File.Exists(Path.Combine(folder, "known.json"))) known = JsonNode.Parse(File.ReadAllText(Path.Combine(folder, "known.json")))!["differences"] as JsonObject ?? [];
        foreach (var t in kept["tests"]!.AsArray().Select(t => t!.AsObject())) Tests[$"{(string)t["id"]!}: {(string)t["about"]!}"] = t;
        if (Directory.Exists(Path.Combine(folder, "bugs")))
            foreach (var path in Directory.GetFiles(Path.Combine(folder, "bugs"), "*.json").Order(StringComparer.Ordinal))
                foreach (var t in JsonNode.Parse(File.ReadAllText(path))!.AsArray().Select(t => t!.AsObject()))
                    Tests[$"{Bug}{Path.GetFileName(path)} {Tests.Count}: {(string)t["about"]!}"] = t;
    }

    const string Bug = "bugs/";

    /// <summary>Why this may not go live, or null</summary>
    public async Task<string?> Wrong(string name)
    {
        var (test, command, bug) = (Tests[name], (string)Tests[name]["when"]!["command"]!, name.StartsWith(Bug));
        if (!player.Commands.Contains(command)) return $"{command}: the adapter does not know this command any more, so nothing shows that its rules hold";
        var answer = await Answer(test);
        if (answer.ContainsKey("cannot")) return bug || !cannot.Contains((string)test["id"]!) ? $"{command}: this was tested and cannot be played any more ({(string?)answer["cannot"]})" : null;
        if (Judge.Otherwise(test, answer, out _) is not { } said || !bug && known.ContainsKey($"{command}: {said}")) return null;
        return $"{(bug ? "a bug that was mended is back. " : "")}{command}: {said}\n  there is: {test["given"]!.ToJsonString()}\n  asked by {(string?)test["actor"]}: {test["when"]!.ToJsonString()}";
    }

    /// <summary>What the app can do and no rule speaks of, when the adapter tells its doors</summary>
    public IEnumerable<string> Unspoken()
    {
        foreach (var (door, to) in (player.Doors() ?? new Dictionary<string, string?>()).OrderBy(d => d.Key, StringComparer.Ordinal))
        {
            var said = (to ?? "").Trim(' ', ',');
            if (said is "" || said.StartsWith("apart:") && said[6..].Trim() is "") yield return $"{door}: the app can do this, and the spec does not speak of it";
            else if (!said.StartsWith("apart:") && said.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).Where(n => !knows.Contains(n)).ToArray() is { Length: > 0 } odd)
                yield return $"{door}: the adapter says that this is {string.Join(" and ", odd)}, and the spec has no such command or query";
        }
    }

    public async Task<bool> SaysSomething()
    {
        foreach (var (name, test) in Tests)
            if (!name.StartsWith(Bug) && player.Commands.Contains((string)test["when"]!["command"]!) && !(await Answer(test)).ContainsKey("cannot")) return true;
        return false;
    }

    /// <summary>The app never sees what must come out</summary>
    async Task<JsonObject> Answer(JsonObject test)
    {
        var shown = test.DeepClone().AsObject();
        foreach (var hidden in new[] { "then", "about", "id", "place" }) shown.Remove(hidden);
        try { return await Task.Run(() => player.Answer(shown)).WaitAsync(Patience); }
        catch (TimeoutException) { return new() { ["crashed"] = $"no answer after {Patience.TotalSeconds} seconds" }; }
    }
}
