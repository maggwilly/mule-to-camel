package m2c;

import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Named;
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.util.Map;
import org.apache.camel.Exchange;
import org.apache.camel.Header;
import org.apache.camel.http.base.HttpOperationFailedException;

/** Translates a Camel exception into a Mule error type: bean:errorInfo sets the errorType and errorDescription variables. */
@ApplicationScoped
@Named("errorInfo")
@RegisterForReflection
public class ErrorInfo {
    private static final Map<Integer, String> HTTP = Map.of(400, "BAD_REQUEST", 401, "UNAUTHORIZED", 403, "FORBIDDEN", 404, "NOT_FOUND", 405, "METHOD_NOT_ALLOWED",
            406, "NOT_ACCEPTABLE", 415, "UNSUPPORTED_MEDIA_TYPE", 429, "TOO_MANY_REQUESTS", 500, "INTERNAL_SERVER_ERROR", 503, "SERVICE_UNAVAILABLE");

    public void describe(Exchange exchange) {
        Throwable t = exchange.getProperty(Exchange.EXCEPTION_CAUGHT, Throwable.class);
        // muleErrorType: set by a route that renames the error, like until-successful or error-mapping
        String forced = exchange.getProperty("muleErrorType", String.class);
        exchange.setVariable("errorType", forced != null ? forced : type(t));
        exchange.setVariable("errorDescription", t == null ? null : t.getMessage());
    }

    /** Body {errorType, errorDescription, correlationId} for the error JSONata files. */
    public void envelope(Exchange exchange) {
        ObjectNode n = JsonNodeFactory.instance.objectNode();
        for (String v : new String[] {"errorType", "errorDescription", "correlationId"}) n.put(v, exchange.getVariable(v, String.class));
        exchange.getMessage().setBody(n);
    }

    /** End of the retries: keeps the error under the given type. The route ends normally, the caller raises it again with rethrow. */
    public void capture(Exchange exchange, @Header("muleErrorAs") String as) {
        Throwable t = exchange.getProperty(Exchange.EXCEPTION_CAUGHT, Throwable.class);
        exchange.setProperty("muleCaptured", new MuleError(as == null ? type(t) : as, t == null ? null : t.getMessage(), t));
    }

    /** Place right after the call to a retrying route: the error starts again from the caller, whose handler fires. */
    public void rethrow(Exchange exchange) {
        MuleError e = (MuleError) exchange.removeProperty("muleCaptured");
        if (e != null) throw e;
    }

    static String type(Throwable t) {
        for (Throwable c = t; c != null; c = c.getCause()) {
            if (c instanceof MuleError m) return m.getType();
            if (c instanceof HttpOperationFailedException h) return "HTTP:" + HTTP.getOrDefault(h.getStatusCode(), "INTERNAL_SERVER_ERROR");
            // SocketTimeoutException and ConnectTimeoutException: compared by name, the second comes from the HTTP client
            if (c.getClass().getSimpleName().equals("SocketTimeoutException")) return "HTTP:TIMEOUT";
            if (c instanceof ConnectException || c instanceof UnknownHostException || c.getClass().getSimpleName().matches("ConnectTimeoutException|NoHttpResponseException")) return "HTTP:CONNECTIVITY";
        }
        return "MULE:UNKNOWN";
    }
}
