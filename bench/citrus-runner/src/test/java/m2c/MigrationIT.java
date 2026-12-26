package m2c;

import static org.junit.jupiter.api.DynamicTest.dynamicTest;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import org.citrusframework.Citrus;
import org.citrusframework.TestSource;
import org.citrusframework.api.common.TestLoader;
import org.citrusframework.yaml.YamlTestLoader;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.TestFactory;

/** Runs each TC-*.citrus.yaml of the mounted folder. No Java code per project. */
class MigrationIT {
    private static Citrus citrus;

    @BeforeAll
    static void start() throws Exception {
        citrus = Citrus.newInstance();
        BenchConfig.bind(citrus);
        citrus.beforeSuite("migration");
    }

    @AfterAll
    static void stop() {
        citrus.afterSuite("migration");
        citrus.close();
    }

    @TestFactory
    Stream<DynamicTest> cases() throws Exception {
        try (var files = Files.list(BenchConfig.TESTS)) {
            return files.filter(f -> f.getFileName().toString().endsWith(".citrus.yaml")).sorted().toList().stream().map(this::test);
        }
    }

    private DynamicTest test(Path file) {
        String name = file.getFileName().toString().replace(".citrus.yaml", "");
        return dynamicTest(name, () -> {
            YamlTestLoader loader = new YamlTestLoader(MigrationIT.class, name, "m2c");
            loader.setSource(new TestSource(TestLoader.YAML, name, "file:" + file.toString().replace((char) 92, (char) 47)));
            loader.citrus(citrus).load();
        });
    }
}
