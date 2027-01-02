// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

/** A value that the spec has no number for */
final class Uneven extends RuntimeException {
    private static final long serialVersionUID = 1;

    Uneven(String what) { super(what); }
}
