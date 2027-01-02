// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Rules;
using global::System.Collections.Generic;
using global::System.Linq;
using global::System.Threading.Tasks;
using global::Xunit;

/// <summary>The rules of the specs, held to the code. The tests of each context stand in packs/, made by `fll pack`; each of them is a test here. Nothing but .NET is needed</summary>
public class TheRules
{
    static readonly Dictionary<string, Pack> Packs = Spec.Contexts.Players.Keys.ToDictionary(c => c, c => new Pack(c));

    public static TheoryData<string> Contexts() { var all = new TheoryData<string>(); foreach (var c in Packs.Keys) all.Add(c); return all; }

    public static TheoryData<string, string> Tests()
    {
        var all = new TheoryData<string, string>();
        foreach (var (context, pack) in Packs) foreach (var name in pack.Tests.Keys) all.Add(context, name);
        return all;
    }

    /// <summary>One test of a spec. When it fails the spec leads: mend the app. Is the rule itself to change, then first in the spec</summary>
    [Theory, MemberData(nameof(Tests))]
    public async Task Is_kept(string context, string test) { if (await Packs[context].Wrong(test) is { } wrong) Assert.Fail(wrong); }

    [Theory, MemberData(nameof(Contexts))]
    public async Task Has_tests_of_this_version_of_the_spec(string context)
    {
        var (pack, spec, program) = (Packs[context], Spec.Contexts.Files[context], typeof(Spec.Contexts).Assembly.Location);
        Assert.True(pack.Tests.Count > 0, $"There are no tests of {context} yet. First: fll pack {spec} tests/Rules/packs/{context} -- dotnet {program} {context}");
        Assert.True(pack.Made == Spec.Contexts.Made[context], $"The contract of {context} and its tests are made from two versions of {spec}. Make both again: fll dotnet, then fll pack");
        Assert.True(await pack.SaysSomething(), $"Not one test of {context} could be played, so they say nothing about the app");
    }

    /// <summary>The tests give the app numbers of their own, so this looks at the ones it really starts with</summary>
    [Theory, MemberData(nameof(Contexts))]
    public void Runs_with_the_numbers_of_the_spec(string context)
    {
        if (Spec.Contexts.Players[context].Numbers() is { } runs) Assert.Equal(Spec.Contexts.Numbers[context], runs);
    }

    /// <summary>A path of the app that no rule speaks of: write a story for it, or say in Doors of the spec class why it stands apart</summary>
    [Theory, MemberData(nameof(Contexts))]
    public void Does_nothing_that_the_spec_does_not_speak_of(string context) { if (string.Join("\n", Packs[context].Unspoken()) is { Length: > 0 } odd) Assert.Fail(odd); }

    [Fact]
    public void No_context_looks_inside_another() => Assert.Empty(Spec.Boundaries.Broken("Bank", Spec.Contexts.Uses));
}
