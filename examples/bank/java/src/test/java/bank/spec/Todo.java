// Made from the specs by `fll java`. Do not change it here: change the spec, and run that again.
package bank.spec;

/** This is not connected to the app yet: it counts as not played, never as right */
public final class Todo extends RuntimeException {
    private static final long serialVersionUID = 1;

    public Todo(String what) { super(what + " is not filled in yet"); }
}
