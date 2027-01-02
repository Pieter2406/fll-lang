// Made from the specs by `fll dotnet`. Do not change it here: change the spec, and run that again.
#nullable enable
namespace Bank.Kernel;
using global::System;
using global::System.Collections.Generic;
using global::System.Linq;

/// <summary>The name of one thing. Every kind of thing has a type of its own, so nobody hands over an account where a payment is asked</summary>
public interface IId { string Value { get; } }

/// <summary>A person, or a system that acts</summary>
public readonly record struct PersonId(string Value) : IId { public override string ToString() => Value; }

/// <summary>From a start up to an end, which is not in it itself</summary>
public readonly record struct Period(DateTime Start, DateTime End);

public interface ICommand;
public interface IEvent;

/// <summary>How the spec writes it, where that cannot be read from the name in C#</summary>
[AttributeUsage(AttributeTargets.All)]
public sealed class CalledAttribute(string name) : Attribute { public string Name => name; }

/// <summary>The app says no, with a reason of the spec. Nothing has changed then</summary>
public sealed class Refused(Enum reason) : Exception(reason.ToString()) { public Enum Reason => reason; }
