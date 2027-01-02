package @APP@.kernel;

/** A person, or a system that acts */
public record PersonId(String value) implements Id { @Override public String toString() { return value; } }
