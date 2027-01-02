// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.kernel;

/** The app says no, with a reason of the spec. Nothing has changed then. Spring and other frameworks undo a transaction on it, for it is unchecked */
public final class Refused extends RuntimeException {
    private static final long serialVersionUID = 1;
    private final transient Reason reason;

    public Refused(Reason reason) {
        super(reason.name());
        this.reason = reason;
    }

    public Reason reason() { return reason; }
}
