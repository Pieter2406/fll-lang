// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Spec;
using global::System;
using global::System.Collections.Generic;
using global::System.Threading.Tasks;

public static class Contexts
{
    /// <summary>Each context, with those that its spec names under `uses`</summary>
    public static readonly IReadOnlyDictionary<string, string[]> Uses = new Dictionary<string, string[]>
    {
        ["Accounts"] = [],
        ["Payments"] = ["Accounts"],
    };
    public static readonly IReadOnlyDictionary<string, string> Files = new Dictionary<string, string>
    {
        ["Accounts"] = "../accounts.fll",
        ["Payments"] = "../payments.fll",
    };
    /// <summary>The fingerprint of the spec that the contract was made from</summary>
    public static readonly IReadOnlyDictionary<string, string> Made = new Dictionary<string, string>
    {
        ["Accounts"] = "a5c6aaeb6039cfa1c80893e0e329db47b39e4dd4f62621f934854ad613778cb8",
        ["Payments"] = "8317beff09d91be5bb1d44d6fe8fdae2fb7e00b721f414044abf91a240e0205a",
    };
    /// <summary>The numbers of each spec; null when it has none</summary>
    public static readonly IReadOnlyDictionary<string, object?> Numbers = new Dictionary<string, object?>
    {
        ["Accounts"] = global::Bank.Accounts.Contracts.AccountsSettings.OfTheSpec,
        ["Payments"] = global::Bank.Payments.Contracts.PaymentsSettings.OfTheSpec,
    };
    /// <summary>What plays the tests of a spec on its context</summary>
    public static readonly IReadOnlyDictionary<string, Player> Players = new Dictionary<string, Player>
    {
        ["Accounts"] = new Player<AccountsSituation>(typeof(global::Bank.Accounts.Contracts.AccountsReason).Assembly, () => new AccountsSpec()),
        ["Payments"] = new Player<PaymentsSituation>(typeof(global::Bank.Payments.Contracts.PaymentsReason).Assembly, () => new PaymentsSpec()),
    };

    public static async Task<int> Main(string[] args)
    {
        if (args.Length == 1 && Players.TryGetValue(args[0], out var player)) { await player.Run(); return 0; }
        switch (args.Length == 1 ? args[0] : "")
        {
            case "boundaries":
                var wrong = Boundaries.Broken("Bank", Uses);
                foreach (var w in wrong) Console.WriteLine("✗ " + w);
                if (wrong.Count == 0) Console.WriteLine("✓ no context looks inside another");
                return wrong.Count == 0 ? 0 : 1;
            default:
                Console.Error.WriteLine("Name what to play: Accounts, Payments or boundaries");
                return 2;
        }
    }
}
