// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.kernel;

import java.time.LocalDateTime;

/** From a start up to an end, which is not in it itself */
public record Period(LocalDateTime start, LocalDateTime end) { }
