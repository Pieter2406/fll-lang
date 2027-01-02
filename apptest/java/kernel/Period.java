package @APP@.kernel;

import java.time.LocalDateTime;

/** From a start up to an end, which is not in it itself */
public record Period(LocalDateTime start, LocalDateTime end) { }
