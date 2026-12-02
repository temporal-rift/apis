package io.github.temporalrift.simulationcontrolapi;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.ObjectMapper;

import io.swagger.v3.parser.OpenAPIV3Parser;

/** The published execution-context example's rules digest is the digest of its own rules. */
class ExecutionContextExampleDigestTest {

    private static final String SPECIFICATION = "openapi/v1/simulation-control.yml";

    @Test
    void thePublishedContextExampleHasItsPublishedRulesDigest() throws NoSuchAlgorithmException {
        var url = Objects.requireNonNull(getClass().getClassLoader().getResource(SPECIFICATION)).toString();
        var context = new OpenAPIV3Parser().read(url).getComponents().getSchemas().get("ExecutionContext");
        assertNotNull(context.getExample());
        @SuppressWarnings("unchecked")
        var example = (Map<String, Object>) new ObjectMapper().convertValue(context.getExample(), Map.class);
        @SuppressWarnings("unchecked")
        var rules = (Map<String, Object>) example.get("rules");
        @SuppressWarnings("unchecked")
        var properties = (Map<String, Object>) rules.get("properties");

        var canonical = canonicalProperties(properties);
        var digest = MessageDigest.getInstance("SHA-256").digest(canonical.getBytes(StandardCharsets.UTF_8));

        assertEquals(HexFormat.of().formatHex(digest), example.get("rulesDigest"));
    }

    private String canonicalProperties(Map<String, Object> properties) {
        var json = new StringBuilder("{");
        var first = true;
        for (var entry : new TreeMap<>(properties).entrySet()) {
            if (!first) {
                json.append(',');
            }
            first = false;
            json.append('"').append(entry.getKey()).append('"').append(':').append(canonicalValue(entry.getValue()));
        }
        return json.append('}').toString();
    }

    private String canonicalValue(Object value) {
        if (value instanceof Number number) {
            return BigDecimal.valueOf(number.doubleValue()).stripTrailingZeros().toPlainString();
        }
        if (value instanceof Boolean bool) {
            return bool.toString();
        }
        if (value instanceof List<?> list) {
            return list.stream().map(this::canonicalValue).reduce((left, right) -> left + "," + right)
                    .map(joined -> "[" + joined + "]")
                    .orElse("[]");
        }
        return "\"" + value + "\"";
    }
}
