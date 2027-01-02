# The bank in C#: one project for each spec

[Accounts](../accounts.fll) and [Payments](../payments.fll) as a .NET solution, in the way of domain-driven design: each spec is a bounded context, with an assembly and a contract of its own.
`fll dotnet` made the contracts and the start of the tests from the specs. The code of the two contexts, about 200 lines, was written against them.

```sh
fll dotnet accounts.fll payments.fll -o dotnet --name Bank     # in the folder of the specs
```

| Folder | What is in it | Whose |
|---|---|---|
| `src/Accounts.Contracts/` | the actions, the events, every reason to refuse with the rule behind it, a type for each id and each choice, and what another context may read | made from the spec |
| `src/Accounts/` | the code: [the aggregate](src/Accounts/Account.cs) and [its front door](src/Accounts/AccountsModule.cs) | yours |
| `src/Kernel/` | the few types that all contexts share | made |
| `tests/Spec/` | connects the code to the tests of its spec, such as [AccountsSpec.cs](tests/Spec/Accounts/AccountsSpec.cs) | yours to fill in; the rest is made |
| `tests/Rules/` | `dotnet test`, with the tests of each context in `packs/` | made |

**The contract holds names and types, never behaviour.** So the compiler sees when code and spec no longer fit: rename an action in the spec, run `fll dotnet` again, and the build stops at each line
that used the old one. What you wrote is never written over. What the contract cannot say, the tests do.

## Does the code keep the rules?

```sh
dotnet build dotnet/tests/Spec -o bin
fll play accounts.fll -- dotnet bin/Bank.Spec.dll Accounts                                      # every rule, tried on the code
fll pack accounts.fll dotnet/tests/Rules/packs/Accounts -- dotnet bin/Bank.Spec.dll Accounts    # keep these tests in the repository
dotnet test dotnet/tests/Rules
```

`dotnet test` needs nothing but .NET. Every test of the spec has its own line there, and in Visual Studio or Rider. It fails when a context breaks a rule, when its contract and its tests were made
from two versions of the spec, and when a context looks inside another one: it may only use the contracts of the contexts that its spec names under `uses`. What may be otherwise than the spec stands
in `known.json` of a pack, with why.

`fll play` and `fll pack` are for who changes the spec or connects a new action, and they need Python. What counts as right is written twice for that, in Python and in
[C#](tests/Rules/Judge.g.cs); the tests of FLL hold the two to the same words on thousands of right and wrong answers. The `gate.py` and `play.py` in a pack are the Python one. `dotnet test` does
not use them.

With one small mistake at a time in the code of the two contexts (a rule forgotten, `<` for `<=`, an event not sent), these tests noticed 63 of 63. It is a small app.

In a pipeline, `fll dotnet … --check` says whether the contracts are still what the specs say.

Whether the two go right together is another question: [`fll flow`](../README.md).

## In your own app

- **Code that is there already:** let `-o` be a folder of its own, and give the empty project of a context a reference to yours ([you have a service and no spec](../../../apptest/existing.md)).
- **A story goes in the spec first,** because the contract is made from it: `fll increments apply`, this command again, and then build what no longer compiles.
- Every project gets a name that begins with that of the app and then the context: `Bank.Accounts`. More projects for one context, such as `Bank.Accounts.Storage`, belong to it.
- Your own way to refuse stays: override `Reason` in the spec class and say which exception is which reason. An app that answers with a result throws `Refused` there.
- **Numbers.** The contract has the settings of the spec with their numbers: `AccountsSettings.OfTheSpec`. Let the app start with those, and it can never have another one. Does it read them from a file of
  its own, then say in `RunsWith` of the spec class what it reads: a test gives the app other numbers, so nothing else shows that one is wrong.
- What the app does not keep goes in `NotKept`. It then counts as not shown, not as right.
- Give the store an empty database for each test, or a dictionary, as here.
- Money is a `decimal`, a moment a `DateTime` without a zone, a day a `DateOnly`, and a number a `long`: a spec does not say how large it gets.
- Events carry what the spec says. How they travel (a broker, an outbox, a call) is yours.

## In over HTTP

The spec class can call your service as your callers do, with ASP.NET's own server in the test (`Microsoft.AspNetCore.Mvc.Testing`). Then paths, codes and answers are tried too. Start the service once, and
give each test its own store: here one that the test names in a header. `Lay` fills `desk`, and `Holds` reads it.

```csharp
sealed class Service : WebApplicationFactory<Program>
{
    public static readonly ConcurrentDictionary<string, Desk> Desks = new();
    protected override void ConfigureWebHost(IWebHostBuilder builder) => builder
        .UseContentRoot(AppContext.BaseDirectory)              // without this line it looks beside the first .slnx that it finds, and that can be the one of `fll dotnet`
        .ConfigureTestServices(s => s.AddHttpContextAccessor()
            .AddScoped(p => Desks[p.GetRequiredService<IHttpContextAccessor>().HttpContext!.Request.Headers["X-Test-Desk"].ToString()]));
}

static readonly Lazy<(Service Service, HttpClient Client)> up = new(() => { var s = new Service(); return (s, s.CreateClient()); });

protected override Task Do(ICommand command, PersonId actor) => command switch
{
    Pay c => Post($"/claims/{c.Claim}/pay", null, actor),      // Post throws your own exception when the answer is a refusal, and Reason says which reason that is
    …
};
```

**And is there a path that no rule speaks of?** Let the routes tell it. A new one has no name here, and then `dotnet test` fails until a story speaks of it or you say why it stands apart.

```csharp
protected override IReadOnlyDictionary<string, string?> Doors() => up.Value.Service.Services.GetRequiredService<EndpointDataSource>().Endpoints.OfType<RouteEndpoint>()
    .SelectMany(e => e.Metadata.GetMetadata<HttpMethodMetadata>()?.HttpMethods.Select(m => $"{m} {e.RoutePattern.RawText}") ?? [e.RoutePattern.RawText!])
    .ToDictionary(d => d, d => d switch
    {
        "POST /claims" => "submit",
        "POST /claims/{id}/pay" => "pay",
        "GET /claims/{id}" => "claim",
        "GET /health" => "apart: only says that the service is up",
        _ => null,
    });
```

The project of the spec class needs the package `Microsoft.AspNetCore.Mvc.Testing` and a reference to your service for this.

## What these tests do not see

- **Which refusal comes first** when a spec has no section `refusals` ([the language](../../../language-v0.4.md)). [Accounts](../accounts.fll) has one.
- **The numbers of your app**, until the spec class tells them (above).
- **What is only shown**: queries are not played.
- **The form of your interface**: paths, names in JSON, 404 or 409. Let the spec class go in over HTTP (above) and the front door is tested as well, but not how it looks.
- **What your app can do beside the spec**, until `Doors` of the spec class tells it. In [AccountsSpec.cs](tests/Spec/Accounts/AccountsSpec.cs) those are the public methods of the front door.

The tests put down everything that a spec allows. One with a situation that your code cannot hold, such as days without a deputy, means that the spec lacks a guarantee.

Made for .NET 10 by default; `--framework net8.0` for an older one.
