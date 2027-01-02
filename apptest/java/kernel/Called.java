package @APP@.kernel;

import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

/** How the spec writes it, where that cannot be read from the name in Java */
@Retention(RetentionPolicy.RUNTIME)
public @interface Called { String value(); }
