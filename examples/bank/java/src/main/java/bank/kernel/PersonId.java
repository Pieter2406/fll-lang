// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.kernel;

/** A person, or a system that acts */
public record PersonId(String value) implements Id { @Override public String toString() { return value; } }
