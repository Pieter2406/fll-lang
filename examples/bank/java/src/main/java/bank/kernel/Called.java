// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.kernel;

import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

/** How the spec writes it, where that cannot be read from the name in Java */
@Retention(RetentionPolicy.RUNTIME)
public @interface Called { String value(); }
