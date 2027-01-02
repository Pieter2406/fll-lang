package @APP@.spec;

/** A value that the spec has no number for */
final class Uneven extends RuntimeException {
    private static final long serialVersionUID = 1;

    Uneven(String what) { super(what); }
}
