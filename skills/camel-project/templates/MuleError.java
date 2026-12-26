package m2c;

/** Keeps the Mule error type (HTTP:TIMEOUT, ORDERS:REJECTED…), so that handlers translate one to one. */
public class MuleError extends RuntimeException {
    private final String type;

    public MuleError(String type, String description) { this(type, description, null); }

    public MuleError(String type, String description, Throwable cause) {
        super(description, cause);
        this.type = type;
    }

    public String getType() { return type; }
}
