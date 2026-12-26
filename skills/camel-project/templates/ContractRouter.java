package m2c;

import com.atlassian.oai.validator.OpenApiInteractionValidator;
import com.atlassian.oai.validator.model.SimpleRequest;
import com.atlassian.oai.validator.report.ValidationReport;
import io.quarkus.runtime.annotations.RegisterForReflection;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.Operation;
import io.swagger.v3.oas.models.PathItem;
import io.swagger.v3.parser.OpenAPIV3Parser;
import io.swagger.v3.parser.core.models.ParseOptions;
import jakarta.annotation.PostConstruct;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Named;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.apache.camel.Exchange;
import org.eclipse.microprofile.config.inject.ConfigProperty;

/**
 * Equivalent of the APIkit router: finds the operation, checks the request against openapi.yaml, raises APIKIT:*.
 * Sets the operationId variable and one header per path parameter. The route then calls direct:${variable.operationId}.
 */
@ApplicationScoped
@Named("contract")
@RegisterForReflection
public class ContractRouter {
    private record Route(Pattern pattern, List<String> names, PathItem item, int literals) {}

    @ConfigProperty(name = "contract.base-path", defaultValue = "/api")
    String basePath;
    private OpenApiInteractionValidator validator;
    private final List<Route> routes = new ArrayList<>();

    @PostConstruct
    void load() throws Exception {
        String spec;
        try (var in = Thread.currentThread().getContextClassLoader().getResourceAsStream("openapi.yaml")) {
            spec = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        ParseOptions options = new ParseOptions();
        options.setResolve(true);
        OpenAPI api = new OpenAPIV3Parser().readContents(spec, null, options).getOpenAPI();
        validator = OpenApiInteractionValidator.createFor(api).withBasePathOverride("/").build();
        api.getPaths().forEach((path, item) -> {
            List<String> names = new ArrayList<>();
            Matcher m = Pattern.compile("\\{([^}]+)}").matcher(path);
            StringBuilder re = new StringBuilder();
            int last = 0;
            while (m.find()) {
                re.append(Pattern.quote(path.substring(last, m.start()))).append("([^/]+)");
                names.add(m.group(1));
                last = m.end();
            }
            re.append(Pattern.quote(path.substring(last))).append("/?");
            routes.add(new Route(Pattern.compile(re.toString()), names, item, path.length() - names.stream().mapToInt(String::length).sum()));
        });
        routes.sort(Comparator.comparingInt((Route r) -> r.names().size()).thenComparing(Route::literals, Comparator.reverseOrder()));
    }

    public void route(Exchange exchange) {
        var in = exchange.getMessage();
        String method = in.getHeader(Exchange.HTTP_METHOD, String.class);
        String path = in.getHeader(Exchange.HTTP_URI, String.class).split("\\?", 2)[0];   // CamelHttpUri holds the query too
        path = path.startsWith(basePath) ? path.substring(basePath.length()) : path;
        if (!path.startsWith("/")) path = "/" + path;
        for (Route r : routes) {
            Matcher m = r.pattern().matcher(path);
            if (!m.matches()) continue;
            Operation op = r.item().readOperationsMap().get(PathItem.HttpMethod.valueOf(method));
            if (op == null) throw new MuleError("APIKIT:METHOD_NOT_ALLOWED", "HTTP Method " + method + " not allowed for : " + path);
            validate(exchange, method, path);
            for (int i = 0; i < r.names().size(); i++) in.setHeader(r.names().get(i), m.group(i + 1));
            exchange.setVariable("operationId", op.getOperationId());
            return;
        }
        throw new MuleError("APIKIT:NOT_FOUND", "No listener for endpoint: " + path);
    }

    private void validate(Exchange exchange, String method, String path) {
        var in = exchange.getMessage();
        var request = new SimpleRequest.Builder(method, path);
        String body = in.getBody(String.class);
        in.setBody(body);
        if (body != null && !body.isEmpty()) request.withBody(body);
        in.getHeaders().forEach((k, v) -> { if (!k.startsWith("Camel") && v != null) request.withHeader(k, v.toString()); });
        String query = in.getHeader(Exchange.HTTP_QUERY, String.class);
        if (query != null) {
            for (String p : query.split("&")) {
                String[] kv = p.split("=", 2);
                request.withQueryParam(decode(kv[0]), kv.length > 1 ? decode(kv[1]) : "");
            }
        }
        List<ValidationReport.Message> errors = validator.validateRequest(request.build()).getMessages().stream()
                .filter(x -> x.getLevel() == ValidationReport.Level.ERROR)
                // APIkit lets an undeclared parameter through and does not check security
                .filter(x -> !x.getKey().startsWith("validation.request.security") && !x.getKey().equals("validation.request.parameter.query.unexpected"))
                .toList();
        if (errors.isEmpty()) return;
        String keys = errors.stream().map(ValidationReport.Message::getKey).collect(Collectors.joining(" "));
        String type = keys.contains("contentType.notAllowed") ? "UNSUPPORTED_MEDIA_TYPE" : keys.contains("accept.notAllowed") ? "NOT_ACCEPTABLE" : "BAD_REQUEST";
        throw new MuleError("APIKIT:" + type, errors.stream().map(ValidationReport.Message::getMessage).collect(Collectors.joining("\n")));
    }

    private static String decode(String s) { return java.net.URLDecoder.decode(s, StandardCharsets.UTF_8); }
}
