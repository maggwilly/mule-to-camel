package m2c;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.citrusframework.Citrus;
import org.citrusframework.api.common.InitializingPhase;
import org.citrusframework.http.client.HttpClientBuilder;
import org.citrusframework.http.server.HttpServer;
import org.citrusframework.http.server.HttpServerBuilder;
import org.citrusframework.message.ErrorHandlingStrategy;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.yaml.snakeyaml.Yaml;

/**
 * Launcher shared by all projects. sut is the application under test, Mule or Camel: same address, same tests.
 * The simulated systems come from servers.yaml: {name: {port: 9090, timeout: 20000}}.
 */
final class BenchConfig {
    static final Path TESTS = Path.of(System.getProperty("m2c.tests")).toAbsolutePath();

    static void bind(Citrus citrus) throws Exception {
        var registry = citrus.getCitrusContext().getReferenceResolver();
        // Apache HttpClient resends by itself any request that gets 429 or 503: the application would see a second call.
        var http = new HttpComponentsClientHttpRequestFactory(HttpClients.custom().disableAutomaticRetries().disableRedirectHandling().build());
        registry.bind("sut", new HttpClientBuilder().requestFactory(http).requestUrl(System.getProperty("sut.url"))
                .errorHandlingStrategy(ErrorHandlingStrategy.PROPAGATE).timeout(20000).build());
        Path file = TESTS.resolve("servers.yaml");
        if (!Files.exists(file)) return;
        Map<String, Map<String, Object>> servers = new Yaml().load(Files.readString(file));
        if (servers == null) return;
        for (var e : servers.entrySet()) {
            int port = Integer.getInteger(e.getKey() + ".port", (Integer) e.getValue().get("port"));
            HttpServer s = new HttpServerBuilder().port(port).timeout((Integer) e.getValue().getOrDefault("timeout", 20000)).autoStart(true).build();
            s.setName(e.getKey());
            if (s instanceof InitializingPhase p) p.initialize();
            registry.bind(e.getKey(), s);
        }
    }
}
